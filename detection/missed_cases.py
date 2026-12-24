import json
import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from engine.scoring import FraudEngine  # noqa: E402

config = json.load(open(sys.argv[1])) if len(sys.argv) > 1 else None
df = pd.read_csv("data/transactions.csv", parse_dates=["timestamp"])
df = df.sort_values("timestamp", kind="stable").reset_index(drop=True)

engine = FraudEngine(config)
flagged, has_history = [], []
for rec in df.to_dict("records"):
    r = engine.score(rec)
    flagged.append(r["flagged"])
    has_history.append(r["history_available"])
df["flagged"], df["has_history"] = flagged, has_history

fraud = df[df.is_fraud == 1]
case = (fraud.groupby(["account_id", "fraud_pattern"])
        .agg(caught=("flagged", "any"), rows=("flagged", "size"),
             judged_on_history=("has_history", "any")).reset_index())
print("Cases by pattern:")
print(case.groupby("fraud_pattern").agg(
    cases=("account_id", "size"), missed=("caught", lambda s: int((~s).sum()))).to_string())

missed = case[~case.caught]
print(f"\nMissed cases: {len(missed)}")
print(f"  ...where the account had too little history when the fraud happened: "
      f"{int((~missed.judged_on_history).sum())}")
print(f"  ...where the account had enough history but still wasn't flagged: "
      f"{int(missed.judged_on_history.sum())}")