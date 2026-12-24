import random
from datetime import timedelta

import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestClassifier

random.seed(7)
np.random.seed(7)

df = pd.read_csv("data/transactions.csv", parse_dates=["timestamp"])
cust = pd.read_csv("data/customers.csv")
CUTOFF = pd.Timestamp("2026-10-22")

# ---------- Slow-drip fraud: one group in training, a different group in testing ----------
already_fraud = set(df.loc[df["is_fraud"] == 1, "account_id"])
pool = cust[~cust["account_id"].isin(already_fraud)].sample(60, random_state=5)
train_victims, test_victims = pool.iloc[:30], pool.iloc[30:]


def make_drip(victims, first_day, mule_base, tag):
    mules = [f"MULE{mule_base + i}" for i in range(5)]
    rows, n = [], 0
    for _, v in victims.iterrows():
        start = first_day + timedelta(days=random.randint(0, 3))
        mule = random.choice(mules)
        for day in range(5):
            for _ in range(2):
                n += 1
                ts = start + timedelta(days=day, hours=random.randint(9, 17),
                                       minutes=random.randint(0, 59))
                rows.append({
                    "txn_id": f"{tag}{n:04d}", "timestamp": ts,
                    "account_id": v["account_id"], "receiver_id": mule,
                    "amount": round(v["avg_amount"] * random.uniform(1, 2), 2),
                    "txn_type": "send", "device_id": v["usual_device"],
                    "town": v["usual_town"], "sim_changed_48h": "no",
                    "is_fraud": 1, "fraud_pattern": "slow_drip",
                })
    return rows


drip = make_drip(train_victims, pd.Timestamp("2026-10-03"), 100, "SLOWA") + \
       make_drip(test_victims, CUTOFF, 200, "SLOWB")
df = pd.concat([df, pd.DataFrame(drip)], ignore_index=True)

# ---------- Base features ----------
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

# ---------- New features: accumulation over days, and receiver fan-in ----------
df["txns_3d"] = 0.0
df["sent_3d_ratio"] = 0.0
for acc, g in df.groupby("account_id"):
    t = g["timestamp"].to_numpy()
    a = g["amount"].to_numpy()
    cs = np.cumsum(a)
    left = np.searchsorted(t, t - np.timedelta64(3, "D"), side="left")
    before = np.where(left > 0, cs[left - 1], 0.0)
    df.loc[g.index, "txns_3d"] = np.arange(len(t)) - left + 1
    df.loc[g.index, "sent_3d_ratio"] = (cs - before) / g["avg_amount"].iloc[0]

df["receiver_senders_7d"] = 0.0
for rec, g in df.groupby("receiver_id"):
    g = g.sort_values("timestamp")
    t = g["timestamp"].to_numpy()
    who = g["account_id"].to_numpy()
    counts = []
    for i in range(len(t)):
        in_window = t[: i + 1] >= t[i] - np.timedelta64(7, "D")
        counts.append(len(set(who[: i + 1][in_window])))
    df.loc[g.index, "receiver_senders_7d"] = counts

df = pd.concat([df, pd.get_dummies(df["txn_type"], prefix="type").astype(int)], axis=1)
BASE = ["amount_ratio", "hour", "is_night", "new_device", "odd_town",
        "sim_changed", "new_receiver", "txn_10min"] + \
       [c for c in df.columns if c.startswith("type_")]
NEW = BASE + ["txns_3d", "sent_3d_ratio", "receiver_senders_7d"]

# ---------- Train on the past, test on the future ----------
train = df[df["timestamp"] < CUTOFF]
test = df[df["timestamp"] >= CUTOFF].copy()
y = test["is_fraud"] == 1
drip_mask = test["fraud_pattern"] == "slow_drip"
old_mask = y & ~drip_mask


def run(name, feats):
    rf = RandomForestClassifier(n_estimators=200, class_weight="balanced",
                                random_state=42, n_jobs=-1)
    rf.fit(train[feats], train["is_fraud"])
    flag = pd.Series(rf.predict_proba(test[feats])[:, 1] >= 0.5, index=test.index)
    cases = test[drip_mask].assign(f=flag[drip_mask]).groupby("account_id")["f"].any()
    row = {
        "Model": name,
        "Old fraud recall": round(flag[old_mask].mean(), 2),
        "Slow-drip rows caught": f"{int(flag[drip_mask].sum())}/{int(drip_mask.sum())}",
        "Slow-drip cases caught": f"{int(cases.sum())}/{len(cases)}",
        "False positives": int((flag & ~y).sum()),
    }
    return row, rf


row1, _ = run("RF, base features", BASE)
row2, rf_new = run("RF, base + new features", NEW)
results = pd.DataFrame([row1, row2])
print(results.to_string(index=False))
results.to_csv("docs/holdout_round2.csv", index=False)

imp = pd.Series(rf_new.feature_importances_, index=NEW).sort_values(ascending=False)
print("\nTop features:\n", imp.head(6).round(3))

# How early in each attack do we catch it?
flag = pd.Series(rf_new.predict_proba(test[NEW])[:, 1] >= 0.5, index=test.index)
d = test[drip_mask].copy()
d["flag"] = flag[drip_mask]
d["nth"] = d.groupby("account_id").cumcount() + 1
print("\nCatch rate by transfer number:\n", d.groupby("nth")["flag"].mean().round(2))

# Detection vs false positives at different cut-offs
proba = rf_new.predict_proba(test[NEW])[:, 1]
print("\nCutoff  drip rows caught  false positives")
for th in [0.3, 0.5, 0.7, 0.9]:
    f = pd.Series(proba >= th, index=test.index)
    print(f"{th:>6}  {int(f[drip_mask].sum()):>16}  {int((f & ~y).sum()):>15}")