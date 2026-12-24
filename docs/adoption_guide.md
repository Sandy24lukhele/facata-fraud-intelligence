# Evaluation guide for banks and e-wallet providers

**Status: prototype.** The engine and API were tested only with unit tests and on synthetic
or public synthetic data. It has not seen real transactions. Do not use it to block real
transactions. Use it to *evaluate* a rule-based approach on your own history first.

## What is included

| Piece | What it does |
|---|---|
| `engine/scoring.py` | Scores one transaction at a time using only past activity, with explainable reasons |
| `api/app.py` | HTTP wrapper: `POST /score`, `POST /score-message`, `GET /health` |
| `detection/replay_engine.py` | Replays a transaction file in time order and measures alerts and (if labelled) detection |
| `tests/test_engine.py` | 16 unit tests of the rules |
| `engine_config.example.json` | Thresholds and the merchant allowlist, all adjustable |

## How a provider can evaluate it (no live integration)

1. Export an anonymised history (no names or phone numbers) with at least: transaction id,
   timestamp, account id, receiver id, amount. Device id and a SIM-change flag improve it.
2. Run `python detection/replay_engine.py --input history.csv --map amount=amt,account_id=customer`
   (rename your columns with `--map`).
3. Review the alerts with your fraud analysts. If you have confirmed-fraud labels, add a
   label column and read the detection and false-alarm figures.
4. Recalibrate the thresholds in a config file (`--config`) and replay again.
5. Only then consider a shadow-mode pilot (scores logged, no action taken).

## Expect to recalibrate

The thresholds are starting points. The receiver fan-in threshold in particular depends on
your network: on a dense test file it produced many false alarms until the threshold was raised.
Register your merchants in `merchant_allowlist`, or the fan-in rule will flag them.

## Known limits

- Rules and thresholds are unvalidated on real fraud. A good score on synthetic data proves little.
- Memory is in-process: restarting loses it, and it does not scale across servers.
  A real deployment needs a shared store with expiry.
- Transactions must arrive in time order per account (out-of-order is rejected).
- The first few transactions of every account (`min_history`) are not judged on behaviour.
- Throughput and latency have not been measured.
- No encryption, audit log, role-based access or monitoring. The optional API key is minimal.
- No handling of personal data, consent, retention or regulator reporting. These need legal
  and compliance review before any real use.
- English-only message analysis, simple keyword rules, can be fooled by rewording.
- Fraudsters adapt. Rules need regular review.
