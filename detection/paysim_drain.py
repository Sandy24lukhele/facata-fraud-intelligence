import glob

import pandas as pd

path = next(f for f in glob.glob("data/real/*.csv")
            if "nameOrig" in pd.read_csv(f, nrows=0).columns)

parts = []
cols = ["step", "type", "amount", "oldbalanceOrg", "isFraud"]
for chunk in pd.read_csv(path, usecols=cols, chunksize=500_000):
    parts.append(chunk[chunk["type"].isin(["TRANSFER", "CASH_OUT"])])
df = pd.concat(parts)

# Uses only values known BEFORE the transaction is approved
df["flag"] = (df["oldbalanceOrg"] > 0) & (df["amount"] >= df["oldbalanceOrg"])

for name, d in [("train (steps 1-520)", df[df.step <= 520]),
                ("test (steps 521+)", df[df.step > 520])]:
    print(f"\n{name}")
    for label, g in [("all", d)] + [(t, d[d.type == t]) for t in ["TRANSFER", "CASH_OUT"]]:
        n = int(g.flag.sum())
        tp = int((g.flag & (g.isFraud == 1)).sum())
        print(f"  {label:<9} flags {n:>8,}   precision {tp / max(n, 1):.3f}   "
              f"recall {tp / max(int(g.isFraud.sum()), 1):.3f}")