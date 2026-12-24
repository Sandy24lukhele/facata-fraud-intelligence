import random
from datetime import timedelta

import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestClassifier, IsolationForest

random.seed(7)
np.random.seed(7)

df = pd.read_csv("data/transactions.csv", parse_dates=["timestamp"])
cust = pd.read_csv("data/customers.csv")
CUTOFF = pd.Timestamp("2026-10-22")

# ---------- Inject slow-drip fraud into the TEST period only ----------
already_fraud = set(df.loc[df["is_fraud"] == 1, "account_id"])
pool = cust[~cust["account_id"].isin(already_fraud)]
victims = pool.sample(30, random_state=5)
mules = [f"MULE{100 + i}" for i in range(5)]

drip = []
n = 0
for _, v in victims.iterrows():
    start = CUTOFF + timedelta(days=random.randint(0, 3))
    mule = random.choice(mules)
    for day in range(5):
        for _ in range(2):
            n += 1
            ts = start + timedelta(days=day, hours=random.randint(9, 17),
                                   minutes=random.randint(0, 59))
            drip.append({
                "txn_id": f"SLOW{n:04d}", "timestamp": ts,
                "account_id": v["account_id"], "receiver_id": mule,
                "amount": round(v["avg_amount"] * random.uniform(1, 2), 2),
                "txn_type": "send", "device_id": v["usual_device"],
                "town": v["usual_town"], "sim_changed_48h": "no",
                "is_fraud": 1, "fraud_pattern": "slow_drip",
            })
df = pd.concat([df, pd.DataFrame(drip)], ignore_index=True)

# ---------- Features (same as train_model.py) ----------
df = df.merge(cust[["account_id", "avg_amount", "usual_device", "usual_town"]],
              on="account_id", how="left")
df = df.sort_values(["account_id", "timestamp"]).reset_index(drop=True)

df["amount_ratio"] = df["amount"] / df["avg_amount"]
df["hour"] = df["timestamp"].dt.hour
df["is_night"] = df["hour"].isin([0, 1, 2, 3, 4, 5]).astype(int)
df["new_device"] = (df["device_id"] != df["usual_device"]).astype(int)
df["odd_town"] = (df["town"] != df["usual_town"]).astype(int)
df["sim_changed"] = (df["sim_changed_48h"] == "yes").astype(int)
df["new_receiver"] = (df.groupby(["account_id", "receiver_id"]).cumcount() == 0).astype(int)

df["txn_10min"] = 0
for acc, g in df.groupby("account_id"):
    t = g["timestamp"].to_numpy()
    left = np.searchsorted(t, t - np.timedelta64(10, "m"), side="left")
    df.loc[g.index, "txn_10min"] = np.arange(len(t)) - left + 1

df = pd.concat([df, pd.get_dummies(df["txn_type"], prefix="type").astype(int)], axis=1)
FEATURES = ["amount_ratio", "hour", "is_night", "new_device", "odd_town",
            "sim_changed", "new_receiver", "txn_10min"] + \
           [c for c in df.columns if c.startswith("type_")]

# ---------- Rules (simplified copy of rules.py) ----------
spike = df["amount_ratio"] > 3
score = (
    (df["txn_10min"] > 5).astype(int) * 3
    + ((df["sim_changed"] == 1) & spike).astype(int) * 4
    + ((df["new_device"] == 1) & (df["new_receiver"] == 1) & spike).astype(int) * 3
    + spike.astype(int) * 2
    + ((df["is_night"] == 1) & spike).astype(int) * 2
)
df["rules_flag"] = score >= 3

# ---------- Train on the past, test on the future ----------
train = df[df["timestamp"] < CUTOFF]
test = df[df["timestamp"] >= CUTOFF].copy()

rf = RandomForestClassifier(n_estimators=200, class_weight="balanced",
                            random_state=42, n_jobs=-1)
rf.fit(train[FEATURES], train["is_fraud"])
test["rf_flag"] = rf.predict_proba(test[FEATURES])[:, 1] >= 0.5

iso = IsolationForest(n_estimators=200, contamination=0.05, random_state=42)
iso.fit(train[FEATURES])
test["iso_flag"] = iso.predict(test[FEATURES]) == -1

test["hybrid_flag"] = test["rules_flag"] | test["rf_flag"]

# ---------- Evaluate ----------
y = test["is_fraud"] == 1
drip_mask = test["fraud_pattern"] == "slow_drip"
old_mask = y & ~drip_mask


def evaluate(name, flag):
    cases = test[drip_mask].assign(f=flag[drip_mask]).groupby("account_id")["f"].any()
    return {
        "Method": name,
        "Old fraud recall": round(flag[old_mask].mean(), 2),
        "Slow-drip rows caught": f"{int(flag[drip_mask].sum())}/{int(drip_mask.sum())}",
        "Slow-drip cases caught": f"{int(cases.sum())}/{len(cases)}",
        "False positives": int((flag & ~y).sum()),
    }


results = pd.DataFrame([
    evaluate("Rules", test["rules_flag"]),
    evaluate("Isolation Forest", test["iso_flag"]),
    evaluate("Random Forest", test["rf_flag"]),
    evaluate("Hybrid (rules + RF)", test["hybrid_flag"]),
])
print(results.to_string(index=False))
results.to_csv("docs/holdout_results.csv", index=False)