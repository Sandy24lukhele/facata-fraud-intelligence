"""Facata scam simulator for Eswatini - v2, corrected copy.

Run from the project root:  python data/facata_simulator_v2_fixed.py
Writes data/facata_messages.csv, data/facata_transactions.csv, data/facata_calls.csv

What changed from the original v2 (each marked FIX n below):
  FIX 1  crash: normal-message fields were plain values, but _fill() calls random.choice() on them
  FIX 2  fake and genuine eWallet SMS now come from ONE builder (same senders, ref formats and
         balance logic), so text alone cannot separate them. Before, sender names and ref
         prefixes gave it away.
  FIX 3  receivers: customers pay their own few contacts, plus shops. The original had only 80
         receivers for 300 customers, so every receiver collected ~25 senders a week.
  FIX 4  scam receivers no longer start with "SCAM"; they are ordinary-looking account ids
         that normal customers also sometimes pay.
  FIX 5  amounts: normal customers also pay round amounts, and also make large planned payments
         (rent, school fees), so "round" or "large" alone is not proof of fraud.
  FIX 6  devices: each account has a usual device; victims pay from their OWN phone.
  FIX 7  calls: normal customers receive calls too, and scam numbers are not a tidy list.
  FIX 8  bank impersonation: no fake "credential_phish" row (it only existed to mark the label).
         The takeover that follows is modelled instead: a large payment from a new device.
  FIX 9  scam timing starts on day 4, so accounts have some history when attacked.

Source labels ("verified"/"inferred") are the author's own and were not independently checked.
Inferred templates should be reviewed by a native speaker.
Everything here is synthetic. Real Facata is also reported as callers (posing as bank, mobile
money or police staff) talking victims into entering codes on their phones; that variant is
not modelled yet.
"""
import csv
import os
import random
from datetime import datetime, timedelta

random.seed(42)

# ---------------------------------------------------------------- messages
SENDERS = ["Sipho Dlamini", "Thabo M.", "Nomsa K.", "Mlungisi N.", "Zanele S.",
           "Lindiwe Mkhize", "Thabo Simelane"]
REF_PREFIXES = ["EW", "MTN", "TXN"]


def ewallet_sms():
    """FIX 2: used for BOTH the fake (scam) and the genuine-format notifications."""
    amount = random.choice([300, 500, 800, 1000, 1200, 1500, 2000])
    sender = random.choice(SENDERS)
    ref = random.choice(REF_PREFIXES) + f"{random.randint(0, 999999):06d}"
    balance = amount + random.randint(0, 1500)
    if random.random() < 0.5:
        return (f"You have received E{amount} from {sender}. Ref: {ref}. "
                f"Your new balance is E{balance}.")
    d, m = random.randint(1, 28), random.randint(1, 12)
    return (f"E{amount} received from {sender} on {d}/{m}/2026. "
            f"Transaction ID: {ref}. Thank you for using eWallet.")


TEMPLATES = [
    {"id": "A1_verified", "variant": "upfront_fee_job", "source": "verified",
     "text": ("sawubona Nkhosi , ngabe unguye yini {surname} lofuna umsebenti "
              "{sector}. Cela ungisendele imininingwane yakho , kanye nemali "
              "lenganga E{amount} kule nombolo  ngitokulungisela."),
     "fields": {"surname": ["Dlamini", "Mkhize", "Simelane", "Nkambule"],
                "sector": ["emasotjeni", "emaphoyiseni", "emkhabhini"],
                "amount": [1500, 2000, 2500, 3000]}},
    {"id": "C1_inferred", "variant": "bank_impersonation", "source": "inferred",
     "text": ("UMTN: Your account has been suspended. Call 7{phone} and provide "
              "your PIN to reactivate within 24 hours."),
     "fields": {"phone": ["6123456", "7999888", "7000111"]}},
    {"id": "C2_inferred", "variant": "bank_impersonation", "source": "inferred",
     "text": ("Eswatini Bank: suspicious activity on your account. Verify at "
              "http://{domain}.{tld}/verify to avoid closure."),
     "fields": {"domain": ["eswatini-bank", "secure-wallet", "mbank-verify"],
                "tld": ["xyz", "top", "click", "info"]}},
]

NORMAL_TEMPLATES = [
    "Hi {name}, are we still meeting at {time}?",
    "Your electricity token of E{amount} was successful. Thank you.",
    "Sawubona {name}, unjani? Ngicela ungifonele.",
    "Your airtime purchase of E{amount} was successful.",
    "__EWALLET__",     # genuine-format eWallet notification (the hard negatives)
]


def _fill(template, fields):
    out = template
    for k, choices in fields.items():
        out = out.replace("{" + k + "}", str(random.choice(choices)))   # FIX 1: choices are lists
    return out


def generate_messages(n_scam_per_template=400, n_normal=2500):
    rows, msg_id = [], 0

    def add(text, label, variant, source, tid):
        nonlocal msg_id
        msg_id += 1
        rows.append({"msg_id": f"M{msg_id:06d}", "text": text, "label": label,
                     "variant": variant, "source": source, "template_id": tid})

    for tpl in TEMPLATES:
        for _ in range(n_scam_per_template):
            add(_fill(tpl["text"], tpl["fields"]), 1, tpl["variant"], tpl["source"], tpl["id"])
    for _ in range(2 * n_scam_per_template):                       # fake eWallet scam texts
        add(ewallet_sms(), 1, "fake_ewallet_reverse", "verified", "B_verified")
    for _ in range(n_normal):
        tpl = random.choice(NORMAL_TEMPLATES)
        if tpl == "__EWALLET__":
            add(ewallet_sms(), 0, "normal", "synthetic", "N_ewallet")
        else:
            add(_fill(tpl, {"name": ["Thabo", "Lindiwe", "Sipho", "Nomsa"],
                            "time": ["5pm", "6pm", "lunch"],
                            "amount": [50, 100, 200, 500, 1000]}),
                0, "normal", "synthetic", "N")
    random.shuffle(rows)
    return rows


# ---------------------------------------------------------------- events
N_CUSTOMERS, DAYS, FRAUD_FRACTION = 300, 30, 0.20
MULES = [f"ACC{300 + i:03d}" for i in range(40)]          # FIX 4: ordinary-looking ids
MERCHANTS = [f"SHOP{i:03d}" for i in range(1, 21)]
SCAM_POOL = [f"+26876{random.randint(100000, 999999)}" for _ in range(25)]
NORMAL_POOL = [f"+26879{random.randint(100000, 999999)}" for _ in range(400)]


def other_account():
    return f"ACC{random.randint(0, 339):03d}"             # may be a customer or a mule


def normal_txn(acc, device, contacts, ts, n):
    if random.random() < 0.03:                             # FIX 5: large planned payment
        amount = float(random.choice([500, 800, 1000, 1500, 2000, 2500, 3000]))
        receiver = (random.choice(contacts + MERCHANTS) if random.random() < 0.5
                    else other_account())
    else:
        amount = (float(random.choice([50, 100, 200, 300, 500])) if random.random() < 0.35
                  else round(random.lognormvariate(4.0, 0.8), 2))
        receiver = (random.choice(contacts) if random.random() < 0.80
                    else random.choice(MERCHANTS) if random.random() < 0.5
                    else other_account())
    return {"txn_id": f"T{n:07d}", "timestamp": ts.isoformat(), "account_id": acc,
            "receiver_id": receiver, "amount": amount,
            "device_id": device if random.random() > 0.04 else f"DEV_ALT{random.randint(0, 299):03d}",
            "sim_changed_48h": "no", "txn_type": random.choice(["send", "pay", "airtime"]),
            "is_fraud": 0, "fraud_variant": ""}


def fraud_txn(n, acc, ts, receiver, amount, device):
    return {"txn_id": f"T{n:07d}", "timestamp": ts.isoformat(), "account_id": acc,
            "receiver_id": receiver, "amount": float(amount), "device_id": device,
            "sim_changed_48h": "no", "txn_type": "send", "is_fraud": 1, "fraud_variant": ""}


def generate_events():
    transactions, calls = [], []
    n = c = 0
    base = datetime(2026, 1, 1)
    for i in range(N_CUSTOMERS):
        acc, device = f"ACC{i:03d}", f"DEV{i:03d}"            # FIX 6
        contacts = [f"ACC{random.choice([j for j in range(300) if j != i]):03d}" for _ in range(4)]
        variant = (random.choice(["upfront_fee_job", "fake_ewallet_reverse", "bank_impersonation"])
                   if random.random() < FRAUD_FRACTION else None)

        for _ in range(random.randint(15, 40)):
            ts = base + timedelta(days=random.randint(0, DAYS - 1), hours=random.randint(7, 21),
                                  minutes=random.randint(0, 59))
            n += 1
            transactions.append(normal_txn(acc, device, contacts, ts, n))
        for _ in range(random.randint(2, 8)):                  # FIX 7: normal calls
            c += 1
            calls.append({"call_id": f"CALL{c:06d}",
                          "timestamp": (base + timedelta(days=random.randint(0, DAYS - 1),
                                        hours=random.randint(7, 21),
                                        minutes=random.randint(0, 59))).isoformat(),
                          "account_id": acc, "caller_number": random.choice(NORMAL_POOL),
                          "duration_sec": random.randint(10, 600), "linked_msg_id": "",
                          "label": 0, "variant": "normal"})
        if variant is None:
            continue

        t0 = base + timedelta(days=random.randint(4, DAYS - 1),          # FIX 9
                              hours=random.randint(8, 20), minutes=random.randint(0, 59))
        mule = random.choice(MULES)

        if variant == "fake_ewallet_reverse":
            t1 = t0 + timedelta(minutes=random.randint(2, 15))
            c += 1
            calls.append({"call_id": f"CALL{c:06d}", "timestamp": t1.isoformat(), "account_id": acc,
                          "caller_number": (random.choice(SCAM_POOL) if random.random() < 0.6
                                            else f"+26876{random.randint(100000, 999999)}"),
                          "duration_sec": random.randint(45, 300), "linked_msg_id": "",
                          "label": 1, "variant": variant})
            if random.random() < 0.85:                        # 15% hang up without paying
                n += 1
                t = fraud_txn(n, acc, t1 + timedelta(minutes=random.randint(1, 20)), mule,
                              random.choice([300, 500, 800, 1000, 1200, 1500, 2000]), device)
                t["fraud_variant"] = variant
                transactions.append(t)
        elif variant == "upfront_fee_job":
            n += 1
            t = fraud_txn(n, acc, t0 + timedelta(hours=random.randint(0, 6), minutes=random.randint(0, 59)),
                          mule, random.choice([1500, 2000, 2500, 3000]), device)
            t["fraud_variant"] = variant
            transactions.append(t)
        else:                                                  # FIX 8: takeover, not a marker row
            n += 1
            t = fraud_txn(n, acc, t0 + timedelta(days=random.randint(1, 3), minutes=random.randint(0, 300)),
                          mule, random.choice([1000, 1500, 2000, 2500, 3000]),
                          f"DEV_NEW{random.randint(0, 9999):04d}")
            t["fraud_variant"] = variant
            transactions.append(t)

    transactions.sort(key=lambda r: r["timestamp"])
    calls.sort(key=lambda r: r["timestamp"])
    return transactions, calls


def write(path, rows):
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        w.writeheader()
        w.writerows(rows)


if __name__ == "__main__":
    os.makedirs("data", exist_ok=True)
    msgs = generate_messages()
    write("data/facata_messages.csv", msgs)
    print(f"messages: {len(msgs)} rows ({sum(m['label'] for m in msgs)} scam)")
    txns, calls = generate_events()
    write("data/facata_transactions.csv", txns)
    write("data/facata_calls.csv", calls)
    print(f"transactions: {len(txns)} rows ({sum(t['is_fraud'] for t in txns)} fraud)")
    print(f"calls: {len(calls)} rows ({sum(c['label'] for c in calls)} scam)")
