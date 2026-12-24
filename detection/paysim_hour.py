import glob

import pandas as pd

path = next(f for f in glob.glob("data/real/*.csv")
            if "nameOrig" in pd.read_csv(f, nrows=0).columns)

parts = []
for chunk in pd.read_csv(path, usecols=["step", "type", "isFraud"], chunksize=500_000):
    parts.append(chunk[chunk["type"].isin(["TRANSFER", "CASH_OUT"])])
df = pd.concat(parts)
df["hour"] = df["step"] % 24
df["period"] = (df["step"] > 520).map({False: "train (steps 1-520)", True: "test (steps 521+)"})

for name, g in df.groupby("period"):
    t = g.groupby("hour")["isFraud"].agg(rows="count", fraud="sum")
    t["fraud_rate_%"] = (100 * t["fraud"] / t["rows"]).round(2)
    print(f"\n{name}")
    print(t.to_string())