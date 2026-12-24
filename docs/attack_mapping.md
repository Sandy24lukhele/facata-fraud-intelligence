# ATT&CK Mapping: Fraud Shield Eswatini

| Pattern | ATT&CK ID | Our detection |
|---|---|---|
| Fake "send PIN" SMS | T1566 | Scam analyzer: PIN/OTP, urgency |
| Prize or link scam | T1566.002 | Scam analyzer: link, prize |
| Stolen PIN or OTP used | T1078 | Fraud rule: new device and receiver |
| SIM swap | T1111 | Fraud rule: SIM change and large amount |
| Many small transfers | T1657 | Fraud rule: velocity |
| Large or late-night cash-out | T1657 | Fraud rule: amount spike, night |
| Fake job or loan fee | T1566 | Scam analyzer: upfront fee |