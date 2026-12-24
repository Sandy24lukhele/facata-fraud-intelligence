# End-to-End Story: One Scam, Start to Finish

All names and numbers are invented.

## 1. The lure (Part B catches this)
Thandi receives an SMS: "URGENT: Your mobile money account is
suspended. Send your PIN to 76000000 within 2 hours to unblock."

Our scam analyzer rates it HIGH (PIN/OTP request + urgency +
provider impersonation).
ATT&CK: T1566 Phishing.

## 2. The mistake
Thandi panics and sends her PIN. The attacker now has her credentials.
ATT&CK: T1056 / T1111.

## 3. The takeover
The attacker logs in from a new device (DEV_NEW) and sends a large
amount to a mule account Thandi has never used before.
ATT&CK: T1078 Valid Accounts.

## 4. The detection (Part A catches this)
Our fraud rules fire:
- New device + new receiver + high amount (3 points)
- Amount more than 3x her average (2 points)
Total risk score: 5, so the transaction is flagged.

## 5. The response
The provider holds the transfer and sends Thandi a confirmation SMS.
She replies "NO". The wallet is frozen, the PIN is reset, and the
case goes into the incident log.

## 6. The prevention
The awareness poster says: "Your provider never asks for your PIN."
If Thandi had seen it, step 2 would never have happened.

## Lessons learned
- The cheapest defense is awareness, but detection is the safety net.
- Rules catch known patterns, but new scams need new rules.
- Simulated results on synthetic data are not proof it works in real life.