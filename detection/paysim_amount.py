import glob

import pandas as pd

path = next(f for f in glob.glob("data/real/*.csv")
            if "nameOrig" in pd.read_csv(f, nrows=0).columns)

parts = []
cols = ["step", "type", "amount", "oldbalanceOrg", "isFraud"]
for chunk in pd.read_csv(path, usecols=cols, chunksize=500_000):
    parts.append(chunk[chunk["type"].isin(["TRANSFER", "CASH_OUT"])])
df = pd.concat(parts)
df["period"] = df["step"].gt(520).map({False: "train", True: "test"})

for (t, p), g in df.groupby(["type", "period"]):
    print(f"\n{t} / {p}: amount by class")
    print(g.groupby("isFraud")["amount"].describe().round(0).to_string())

# Diagnostic only (balance columns are NOT used as features): is the fraud amount the whole balance?
fr = df[df["isFraud"] == 1]
print("\nFraud rows where amount equals the sender's whole starting balance:",
      f"{(fr['amount'] == fr['oldbalanceOrg']).mean():.1%}")
nm = df[(df["isFraud"] == 0) & (df["oldbalanceOrg"] > 0)]
print("Normal rows where amount equals the sender's whole starting balance:",
      f"{(nm['amount'] == nm['oldbalanceOrg']).mean():.1%}")