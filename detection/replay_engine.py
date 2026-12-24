"""Back-test the real-time engine on a transaction file.

Usage (from the project root):
    python detection/replay_engine.py
    python detection/replay_engine.py --input my_history.csv --map amount=amt,account_id=customer
    python detection/replay_engine.py --config engine_config.json

Replays transactions in time order, one at a time, exactly as the live engine would
see them. If the file has a label column (default is_fraud), it reports detection
and false alarms. Without labels it reports how many alerts the engine would raise.
"""
import argparse
import json
import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from engine.scoring import FraudEngine  # noqa: E402

REQUIRED = ["txn_id", "timestamp", "account_id", "receiver_id", "amount"]

ap = argparse.ArgumentParser()
ap.add_argument("--input", default="data/transactions.csv")
ap.add_argument("--config", default=None, help="JSON file overriding engine settings")
ap.add_argument("--map", default="", help="rename columns, e.g. amount=amt,account_id=customer")
ap.add_argument("--label", default="is_fraud", help="label column, if the file has one")
ap.add_argument("--output", default="docs/replay_scored.csv")
args = ap.parse_args()

df = pd.read_csv(args.input)
if args.map:
    df = df.rename(columns=dict(pair.split("=") for pair in args.map.split(",")))
missing = [c for c in REQUIRED if c not in df.columns]
if missing:
    raise SystemExit(f"Missing columns: {missing}. Use --map to rename your columns.")
df["timestamp"] = pd.to_datetime(df["timestamp"])
df = df.sort_values("timestamp", kind="stable").reset_index(drop=True)

config = json.load(open(args.config)) if args.config else None
engine = FraudEngine(config)

scores, flags, reasons = [], [], []
for rec in df.to_dict("records"):
    r = engine.score(rec)
    scores.append(r["risk_score"])
    flags.append(r["flagged"])
    reasons.append("; ".join(x["rule"] for x in r["reasons"]))
df["risk_score"], df["flagged"], df["reasons"] = scores, flags, reasons
Path(args.output).parent.mkdir(parents=True, exist_ok=True)
df.to_csv(args.output, index=False)

print(f"Transactions replayed: {len(df):,}")
print(f"Flagged transactions:  {int(df.flagged.sum()):,} ({df.flagged.mean():.2%})")
print(f"Accounts alerted:      {df.loc[df.flagged, 'account_id'].nunique():,} "
      f"of {df.account_id.nunique():,}")
print("\nRules that fired:")
print(df.loc[df.flagged, "reasons"].str.split("; ").explode().value_counts().to_string())

if args.label in df.columns:
    y = df[args.label] == 1
    tp = int((df.flagged & y).sum())
    fp = int((df.flagged & ~y).sum())
    fraud_accts = set(df.loc[y, "account_id"])
    alerted = set(df.loc[df.flagged, "account_id"])
    print(f"\nFraud rows caught:       {tp:,} of {int(y.sum()):,} ({tp / max(int(y.sum()), 1):.0%})")
    print(f"False-positive rows:     {fp:,} of {int((~y).sum()):,} normal rows")
    print(f"Fraud accounts alerted:  {len(fraud_accts & alerted)} of {len(fraud_accts)}")
    print(f"False-alarm accounts:    {len(alerted - fraud_accts)}")
    print("\nNote: the first few transactions of every account are never judged on behaviour "
          "(min_history), so early fraud on a new account is not caught.")
else:
    print(f"\nNo '{args.label}' column found, so detection could not be measured.")
