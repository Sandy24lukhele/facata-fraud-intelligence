import pandas as pd

# ---------- Load data ----------
df = pd.read_csv("data/transactions.csv", parse_dates=["timestamp"])
cust = pd.read_csv("data/customers.csv")
df = df.merge(cust[["account_id", "avg_amount", "usual_device"]], on="account_id", how="left")
df = df.sort_values(["account_id", "timestamp"]).reset_index(drop=True)

# ---------- Rule 1: Velocity (more than 5 txns in 10 minutes) ----------
def velocity_flag(group):
    times = group["timestamp"]
    counts = times.apply(
        lambda t: ((times >= t - pd.Timedelta(minutes=10)) & (times <= t)).sum()
    )
    return counts > 2

df["r_velocity"] = df.groupby("account_id", group_keys=False).apply(velocity_flag)

# ---------- Rule 2: SIM swap + large amount ----------
df["r_sim_swap"] = (df["sim_changed_48h"] == "yes") & (df["amount"] > 3 * df["avg_amount"])

# ---------- Rule 3: New device + new receiver + high amount ----------
known = df.groupby("account_id")["receiver_id"].transform(
    lambda s: s.map(s.value_counts())
)
df["r_new_device_receiver"] = (
    (df["device_id"] != df["usual_device"])
    & (known <= 1)
    & (df["amount"] > 3 * df["avg_amount"])
)

# ---------- Rule 4:upfront-fee-for-job/loan ----------
("Job or loan offer with upfront fee",
 r"\b(registration fee|processing fee|upfront|guaranteed (job|loan)|loan approved|pay a fee)\b", 3, ...)

# ---------- Rule 5: Amount spike (>3x average), extra if at night ----------
hour = df["timestamp"].dt.hour
df["r_amount_spike"] = df["amount"] > 3 * df["avg_amount"]
df["r_night"] = hour.isin([0, 1, 2, 3, 4, 5]) & df["r_amount_spike"]

# ---------- Risk score ----------
df["risk_score"] = (
    df["r_velocity"].astype(int) * 3
    + df["r_sim_swap"].astype(int) * 4
    + df["r_new_device_receiver"].astype(int) * 3
    + df["r_amount_spike"].astype(int) * 2
    + df["r_night"].astype(int) * 2
)

THRESHOLD = 3
df["flagged"] = df["risk_score"] >= THRESHOLD

# ---------- Evaluate (uses the hidden labels ONLY here) ----------
tp = ((df["flagged"]) & (df["is_fraud"] == 1)).sum()
fp = ((df["flagged"]) & (df["is_fraud"] == 0)).sum()
fn = ((~df["flagged"]) & (df["is_fraud"] == 1)).sum()
total_fraud = (df["is_fraud"] == 1).sum()

print(f"Threshold: {THRESHOLD}")
print(f"Fraud rows caught: {tp} of {total_fraud} ({tp / total_fraud:.0%})")
print(f"False positives:   {fp} of {(df['is_fraud'] == 0).sum()} normal rows ({fp / (df['is_fraud'] == 0).sum():.1%})")
print(f"Missed fraud rows: {fn}")

print("\nDetection by fraud pattern:")
fraud = df[df["is_fraud"] == 1]
print(fraud.groupby("fraud_pattern")["flagged"].agg(["sum", "count"]).rename(
    columns={"sum": "caught", "count": "total"}))

df.to_csv("data/scored_transactions.csv", index=False)
print("\nSaved data/scored_transactions.csv")

cases = fraud.groupby(["account_id", "fraud_pattern"])["flagged"].any()
print(f"\nFraud cases caught: {cases.sum()} of {len(cases)}")
print(cases.groupby("fraud_pattern").agg(["sum", "count"]))