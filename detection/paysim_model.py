import glob

import numpy as np
import pandas as pd
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.metrics import average_precision_score

# ---------- Find the PaySim file ----------
path = None
for f in glob.glob("data/real/*.csv"):
    if "nameOrig" in pd.read_csv(f, nrows=0).columns:
        path = f
        break
if path is None:
    raise SystemExit("PaySim file not found in data/real")

# ---------- Load only TRANSFER and CASH_OUT (the only types with fraud) ----------
cols = ["step", "type", "amount", "oldbalanceOrg", "newbalanceOrig",
        "nameDest", "oldbalanceDest", "newbalanceDest", "isFraud"]
parts = []
for chunk in pd.read_csv(path, usecols=cols, chunksize=500_000):
    parts.append(chunk[chunk["type"].isin(["TRANSFER", "CASH_OUT"])])
df = pd.concat(parts, ignore_index=True)
del parts
print(f"Rows kept: {len(df):,}   Fraud: {int(df.isFraud.sum()):,} ({df.isFraud.mean():.3%})")

# ---------- Features ----------
df["is_transfer"] = (df["type"] == "TRANSFER").astype(int)
df["hour"] = df["step"] % 24
df["errorOrig"] = df["newbalanceOrig"] + df["amount"] - df["oldbalanceOrg"]
df["errorDest"] = df["oldbalanceDest"] + df["amount"] - df["newbalanceDest"]

# Receiver fan-in: rows into the same receiver in the last 7 days (168 steps), past only.
# Senders almost never repeat, so this is close to "distinct senders".
df["dest_code"] = pd.factorize(df["nameDest"])[0].astype("int64")
df = df.sort_values(["dest_code", "step"]).reset_index(drop=True)
code = df["dest_code"].to_numpy()
step = df["step"].to_numpy().astype("int64")
key = code * 1000 + step
low = code * 1000 + np.maximum(step - 167, 0)
df["dest_rows_7d"] = np.arange(len(df)) - np.searchsorted(key, low, side="left") + 1

# ---------- Time split ----------
CUT = 520
train, test = df[df.step <= CUT], df[df.step > CUT]
print(f"Train: {len(train):,} rows, fraud {int(train.isFraud.sum()):,}")
print(f"Test:  {len(test):,} rows, fraud {int(test.isFraud.sum()):,}")

# ---------- Does fan-in differ for fraud? ----------
print("\nReceiver rows in last 7 days, test period:")
print(test.groupby("isFraud")["dest_rows_7d"].describe().round(1).to_string())

# ---------- A one-line rule: sender had money and was drained to exactly zero ----------
y = test["isFraud"].to_numpy()
drained = ((test.oldbalanceOrg > 0) & (test.newbalanceOrig == 0)).to_numpy()
tp = int((drained & (y == 1)).sum())
print(f"\nRule 'balance drained to zero': flags {int(drained.sum()):,}, "
      f"precision {tp / max(int(drained.sum()), 1):.3f}, recall {tp / int(y.sum()):.2f}")

# ---------- Compare feature sets ----------
BAL = ["oldbalanceOrg", "newbalanceOrig", "oldbalanceDest", "newbalanceDest",
       "errorOrig", "errorDest"]
BASE = ["is_transfer", "amount", "hour"]
SETS = {
    "A. All features": BASE + BAL + ["dest_rows_7d"],
    "B. Balance columns only": ["is_transfer"] + BAL,
    "C. No balance, with fan-in": BASE + ["dest_rows_7d"],
    "D. No balance, no fan-in": BASE,
        "E. Amount and type only": ["is_transfer", "amount"],
    "F. Amount, type, fan-in": ["is_transfer", "amount", "dest_rows_7d"],
}

rows = []
k = int(y.sum())
for name, feats in SETS.items():
    model = HistGradientBoostingClassifier(max_iter=150, class_weight="balanced",
                                           random_state=42)
    model.fit(train[feats], train["isFraud"])
    p = model.predict_proba(test[feats])[:, 1]
    top = np.argsort(-p)[:k]
    rows.append({"Feature set": name,
                 "Avg precision": round(average_precision_score(y, p), 3),
                 "Precision at k": round(float(y[top].mean()), 3)})
    print("done:", name)

print(f"\nBaseline average precision (random guessing): {y.mean():.4f}")
print("Precision at k = precision when flagging exactly as many rows as there are fraud rows.\n")
res = pd.DataFrame(rows)
print(res.to_string(index=False))
res.to_csv("docs/paysim_results.csv", index=False)

print("\nSingle-feature models (avg precision, test period):")
single = {}
for feat in ["errorOrig", "errorDest", "oldbalanceOrg", "newbalanceOrig",
             "oldbalanceDest", "newbalanceDest", "amount", "hour",
             "is_transfer", "dest_rows_7d"]:
    m = HistGradientBoostingClassifier(max_iter=100, class_weight="balanced",
                                       random_state=42)
    m.fit(train[[feat]], train["isFraud"])
    p = m.predict_proba(test[[feat]])[:, 1]
    single[feat] = round(average_precision_score(y, p), 3)
print(pd.Series(single).sort_values(ascending=False).to_string())