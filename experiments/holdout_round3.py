import random
from datetime import timedelta

import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestClassifier

random.seed(11)
np.random.seed(11)

df = pd.read_csv("data/transactions.csv", parse_dates=["timestamp"])
cust = pd.read_csv("data/customers.csv")
CUTOFF = pd.Timestamp("2026-10-22")

# ---------- Realistic slow-drip fraud ----------
already_fraud = set(df.loc[df["is_fraud"] == 1, "account_id"])
pool = cust[~cust["account_id"].isin(already_fraud)].sample(60, random_state=9)
train_victims, test_victims = pool.iloc[:30], pool.iloc[30:]
past_receivers = df.groupby("account_id")["receiver_id"].unique().to_dict()


def make_drip(victims, first_day, mule_base, tag):
    mules = [f"MULE{mule_base + i}" for i in range(2)]
    rows, n = [], 0
    for _, v in victims.iterrows():
        start = first_day + timedelta(days=random.randint(0, 3))
        mule = random.choice(mules)
        known = list(past_receivers.get(v["account_id"], [])) or [mule]
        for day in range(random.randint(4, 7)):
            for _ in range(random.randint(1, 3)):
                n += 1
                ts = start + timedelta(days=day, hours=random.randint(7, 22),
                                       minutes=random.randint(0, 59))
                rows.append({
                    "txn_id": f"{tag}{n:04d}", "timestamp": ts,
                    "account_id": v["account_id"],
                    "receiver_id": random.choice(known) if random.random() < 0.3 else mule,
                    "amount": round(v["avg_amount"] * random.uniform(0.6, 1.5), 2),
                    "txn_type": random.choice(["send", "send", "cash_out", "bill_pay"]),
                    "device_id": v["usual_device"], "town": v["usual_town"],
                    "sim_changed_48h": "no", "is_fraud": 1, "fraud_pattern": "slow_drip",
                })
    return rows


drip = make_drip(train_victims, pd.Timestamp("2026-10-03"), 300, "DRIPA") + \
       make_drip(test_victims, CUTOFF, 400, "DRIPB")
df = pd.concat([df, pd.DataFrame(drip)], ignore_index=True)

# ---------- Legitimate high-volume receivers (shops, utilities) ----------
shop_rows, m = [], 0
for s in range(8):
    for _ in range(150):
        c = cust.iloc[random.randrange(len(cust))]
        m += 1
        ts = pd.Timestamp("2026-10-01") + timedelta(
            days=random.randint(0, 29), hours=random.randint(8, 19),
            minutes=random.randint(0, 59))
        shop_rows.append({
            "txn_id": f"SHOP{m:05d}", "timestamp": ts,
            "account_id": c["account_id"], "receiver_id": f"SHOP{s:03d}",
            "amount": round(c["avg_amount"] * random.uniform(0.5, 1.5), 2),
            "txn_type": "bill_pay", "device_id": c["usual_device"],
            "town": c["usual_town"], "sim_changed_48h": "no",
            "is_fraud": 0, "fraud_pattern": "none",
        })
df = pd.concat([df, pd.DataFrame(shop_rows)], ignore_index=True)

# ---------- Stress test: aged mules and brand-new shops ----------
extra, k = [], 0
for mule in ["MULE400", "MULE401"]:                 # the drip mules of the test group
    for _ in range(3):                              # small payments early in the month
        c = cust.iloc[random.randrange(len(cust))]
        k += 1
        extra.append({
            "txn_id": f"AGED{k:03d}",
            "timestamp": pd.Timestamp("2026-10-01") + timedelta(
                days=random.randint(0, 3), hours=random.randint(9, 17)),
            "account_id": c["account_id"], "receiver_id": mule,
            "amount": round(c["avg_amount"] * random.uniform(0.5, 1.2), 2),
            "txn_type": "send", "device_id": c["usual_device"], "town": c["usual_town"],
            "sim_changed_48h": "no", "is_fraud": 0, "fraud_pattern": "none"})
for s in range(8, 11):                              # three new shops opening in the test period
    for _ in range(60):
        c = cust.iloc[random.randrange(len(cust))]
        k += 1
        extra.append({
            "txn_id": f"NEWSHOP{k:04d}",
            "timestamp": CUTOFF + timedelta(days=random.randint(0, 7),
                                            hours=random.randint(8, 19),
                                            minutes=random.randint(0, 59)),
            "account_id": c["account_id"], "receiver_id": f"SHOP{s:03d}",
            "amount": round(c["avg_amount"] * random.uniform(0.5, 1.5), 2),
            "txn_type": "bill_pay", "device_id": c["usual_device"], "town": c["usual_town"],
            "sim_changed_48h": "no", "is_fraud": 0, "fraud_pattern": "none"})
df = pd.concat([df, pd.DataFrame(extra)], ignore_index=True)

# ---------- Features ----------
df = df.merge(cust[["account_id", "avg_amount", "usual_device", "usual_town"]],
              on="account_id", how="left")
df = df.sort_values(["account_id", "timestamp"]).reset_index(drop=True)

df["amount_ratio"] = df["amount"] / df["avg_amount"]
df["hour"] = df["timestamp"].dt.hour
df["is_night"] = df["hour"].isin([0, 1, 2, 3, 4, 5]).astype(int)
df["new_device"] = (df["device_id"] != df["usual_device"]).astype(int)
df["odd_town"] = (df["town"] != df["usual_town"]).astype(int)
df["sim_changed"] = (df["sim_changed_48h"] == "yes").astype(int)
df["new_receiver"] = (df.groupby(["account_id", "receiver_id"]).cumcount() == 0).astype(int)

df["txn_10min"] = 0
df["txns_3d"] = 0.0
df["sent_3d_ratio"] = 0.0
for acc, g in df.groupby("account_id"):
    t = g["timestamp"].to_numpy()
    a = g["amount"].to_numpy()
    cs = np.cumsum(a)
    left10 = np.searchsorted(t, t - np.timedelta64(10, "m"), side="left")
    df.loc[g.index, "txn_10min"] = np.arange(len(t)) - left10 + 1
    left3d = np.searchsorted(t, t - np.timedelta64(3, "D"), side="left")
    before = np.where(left3d > 0, cs[left3d - 1], 0.0)
    df.loc[g.index, "txns_3d"] = np.arange(len(t)) - left3d + 1
    df.loc[g.index, "sent_3d_ratio"] = (cs - before) / g["avg_amount"].iloc[0]

df["receiver_senders_7d"] = 0.0
for rec, g in df.groupby("receiver_id"):
    g = g.sort_values("timestamp")
    t = g["timestamp"].to_numpy()
    who = g["account_id"].to_numpy()
    counts = []
    for i in range(len(t)):
        window = t[: i + 1] >= t[i] - np.timedelta64(7, "D")
        counts.append(len(set(who[: i + 1][window])))
    df.loc[g.index, "receiver_senders_7d"] = counts

df = pd.concat([df, pd.get_dummies(df["txn_type"], prefix="type").astype(int)], axis=1)
BASE = ["amount_ratio", "hour", "is_night", "new_device", "odd_town",
        "sim_changed", "new_receiver", "txn_10min"] + \
       [c for c in df.columns if c.startswith("type_")]
NEW = BASE + ["txns_3d", "sent_3d_ratio", "receiver_senders_7d"]

# ---------- Split ----------
train = df[df["timestamp"] < CUTOFF]
train_nodrip = train[train["fraud_pattern"] != "slow_drip"]
test = df[df["timestamp"] >= CUTOFF].copy()
y = test["is_fraud"] == 1
drip_mask = test["fraud_pattern"] == "slow_drip"
old_mask = y & ~drip_mask


def run(name, feats, train_df):
    rf = RandomForestClassifier(n_estimators=200, class_weight="balanced",
                                random_state=42, n_jobs=-1)
    rf.fit(train_df[feats], train_df["is_fraud"])
    proba = rf.predict_proba(test[feats])[:, 1]
    flag = pd.Series(proba >= 0.5, index=test.index)
    cases = test[drip_mask].assign(f=flag[drip_mask]).groupby("account_id")["f"].any()
    row = {
        "Model": name,
        "Old fraud recall": round(flag[old_mask].mean(), 2),
        "Drip rows caught": f"{int(flag[drip_mask].sum())}/{int(drip_mask.sum())}",
        "Drip cases caught": f"{int(cases.sum())}/{len(cases)}",
        "False positives": int((flag & ~y).sum()),
    }
    return row, rf, flag


r1, _, _ = run("1. Base features, no drip in training", BASE, train_nodrip)
r2, _, _ = run("2. New features, no drip in training", NEW, train_nodrip)
r3, rf3, flag3 = run("3. New features, drip in training", NEW, train)

results = pd.DataFrame([r1, r2, r3])
print(results.to_string(index=False))
results.to_csv("docs/holdout_round3b.csv", index=False)

# ---------- Catch rate by transfer number (model 3) ----------
d = test[drip_mask].copy()
d["flag"] = flag3[drip_mask]
d["nth"] = d.groupby("account_id").cumcount() + 1
print("\nCatch rate by transfer number (model 3):")
print(d.groupby("nth")["flag"].mean().round(2).to_string())

# ---------- Alerts: per transaction vs per account (model 3) ----------
test["flag"] = flag3
acc = test.groupby("account_id").agg(flagged=("flag", "sum"), fraud_rows=("is_fraud", "sum"))
alerted = acc[acc["flagged"] >= 1]
true_alerts = int((alerted["fraud_rows"] > 0).sum())
print(f"\nPer-transaction alerts: {int(test['flag'].sum())}")
print(f"Per-account alerts:     {len(alerted)} "
      f"({true_alerts} real fraud accounts, {len(alerted) - true_alerts} false alarms)")

imp = pd.Series(rf3.feature_importances_, index=NEW).sort_values(ascending=False)
print("\nTop features (model 3):\n", imp.head(6).round(3))

print(test.groupby("fraud_pattern")["receiver_senders_7d"].mean().round(1))

rf2 = RandomForestClassifier(n_estimators=200, class_weight="balanced",
                             random_state=42, n_jobs=-1)
rf2.fit(train_nodrip[NEW], train_nodrip["is_fraud"])
p2 = pd.Series(rf2.predict_proba(test[NEW])[:, 1], index=test.index)
print("\nModel 2 fraud probability on drip rows:")
print(p2[drip_mask].describe().round(2))

print("\nCutoff  drip rows caught  false positives")
for th in [0.1, 0.2, 0.3, 0.5]:
    f = p2 >= th
    print(f"{th:>6}  {int(f[drip_mask].sum()):>16}  {int((f & ~y).sum()):>15}")

fan = test["receiver_senders_7d"] >= 8
print(f"\nFan-in >= 8 rule: drip rows {int(fan[drip_mask].sum())}/{int(drip_mask.sum())}, "
      f"false positives {int((fan & ~y).sum())}")

fraud_accts = set(test.loc[y, "account_id"])

def report(label, f):
    flagged = set(test.loc[f, "account_id"])
    print(f"{label:<32} drip rows {int(f[drip_mask].sum()):>3}/{int(drip_mask.sum())}  "
          f"FP rows {int((f & ~y).sum()):>3}  "
          f"drip cases {test[drip_mask & f]['account_id'].nunique():>2}/30  "
          f"false-alarm accounts {len(flagged - fraud_accts):>3}")

print("\nStructural rules (no training):")
for th in [6, 8, 10, 12]:
    report(f"fan-in >= {th}", test["receiver_senders_7d"] >= th)
for th in [8, 10]:
    for n in [3, 4]:
        report(f"fan-in >= {th} and txns_3d >= {n}",
               (test["receiver_senders_7d"] >= th) & (test["txns_3d"] >= n))

        normal = test.loc[~y, "receiver_senders_7d"]
print("\nNormal receiver fan-in quantiles:")
print(normal.quantile([0.5, 0.9, 0.99, 0.999, 1.0]).round(1))

first_seen = df.groupby("receiver_id")["timestamp"].min()
test["receiver_age_days"] = (test["timestamp"] - test["receiver_id"].map(first_seen)).dt.days
print("\nReceiver age (days since first seen) by group:")
print(test.assign(g=np.where(drip_mask, "slow_drip", np.where(y, "other fraud", "normal")))
          .groupby("g")["receiver_age_days"].describe().round(1))

print("\nWith shops in the data:")
for th in [10, 12]:
    report(f"fan-in >= {th}", test["receiver_senders_7d"] >= th)
    report(f"fan-in >= {th} and age <= 14", (test["receiver_senders_7d"] >= th) & (test["receiver_age_days"] <= 14))

    SHOPS = {f"SHOP{s:03d}" for s in range(11)}
registered = test["receiver_id"].isin(SHOPS)
print("\nStress test:")
for th in [10, 12]:
    report(f"fan-in >= {th}", test["receiver_senders_7d"] >= th)
    report(f"fan-in >= {th} and age <= 14", (test["receiver_senders_7d"] >= th) & (test["receiver_age_days"] <= 14))
    report(f"fan-in >= {th}, not registered", (test["receiver_senders_7d"] >= th) & ~registered)