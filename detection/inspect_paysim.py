import glob
import pandas as pd

# ---------- Find the PaySim file by its columns (skips the M-Pesa file) ----------
path = None
for f in glob.glob("data/real/*.csv"):
    if "nameOrig" in pd.read_csv(f, nrows=0).columns:
        path = f
        break
if path is None:
    raise SystemExit("No PaySim-style file found (needs a nameOrig column). Run: dir data\\real")
print("Using:", path)

# ---------- Pass 1: counts, in chunks ----------
total = fraud = flagged = 0
type_rows, type_fraud = {}, {}
zero_fraud = zero_normal = 0       # newbalanceOrig == 0, TRANSFER/CASH_OUT only
tc_fraud = tc_normal = 0           # TRANSFER/CASH_OUT rows
step_min, step_max = 10**9, 0

for chunk in pd.read_csv(path, chunksize=500_000):
    total += len(chunk)
    fraud += int(chunk["isFraud"].sum())
    flagged += int(chunk["isFlaggedFraud"].sum())
    step_min = min(step_min, int(chunk["step"].min()))
    step_max = max(step_max, int(chunk["step"].max()))
    for t, n in chunk["type"].value_counts().items():
        type_rows[t] = type_rows.get(t, 0) + int(n)
    for t, n in chunk.loc[chunk["isFraud"] == 1, "type"].value_counts().items():
        type_fraud[t] = type_fraud.get(t, 0) + int(n)
    tc = chunk[chunk["type"].isin(["TRANSFER", "CASH_OUT"])]
    f, nf = tc[tc["isFraud"] == 1], tc[tc["isFraud"] == 0]
    tc_fraud += len(f)
    tc_normal += len(nf)
    zero_fraud += int((f["newbalanceOrig"] == 0).sum())
    zero_normal += int((nf["newbalanceOrig"] == 0).sum())

print("\nColumns:", list(chunk.columns))
print(f"\nTotal rows: {total:,}")
print(f"Fraud rows: {fraud:,} ({fraud / total:.3%})")
print(f"Flagged by the simulator's own rule: {flagged:,}")
print(f"Steps (hours): {step_min} to {step_max}")

print("\nRows by type:")
for t, n in type_rows.items():
    print(f"  {t:<9} {n:>10,}   fraud: {type_fraud.get(t, 0):,}")

print("\nSender balance after the transaction == 0 (TRANSFER and CASH_OUT only):")
print(f"  fraud rows:  {zero_fraud / max(tc_fraud, 1):.1%}")
print(f"  normal rows: {zero_normal / max(tc_normal, 1):.1%}")

# ---------- Pass 2: do accounts repeat? ----------
ids = pd.read_csv(path, usecols=["nameOrig", "nameDest"])
orig = ids["nameOrig"].value_counts()
dest = ids["nameDest"].value_counts()
print(f"\nUnique senders:   {len(orig):,}   (rows per sender: max {orig.max()}, "
      f"senders with 2+ rows: {(orig >= 2).sum():,})")
print(f"Unique receivers: {len(dest):,}   (rows per receiver: max {dest.max()}, "
      f"receivers with 2+ rows: {(dest >= 2).sum():,})")
print(f"Receivers that are merchants (name starts with M): "
      f"{ids['nameDest'].str.startswith('M').mean():.1%} of rows")
print("\nBusiest receivers:")
print(dest.head(5).to_string())