import random
from datetime import datetime, timedelta

import numpy as np
import pandas as pd

random.seed(42)
np.random.seed(42)

N_CUSTOMERS = 300
START = datetime(2026, 10, 1)
DAYS = 30

# ---------- 1. Fake customers ----------
customers = []
for i in range(N_CUSTOMERS):
    customers.append({
        "account_id": f"ACC{i:04d}",
        "avg_amount": round(np.random.lognormal(mean=4.5, sigma=0.5), 2),  # typical E amount
        "usual_device": f"DEV{i:04d}",
        "usual_town": random.choice(["Mbabane", "Manzini", "Matsapha", "Nhlangano", "Siteki", "Piggs Peak"]),
    })
cust_df = pd.DataFrame(customers)

rows = []
txn_counter = 0


def add_txn(acc, ts, amount, ttype, receiver, device, town, sim_changed, is_fraud, pattern):
    global txn_counter
    txn_counter += 1
    rows.append({
        "txn_id": f"TXN{txn_counter:06d}",
        "timestamp": ts,
        "account_id": acc,
        "receiver_id": receiver,
        "amount": round(amount, 2),
        "txn_type": ttype,
        "device_id": device,
        "town": town,
        "sim_changed_48h": sim_changed,
        "is_fraud": is_fraud,
        "fraud_pattern": pattern,
    })


# ---------- 2. Normal behaviour ----------
TOWNS = ["Mbabane","Mankayane", "Manzini","Malkerns", "Matsapha", "Nhlangano", "Siteki", "Piggs Peak"]

for _, c in cust_df.iterrows():
    n = np.random.randint(15, 40)
    contacts = [f"ACC{random.randint(0, N_CUSTOMERS - 1):04d}" for _ in range(4)]
    for _ in range(n):
        day = random.randint(0, DAYS - 1)
        hour = int(np.clip(np.random.normal(13, 4), 6, 21))
        if random.random() < 0.03:                      # occasional late-night use
            hour = random.choice([0, 1, 2, 3, 4, 5, 22, 23])
        ts = START + timedelta(days=day, hours=hour, minutes=random.randint(0, 59))

        amount = max(5, np.random.normal(c["avg_amount"], c["avg_amount"] * 0.3))
        if random.random() < 0.02:                      # occasional big purchase
            amount *= random.uniform(3, 6)

        device = c["usual_device"]
        if random.random() < 0.04:                      # second phone or borrowed phone
            device = f"DEV_ALT{random.randint(0, 299):03d}"

        town = c["usual_town"]
        if random.random() < 0.08:                      # travelling
            town = random.choice(TOWNS)

        receiver = random.choice(contacts)
        if random.random() < 0.10:                      # paying someone new
            receiver = f"ACC{random.randint(0, N_CUSTOMERS - 1):04d}"

        add_txn(c["account_id"], ts, amount,
                random.choice(["send", "send", "airtime", "cash_out", "bill_pay"]),
                receiver, device, town, "no", 0, "none")

# ---------- 3. Planted fraud ----------
victims = cust_df.sample(150, random_state=1).reset_index(drop=True)
mule_accounts = [f"MULE{i:03d}" for i in range(8)]   # fake "fraudster" receiving accounts

for idx, v in victims.iterrows():
    base = START + timedelta(days=random.randint(2, DAYS - 2), hours=random.randint(0, 23))
    acc = v["account_id"]
    pattern = idx % 4

    if pattern == 0:
        # P1: velocity - many small transfers within minutes
        for k in range(random.randint(6, 10)):
            add_txn(acc, base + timedelta(minutes=k * 1.5), random.uniform(20, 80),
                    "send", random.choice(mule_accounts), "DEV_UNKNOWN", "Unknown", "no", 1, "velocity")

    elif pattern == 1:
        # P2: SIM swap then big cash-out
        add_txn(acc, base, v["avg_amount"] * random.uniform(8, 15), "cash_out",
                random.choice(mule_accounts), "DEV_NEW", "Unknown", "yes", 1, "sim_swap_cashout")

    elif pattern == 2:
        # P3: new device + new receiver + high amount
        add_txn(acc, base, v["avg_amount"] * random.uniform(5, 10), "send",
                random.choice(mule_accounts), "DEV_NEW", v["usual_town"], "no", 1, "new_device_new_receiver")

    else:
        # P4: late night, far above normal behaviour
        night = base.replace(hour=random.choice([1, 2, 3, 4]))
        add_txn(acc, night, v["avg_amount"] * random.uniform(6, 12), "send",
                random.choice(mule_accounts), v["usual_device"], v["usual_town"], "no", 1, "late_night_spike")

# ---------- 4. Save ----------
df = pd.DataFrame(rows).sort_values("timestamp").reset_index(drop=True)
df.to_csv("data/transactions.csv", index=False)
cust_df.to_csv("data/customers.csv", index=False)

print(f"Total transactions: {len(df)}")
print(f"Fraud transactions: {df['is_fraud'].sum()} ({df['is_fraud'].mean():.1%})")
print(df['fraud_pattern'].value_counts())