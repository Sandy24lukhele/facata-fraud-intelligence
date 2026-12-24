import re

# ---------- Red flag rules: (name, regex pattern, points, explanation) ----------
RULES = [
    ("Asks for PIN/OTP/password",
     r"\b(pin|otp|password|passcode|verification code)\b", 4,
     "Real providers and banks never ask for your PIN or OTP."),
    ("Urgency or threat",
     r"\b(urgent|immediately|act now|within \d+ ?(hours|minutes)|expires|suspended|blocked|final warning)\b", 2,
     "Scammers rush you so you don't think."),
    ("Free money or prize",
     r"\b(you have won|winner|prize|free money|congratulations|claim your|bonus|giveaway)\b", 3,
     "Unexpected prizes and free money are a classic lure."),
    ("Unexpected money received",
     r"\b(you have received|you received|received e ?\d+|sent you e ?\d+|reverse|wrong number|sent by mistake)\b", 3,
     "Fake 'money received' messages often lead to a request to send it back."),
    ("Suspicious link",
     r"(https?://\S+|www\.\S+|\b\w+\.(xyz|top|click|tk|info|ml)\b|bit\.ly|tinyurl)", 3,
     "Unknown or shortened links can lead to fake login pages."),
    ("Job or loan offer with upfront fee",
     r"\b(registration fee|processing fee|upfront|guaranteed (job|loan)|loan approved|pay a fee)\b", 3,
     "Real employers and lenders don't charge you to receive a job or loan."),
    ("Impersonates a provider or bank",
     r"\b(your account|your wallet|customer care|bank|mobile money|support team|security team)\b", 1,
     "Scammers pretend to be your provider. Call the official number to check."),
    ("Asks to call or message an unknown number",
     r"\b(call|whatsapp|text|sms)\b.{0,30}\+?\d{7,}", 2,
     "Don't contact numbers given in unexpected messages."),
]


def analyze(message):
    text = message.lower()
    score = 0
    reasons = []
    for name, pattern, points, why in RULES:
        if re.search(pattern, text):
            score += points
            reasons.append((name, points, why))

    if score >= 6:
        level = "HIGH"
    elif score >= 3:
        level = "MEDIUM"
    else:
        level = "LOW"
    return score, level, reasons


# ---------- Invented sample messages ----------
SAMPLES = [
    "URGENT: Your mobile money account is suspended. Send your PIN to 76000000 within 2 hours to unblock.",
    "Congratulations! You have won E5000 in the giveaway. Claim your prize at www.win-prize.xyz now.",
    "You have received E500 by mistake. Please reverse it to 79000000 immediately.",
    "Job offer: guaranteed job at a local company. Pay a registration fee of E200 to start.",
    "Hi, are we still meeting at 5pm at the shop?",
    "Your electricity token purchase of E100 was successful. Thank you.",
]

if __name__ == "__main__":
    for msg in SAMPLES:
        score, level, reasons = analyze(msg)
        print("=" * 60)
        print(f"Message: {msg}")
        print(f"Risk: {level} (score {score})")
        for name, points, why in reasons:
            print(f"  +{points} {name}: {why}")