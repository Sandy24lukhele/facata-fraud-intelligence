"""Real-time fraud scoring engine (prototype).

Pure Python, no third-party libraries, so it is easy to read, test and embed.
It scores ONE transaction at a time using only what it has seen BEFORE that
transaction, then updates its memory. Transactions must arrive in time order.

Evaluated only on synthetic and public synthetic data. Thresholds are
starting points and MUST be recalibrated on a provider's own history.
"""
from collections import defaultdict, deque
from datetime import datetime, timedelta

DEFAULT_CONFIG = {
    "min_history": 5,              # past txns an account needs before behaviour rules apply
    "cold_start_mode": "skip",     # "skip": no behaviour rules for new accounts (original)
                                   # "population": judge them against the average of all accounts
    "population_min": 200,         # txns seen overall before the population average is trusted
    "velocity_window_min": 10,
    "velocity_max": 2,             # more than this many txns in the window triggers
    "spike_multiple": 3.0,         # amount above this multiple of the account's average
    "night_hours": [0, 1, 2, 3, 4, 5],
    "fan_in_window_days": 7,
    "fan_in_threshold": 12,        # distinct senders into one receiver in the window
    "alert_threshold": 3,          # total points needed to flag
    "points": {
        "velocity": 3,
        "sim_swap_large": 4,
        "new_device_new_receiver_large": 3,
        "amount_spike": 2,
        "night_spike": 2,
        "receiver_fan_in": 3,
        "new_receiver_large": 0,   # 0 = disabled. First payment to a receiver this account never paid,
                                   # far above its normal amount (e.g. paying a scammer yourself)
    },
    "merchant_allowlist": [],      # registered merchants, exempt from the fan-in rule
}


def _to_dt(value):
    if isinstance(value, datetime):
        return value
    return datetime.fromisoformat(str(value).replace("Z", "+00:00"))


def _to_bool(value):
    if isinstance(value, str):
        return value.strip().lower() in ("yes", "true", "1", "y")
    return bool(value)


class FraudEngine:
    def __init__(self, config=None):
        cfg = dict(DEFAULT_CONFIG)
        if config:
            cfg.update(config)
            if "points" in config:
                cfg["points"] = {**DEFAULT_CONFIG["points"], **config["points"]}
        self.cfg = cfg
        self.allow = set(cfg["merchant_allowlist"])
        self.recent = defaultdict(deque)                       # account -> recent timestamps
        self.count = defaultdict(int)                          # account -> number of txns seen
        self.total = defaultdict(float)                        # account -> sum of amounts
        self.devices = defaultdict(set)
        self.receivers = defaultdict(set)
        self.last_ts = {}
        self.fan_window = defaultdict(deque)                   # receiver -> (ts, sender)
        self.fan_counts = defaultdict(lambda: defaultdict(int))
        self.flag_count = defaultdict(int)                     # account -> flagged txns
        self.g_count = 0                                       # all txns seen, any account
        self.g_total = 0.0

    def set_profile(self, account_id, avg_amount, devices=(), receivers=(), history=None):
        """Optionally seed an account from the provider's own records."""
        self.count[account_id] = history if history is not None else self.cfg["min_history"]
        self.total[account_id] = avg_amount * self.count[account_id]
        self.devices[account_id].update(devices)
        self.receivers[account_id].update(receivers)

    def score(self, txn):
        cfg, pts = self.cfg, self.cfg["points"]
        acc, rec = txn["account_id"], txn["receiver_id"]
        ts = _to_dt(txn["timestamp"])
        amount = float(txn["amount"])
        device = txn.get("device_id")
        sim = _to_bool(txn.get("sim_changed_48h", False))

        if acc in self.last_ts and ts < self.last_ts[acc]:
            raise ValueError(f"out-of-order transaction for {acc}: "
                             f"{ts.isoformat()} is before {self.last_ts[acc].isoformat()}")

        reasons = []

        def hit(rule, detail):
            reasons.append({"rule": rule, "points": pts[rule], "detail": detail})

        # --- velocity: this txn plus recent ones in the window ---
        window = timedelta(minutes=cfg["velocity_window_min"])
        q = self.recent[acc]
        while q and q[0] < ts - window:
            q.popleft()
        in_window = len(q) + 1
        if in_window > cfg["velocity_max"]:
            hit("velocity", f"{in_window} transactions in {cfg['velocity_window_min']} minutes")

        # --- behaviour rules need some history ---
        enough = self.count[acc] >= cfg["min_history"]
        baseline = None
        avg = None
        if enough:
            avg = self.total[acc] / self.count[acc]
            baseline = "account"
        elif (cfg["cold_start_mode"] == "population"
              and self.g_count >= cfg["population_min"]):
            avg = self.g_total / self.g_count
            baseline = "population"
        if avg is not None:
            large = avg > 0 and amount > cfg["spike_multiple"] * avg
            new_device = device is not None and device not in self.devices[acc]
            new_receiver = rec not in self.receivers[acc]
            what = "the account average" if baseline == "account" else "the average of all accounts"
            ratio = f"{amount / avg:.1f}x {what}" if avg > 0 else ""
            if sim and large:
                hit("sim_swap_large", f"SIM changed in last 48h and amount is {ratio}")
            if new_device and new_receiver and large:
                hit("new_device_new_receiver_large",
                    f"new device, new receiver, amount is {ratio}")
            if new_receiver and large and pts["new_receiver_large"] > 0:
                hit("new_receiver_large", f"first payment to this receiver, {ratio}")
            if large:
                hit("amount_spike", f"amount is {ratio}")
                if ts.hour in cfg["night_hours"]:
                    hit("night_spike", f"large amount at {ts.hour:02d}:00")

        # --- receiver fan-in (structural), exempting registered merchants ---
        fw, fc = self.fan_window[rec], self.fan_counts[rec]
        cutoff = ts - timedelta(days=cfg["fan_in_window_days"])
        while fw and fw[0][0] < cutoff:
            _, old_sender = fw.popleft()
            fc[old_sender] -= 1
            if fc[old_sender] == 0:
                del fc[old_sender]
        distinct = len(fc) + (0 if acc in fc else 1)
        if rec not in self.allow and distinct >= cfg["fan_in_threshold"]:
            hit("receiver_fan_in",
                f"{distinct} different senders paid this receiver in "
                f"{cfg['fan_in_window_days']} days")

        score = sum(r["points"] for r in reasons)
        flagged = score >= cfg["alert_threshold"]

        # --- update memory AFTER scoring ---
        q.append(ts)
        self.g_count += 1
        self.g_total += amount
        self.count[acc] += 1
        self.total[acc] += amount
        if device is not None:
            self.devices[acc].add(device)
        self.receivers[acc].add(rec)
        self.last_ts[acc] = ts
        fw.append((ts, acc))
        fc[acc] += 1
        if flagged:
            self.flag_count[acc] += 1

        return {
            "txn_id": txn.get("txn_id"),
            "risk_score": score,
            "flagged": flagged,
            "reasons": reasons,
            "account_flagged_count": self.flag_count[acc],
            "history_available": enough,
            "baseline": baseline,          # "account", "population" or None
        }
