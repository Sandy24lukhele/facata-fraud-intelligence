import pandas as pd

df = pd.read_csv("data/real/mpesa_synthetic.csv")
df["ratio"] = df.amount / df.sender_balance_before.clip(lower=1)

over = df.ratio > 1
print("Amount greater than sender balance vs fraud:")
print(pd.crosstab(over, df.is_fraud).to_string())

f = df[over]
print("\nWhen amount > balance, how is the balance after computed?")
print("  sender balance after == 0:", f"{(f.sender_balance_after == 0).mean():.0%}")
print("  sender balance after < 0: ", f"{(f.sender_balance_after < 0).mean():.0%}")

missed = df[(df.is_fraud == 1) & (df.ratio < 0.9)]
normal = df[df.is_fraud == 0]
print(f"\nFraud rows below 0.9 of balance: {len(missed):,}")
for col in ["amount", "ratio", "hour"]:
    print(f"\n{col}: missed fraud vs normal")
    print(pd.DataFrame({"missed fraud": missed[col].describe(),
                        "normal": normal[col].describe()}).round(2).to_string())