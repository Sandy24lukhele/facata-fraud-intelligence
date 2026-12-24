## Facata scam simulation (Eswatini)

Facata is a locally reported mobile money scam: fake e-wallet messages followed by a call asking
for money back, fake job offers with an upfront fee, and callers posing as bank, mobile money or
police staff. Real data is scarce, so I built a simulator (`data/facata_simulator_v2_fixed.py`):
4,500 messages (2,000 scam), 8,273 transactions for 300 customers (50 fraud), and 1,522 calls
(19 scam). Message templates were reconstructed from reported scripts, not real victim messages,
and the siSwati text has not been reviewed by a native speaker.

**Checking the simulator before modelling it.** My first version crashed and, once fixed, had
shortcuts: scam receivers all started with "SCAM", fraud amounts were always whole numbers, and
fake and genuine eWallet texts differed in sender names and reference formats. A text classifier
separated them with 87% accuracy for that reason. After correcting this, text alone scores 0.622
against 0.630 for guessing, which is right for messages built to look identical. Round amounts
still separate fraud partly (100% of fraud vs 38% of normal amounts).

**Result.** With a merchant allowlist, a population baseline for new accounts, and an optional
rule that flags a first payment to a new receiver far above the account's normal amount, the
engine caught 42 of 50 fraud rows (84%) with 187 false-positive rows out of 8,223 normal rows.
Only about 18% of alerts were real fraud, and 122 non-fraud accounts received at least one alert.
Without the new rule it caught only the takeover cases (18 of 50), because victims in the other
variants pay from their own phone.

**What this does and doesn't show.** From transactions alone, a large first payment to a new
receiver looks the same whether it is rent or a scam, so the rule trades detection for false
alarms. The false-alarm rate depends on my assumption that 3% of normal payments are large
planned payments. Separating the two would need other signals, such as call records or a
confirmation step, and call records would sit with the mobile network operator, not a bank. The
simulator does not yet model victims being talked into entering codes on their phone, which news
reports describe as a common Facata tactic.