import unittest
from datetime import datetime, timedelta

from engine.scoring import FraudEngine

T0 = datetime(2026, 10, 10, 14, 0)


def txn(i, acc="A1", rec="R1", amount=100.0, device="D1", minutes=0, hour=None, sim=False):
    ts = T0 + timedelta(minutes=minutes)
    if hour is not None:
        ts = ts.replace(hour=hour)
    return {"txn_id": f"T{i}", "timestamp": ts, "account_id": acc, "receiver_id": rec,
            "amount": amount, "device_id": device, "sim_changed_48h": sim}


def warmed(config=None, acc="A1"):
    """An engine where account A1 already has normal history."""
    e = FraudEngine(config)
    for i in range(6):
        e.score(txn(i, acc=acc, minutes=-10000 + i * 100))
    return e


class EngineTests(unittest.TestCase):
    def test_normal_transaction_not_flagged(self):
        e = warmed()
        r = e.score(txn(99, amount=110))
        self.assertFalse(r["flagged"])
        self.assertEqual(r["reasons"], [])

    def test_velocity_fires_on_third_transaction_in_window(self):
        e = warmed()
        r1 = e.score(txn(90, minutes=0))
        r2 = e.score(txn(91, minutes=2))
        r3 = e.score(txn(92, minutes=4))
        self.assertFalse(r1["flagged"])
        self.assertFalse(r2["flagged"])
        self.assertTrue(r3["flagged"])
        self.assertEqual(r3["reasons"][0]["rule"], "velocity")

    def test_velocity_window_expires(self):
        e = warmed()
        e.score(txn(90, minutes=0))
        e.score(txn(91, minutes=2))
        r = e.score(txn(92, minutes=30))
        self.assertFalse(r["flagged"])

    def test_sim_swap_with_large_amount_is_flagged(self):
        e = warmed()
        r = e.score(txn(90, amount=1000, sim=True))
        rules = {x["rule"] for x in r["reasons"]}
        self.assertIn("sim_swap_large", rules)
        self.assertTrue(r["flagged"])

    def test_sim_swap_with_small_amount_is_not_flagged(self):
        e = warmed()
        r = e.score(txn(90, amount=100, sim=True))
        self.assertFalse(r["flagged"])

    def test_new_device_new_receiver_large(self):
        e = warmed()
        r = e.score(txn(90, rec="NEW", device="NEWDEV", amount=800))
        rules = {x["rule"] for x in r["reasons"]}
        self.assertIn("new_device_new_receiver_large", rules)

    def test_new_device_alone_is_not_flagged(self):
        e = warmed()
        r = e.score(txn(90, device="NEWDEV", amount=100))
        self.assertFalse(r["flagged"])

    def test_night_spike_adds_points(self):
        e = warmed()
        day = e.score(txn(90, amount=800, hour=14))
        e2 = warmed()
        night = e2.score(txn(90, amount=800, hour=3))
        self.assertGreater(night["risk_score"], day["risk_score"])

    def test_no_history_skips_behaviour_rules(self):
        e = FraudEngine()
        r = e.score(txn(1, acc="NEWACC", amount=99999, sim=True))
        self.assertFalse(r["history_available"])
        self.assertFalse(r["flagged"])

    def test_fan_in_flags_receiver_with_many_senders(self):
        e = FraudEngine({"fan_in_threshold": 5})
        last = None
        for i in range(5):
            last = e.score(txn(i, acc=f"S{i}", rec="MULE", minutes=i))
        self.assertIn("receiver_fan_in", {x["rule"] for x in last["reasons"]})
        self.assertTrue(last["flagged"])

    def test_merchant_allowlist_suppresses_fan_in(self):
        e = FraudEngine({"fan_in_threshold": 5, "merchant_allowlist": ["SHOP1"]})
        last = None
        for i in range(8):
            last = e.score(txn(i, acc=f"S{i}", rec="SHOP1", minutes=i))
        self.assertFalse(last["flagged"])

    def test_fan_in_window_expires(self):
        e = FraudEngine({"fan_in_threshold": 3})
        e.score(txn(1, acc="S1", rec="R", minutes=0))
        e.score(txn(2, acc="S2", rec="R", minutes=1))
        r = e.score(txn(3, acc="S3", rec="R", minutes=60 * 24 * 10))
        self.assertFalse(r["flagged"])

    def test_out_of_order_is_rejected(self):
        e = warmed()
        e.score(txn(90, minutes=0))
        with self.assertRaises(ValueError):
            e.score(txn(91, minutes=-5))

    def test_scoring_uses_only_the_past(self):
        # a huge amount must be judged against history that excludes itself,
        # so it still counts as a spike (a spike alone is 2 points, below the flag threshold of 3)
        e = warmed()
        r = e.score(txn(90, amount=100000))
        self.assertIn("amount_spike", {x["rule"] for x in r["reasons"]})
        self.assertEqual(r["risk_score"], 2)
        self.assertFalse(r["flagged"])

    def test_string_timestamp_and_yes_flag_accepted(self):
        e = warmed()
        t = txn(90, amount=1000)
        t["timestamp"] = t["timestamp"].isoformat()
        t["sim_changed_48h"] = "yes"
        r = e.score(t)
        self.assertIn("sim_swap_large", {x["rule"] for x in r["reasons"]})

    def test_account_flag_count_accumulates(self):
        e = warmed()
        e.score(txn(90, amount=1000, sim=True, minutes=0))
        r = e.score(txn(91, amount=1000, sim=True, minutes=60))
        self.assertEqual(r["account_flagged_count"], 2)


def population_engine(config=None):
    """An engine that has seen plenty of normal traffic from other accounts."""
    cfg = {"cold_start_mode": "population", "population_min": 200}
    if config:
        cfg.update(config)
    e = FraudEngine(cfg)
    for i in range(250):
        e.score(txn(i, acc=f"OTHER{i % 50}", rec=f"R{i % 7}", amount=100.0,
                    device=f"DEV{i % 50}", minutes=-20000 + i * 50))
    return e


class ColdStartTests(unittest.TestCase):
    def fraud_on_new_account(self, engine):
        return engine.score(txn(9000, acc="BRAND_NEW", rec="MULE", device="X",
                                amount=900, sim=True, minutes=0))

    def test_default_mode_skips_new_accounts(self):
        e = FraudEngine()
        for i in range(250):
            e.score(txn(i, acc=f"OTHER{i % 50}", amount=100.0, device=f"DEV{i % 50}",
                        minutes=-20000 + i * 50))
        r = self.fraud_on_new_account(e)
        self.assertFalse(r["flagged"])
        self.assertIsNone(r["baseline"])

    def test_population_mode_flags_large_fraud_on_new_account(self):
        r = self.fraud_on_new_account(population_engine())
        self.assertTrue(r["flagged"])
        self.assertEqual(r["baseline"], "population")
        self.assertFalse(r["history_available"])

    def test_population_mode_does_not_flag_normal_new_account(self):
        e = population_engine()
        r = e.score(txn(9001, acc="BRAND_NEW", rec="R1", device="X", amount=105, minutes=0))
        self.assertFalse(r["flagged"])

    def test_population_not_used_until_enough_traffic(self):
        e = FraudEngine({"cold_start_mode": "population", "population_min": 200})
        for i in range(20):
            e.score(txn(i, acc=f"OTHER{i}", amount=100.0, device=f"D{i}", minutes=-5000 + i))
        r = self.fraud_on_new_account(e)
        self.assertIsNone(r["baseline"])
        self.assertFalse(r["flagged"])

    def test_account_baseline_takes_over_once_history_exists(self):
        e = population_engine()
        for i in range(6):
            e.score(txn(500 + i, acc="GROWING", amount=100.0, minutes=-3000 + i * 100))
        r = e.score(txn(600, acc="GROWING", amount=110, minutes=0))
        self.assertEqual(r["baseline"], "account")


class NewReceiverLargeTests(unittest.TestCase):
    def test_disabled_by_default(self):
        e = warmed()
        r = e.score(txn(90, rec="NEWPAYEE", amount=1000))
        self.assertNotIn("new_receiver_large", {x["rule"] for x in r["reasons"]})
        self.assertFalse(r["flagged"])

    def test_enabled_flags_large_first_payment_from_own_device(self):
        e = warmed({"points": {"new_receiver_large": 3}})
        r = e.score(txn(90, rec="NEWPAYEE", amount=1000))      # own device, no SIM change
        self.assertIn("new_receiver_large", {x["rule"] for x in r["reasons"]})
        self.assertTrue(r["flagged"])

    def test_enabled_ignores_large_payment_to_known_receiver(self):
        e = warmed({"points": {"new_receiver_large": 3}})
        r = e.score(txn(90, rec="R1", amount=1000))             # R1 is already known
        self.assertNotIn("new_receiver_large", {x["rule"] for x in r["reasons"]})

    def test_enabled_ignores_small_payment_to_new_receiver(self):
        e = warmed({"points": {"new_receiver_large": 3}})
        r = e.score(txn(90, rec="NEWPAYEE", amount=100))
        self.assertFalse(r["flagged"])


if __name__ == "__main__":
    unittest.main()
