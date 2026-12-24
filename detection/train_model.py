import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestClassifier, IsolationForest
from sklearn.metrics import precision_score, recall_score

# ---------- Load ----------
df = pd.read_csv("data/transactions.csv", parse_dates=["timestamp"])
cust = pd.read_csv("data/customers.csv")
df = df.merge(cust[["account_id", "avg_amount", "usual_device", "usual_town"]],
              on="account_id", how="left")
df = df.sort_values(["account_id", "timestamp"]).reset_index(drop=True)

# ---------- Behaviour features (no labels, no raw IDs) ----------
df["amount_ratio"] = df["amount"] / df["avg_amount"]
df["hour"] = df["timestamp"].dt.hour
df["is_night"] = df["hour"].isin([0, 1, 2, 3, 4, 5]).astype(int)
df["new_device"] = (df["device_id"] != df["usual_device"]).astype(int)
df["odd_town"] = (df["town"] != df["usual_town"]).astype(int)
df["sim_changed"] = (df["sim_changed_48h"] == "yes").astype(int)
# first time this account sends to this receiver (only looks at the past)
df["new_receiver"] = (df.groupby(["account_id", "receiver_id"]).cumcount() == 0).astype(int)

# transactions by this account in the last 10 minutes (only looks at the past)
df["txn_10min"] = 0
for acc, g in df.groupby("account_id"):
    t = g["timestamp"].to_numpy()
    left = np.searchsorted(t, t - np.timedelta64(10, "m"), side="left")
    df.loc[g.index, "txn_10min"] = np.arange(len(t)) - left + 1

df = pd.concat([df, pd.get_dummies(df["txn_type"], prefix="type").astype(int)], axis=1)

FEATURES = ["amount_ratio", "hour", "is_night", "new_device", "odd_town",
            "sim_changed", "new_receiver", "txn_10min"] + \
           [c for c in df.columns if c.startswith("type_")]

# ---------- Time-based split: train on first 21 days, test on the rest ----------
cutoff = pd.Timestamp("2026-10-22")
train = df[df["timestamp"] < cutoff]
test = df[df["timestamp"] >= cutoff].copy()
print(f"Train rows: {len(train)} (fraud {train['is_fraud'].sum()})")
print(f"Test rows:  {len(test)} (fraud {test['is_fraud'].sum()})")

# ---------- Model 1: Random Forest (supervised) ----------
rf = RandomForestClassifier(n_estimators=200, class_weight="balanced",
                            random_state=42, n_jobs=-1)
rf.fit(train[FEATURES], train["is_fraud"])
test["rf_flag"] = rf.predict_proba(test[FEATURES])[:, 1] >= 0.5

# ---------- Model 2: Isolation Forest (unsupervised, ignores labels) ----------
iso = IsolationForest(n_estimators=200, contamination=0.015, random_state=42)
iso.fit(train[FEATURES])
test["iso_flag"] = iso.predict(test[FEATURES]) == -1

# ---------- Rules from rules.py, for comparison ----------
rules = pd.read_csv("data/scored_transactions.csv")[["txn_id", "flagged"]]
test = test.merge(rules, on="txn_id", how="left").rename(columns={"flagged": "rules_flag"})
test["rules_flag"] = test["rules_flag"].fillna(False).astype(bool)

# ---------- Hybrid: rules OR random forest ----------
test["hybrid_flag"] = test["rules_flag"] | test["rf_flag"]

# ---------- Compare ----------
def evaluate(name, flag):
    y = test["is_fraud"]
    prec = precision_score(y, flag, zero_division=0)
    rec = recall_score(y, flag, zero_division=0)
    fp = int((flag & (y == 0)).sum())
    fraud = test[y == 1].assign(f=flag[y == 1])
    cases = fraud.groupby("account_id")["f"].any()
    return {"Method": name, "Precision": round(prec, 2), "Recall (rows)": round(rec, 2),
            "Cases caught": f"{int(cases.sum())}/{len(cases)}", "False positives": fp}

results = pd.DataFrame([
    evaluate("Rules", test["rules_flag"]),
    evaluate("Isolation Forest", test["iso_flag"]),
    evaluate("Random Forest", test["rf_flag"]),
    evaluate("Hybrid (rules + RF)", test["hybrid_flag"]),
])
print("\n", results.to_string(index=False))

# ---------- What did the model learn? ----------
imp = pd.Series(rf.feature_importances_, index=FEATURES).sort_values(ascending=False)
print("\nTop features:\n", imp.head(6).round(3))

results.to_csv("docs/model_comparison.csv", index=False)