"""Look for shortcuts in the Facata simulated data BEFORE modelling it.
Run from the project root:  python detection/check_facata_leaks.py"""
import pandas as pd

t = pd.read_csv("data/facata_transactions.csv")
c = pd.read_csv("data/facata_calls.csv")
m = pd.read_csv("data/facata_messages.csv")
f, n = t[t.is_fraud == 1], t[t.is_fraud == 0]

print("1. Receiver id prefix (share of rows that are fraud):")
print((t.assign(prefix=t.receiver_id.str.extract(r"^([A-Za-z_]+)")[0]).groupby("prefix").is_fraud.mean().round(3)).to_string())
print(f"\n2. Whole-number amounts: fraud {(f.amount % 1 == 0).mean():.0%}   normal {(n.amount % 1 == 0).mean():.0%}")
big = {300, 500, 800, 1000, 1200, 1500, 2000, 2500, 3000}
print(f"3. Amount is one of the scam amounts: fraud {f.amount.isin(big).mean():.0%}   normal {n.amount.isin(big).mean():.1%}")
print(f"4. Calls in the file: scam {int((c.label == 1).sum())}   normal {int((c.label == 0).sum())}")
print(f"5. Fraud rows that are not real payments (amount 0): {int((f.amount == 0).sum())}")
print(f"6. Fraud rows from a device the account never used before: "
      f"{f.device_id.str.contains('NEW').mean():.0%} (own-device fraud is the harder case)")

try:
    from sklearn.feature_extraction.text import TfidfVectorizer
    from sklearn.linear_model import LogisticRegression
    from sklearn.model_selection import train_test_split
    d = m[(m.variant == "fake_ewallet_reverse") | m.text.str.contains("received|eWallet", regex=True) & (m.label == 0)]
    Xtr, Xte, ytr, yte = train_test_split(d.text, d.label, test_size=0.3, random_state=1, stratify=d.label)
    v = TfidfVectorizer(ngram_range=(1, 2)); clf = LogisticRegression(max_iter=1000)
    clf.fit(v.fit_transform(Xtr), ytr)
    acc = (clf.predict(v.transform(Xte)) == yte).mean()
    print(f"\n7. Text only, fake vs genuine-format eWallet SMS: accuracy {acc:.3f} "
          f"(guessing the majority: {max(yte.mean(), 1 - yte.mean()):.3f})")
    print("   Near the majority figure = the text carries no signal (expected: they look identical).")
except ImportError:
    print("\n7. scikit-learn not installed, text check skipped")
