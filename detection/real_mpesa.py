import pandas as pd
from sklearn.ensemble import RandomForestClassifier
from sklearn.metrics import precision_score, recall_score, average_precision_score

df = pd.read_csv("data/real/mpesa_synthetic.csv")
print(f"Rows: {len(df):,}   Fraud: {df.is_fraud.sum():,} ({df.is_fraud.mean():.2%})")
print("Missing values:", int(df.isna().sum().sum()))
print("Duplicate transaction IDs:", int(df.transaction_id.duplicated().sum()))
print("Months present:", sorted(df.month_2026.unique()))

# ---------- Does fraud depend on obvious things? ----------
for col in ["transaction_type", "device_type", "region", "day_of_week"]:
    print(f"\nFraud rate by {col}:")
    print(df.groupby(col).is_fraud.agg(["mean", "sum", "count"]).round(3).to_string())
print("\nFraud rate by hour:")
print(df.groupby("hour").is_fraud.mean().round(3).to_string())
print("\nAmount by class:")
print(df.groupby("is_fraud").amount.describe().round(1).to_string())

# ---------- Features ----------
cats = ["transaction_type", "device_type", "region", "day_of_week"]
df["amount_to_balance"] = df.amount / df.sender_balance_before.clip(lower=1)
df["drained"] = (df.sender_balance_after <= 0).astype(int)
df = pd.get_dummies(df, columns=cats)

dummies = [c for c in df.columns if c.startswith(tuple(f"{k}_" for k in cats))]
base = ["amount", "hour"] + dummies
bal = ["sender_balance_before", "sender_balance_after", "receiver_balance_before",
       "receiver_balance_after", "amount_to_balance", "drained"]

train = df[df.month_2026 <= 9]
test = df[df.month_2026 >= 10]
print(f"\nTrain rows: {len(train):,} (fraud {train.is_fraud.sum():,})")
print(f"Test rows:  {len(test):,} (fraud {test.is_fraud.sum():,})")

def run(name, feats):
    rf = RandomForestClassifier(n_estimators=200, min_samples_leaf=3,
                                class_weight="balanced_subsample",
                                random_state=42, n_jobs=-1)
    rf.fit(train[feats], train.is_fraud)
    p = rf.predict_proba(test[feats])[:, 1]
    flag = p >= 0.5
    return {
        "Feature set": name,
        "Precision": round(precision_score(test.is_fraud, flag, zero_division=0), 2),
        "Recall": round(recall_score(test.is_fraud, flag, zero_division=0), 2),
        "Avg precision": round(average_precision_score(test.is_fraud, p), 2),
    }, rf

r1, rf_all = run("All features", base + bal)
r2, _ = run("No balance columns", base)
r3, _ = run("Balance columns only", bal)

print(f"\nBaseline average precision (random guessing): {test.is_fraud.mean():.2f}\n")
results = pd.DataFrame([r1, r2, r3])
print(results.to_string(index=False))
results.to_csv("docs/mpesa_results.csv", index=False)

imp = pd.Series(rf_all.feature_importances_, index=base + bal).sort_values(ascending=False)
print("\nTop features (all features):\n", imp.head(8).round(3).to_string())