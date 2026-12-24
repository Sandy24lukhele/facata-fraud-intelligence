import pandas as pd

df = pd.read_csv("data/real/mpesa_synthetic.csv")
df["ratio"] = df.amount / df.sender_balance_before.clip(lower=1)

# 1. Do fraud rows break the bookkeeping? (a sign of a leak)
df["sender_gap"] = (df.sender_balance_before - df.sender_balance_after - df.amount).abs()
df["recv_gap"] = (df.receiver_balance_after - df.receiver_balance_before - df.amount).abs()
bad = (df.sender_gap > 0.01) | (df.recv_gap > 0.01)
print("Rows where balances don't match the amount:", int(bad.sum()))
print(df[bad].is_fraud.value_counts().to_string() if bad.any() else "  none")

# 2. How different is the share of the balance spent?
print("\nAmount as a share of sender balance:")
print(df.groupby("is_fraud").ratio.describe().round(3).to_string())

# 3. A single rule, threshold chosen on months 1-9 only, tested once on 10-12
train, test = df[df.month_2026 <= 9], df[df.month_2026 >= 10]
print("\nRule: amount/balance >= threshold")
print("thresh   train prec  train rec   test prec  test rec")
for th in [0.1, 0.2, 0.3, 0.5, 0.7, 0.9]:
    out = []
    for d in (train, test):
        f = d.ratio >= th
        tp = int((f & (d.is_fraud == 1)).sum())
        out += [tp / max(int(f.sum()), 1), tp / int(d.is_fraud.sum())]
    print(f"{th:>5}   {out[0]:>10.2f} {out[1]:>10.2f} {out[2]:>11.2f} {out[3]:>9.2f}")