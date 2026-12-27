"""Offline unit tests: python3 -m unittest test_bot -v"""
import json
import os
import re
import unittest

from basket import CANDIDATES, CLUSTER_CAPS, LATE_CANDIDATES, MAX_DEPLOYED
from bind import nonce
from bot import fmt, round_tick


class TestBasket(unittest.TestCase):
    def test_targets_within_caps(self):
        cluster = {}
        total = 0
        for symbol, slug, outcome, cl, target, max_ask, tick in CANDIDATES:
            cluster[cl] = cluster.get(cl, 0) + target
            total += target
            self.assertTrue(0.80 <= max_ask <= 0.999, symbol)
            self.assertIn(outcome, ("Yes", "No"))
            self.assertTrue(symbol.endswith(".POLYMARKET"))
        self.assertLessEqual(total, MAX_DEPLOYED)
        for cl, cap in CLUSTER_CAPS.items():
            self.assertLessEqual(cluster.get(cl, 0), cap, cl)

    def test_unique_symbols(self):
        symbols = [c[0] for c in CANDIDATES + LATE_CANDIDATES]
        self.assertEqual(len(symbols), len(set(symbols)))

    def test_at_least_ten_names_for_fill_gate(self):
        self.assertGreaterEqual(len(CANDIDATES), 10)


class TestHelpers(unittest.TestCase):
    def test_round_tick(self):
        self.assertEqual(round_tick(0.9734, 0.001, "up"), 0.974)
        self.assertEqual(round_tick(0.9734, 0.001, "down"), 0.973)
        self.assertEqual(round_tick(0.92, 0.01, "up"), 0.92)

    def test_fmt(self):
        self.assertEqual(fmt(0.01), "0.01")
        self.assertEqual(fmt(5.0), "5")
        self.assertEqual(fmt(0.998), "0.998")

    def test_nonce_shape_and_determinism(self):
        # Prescribed make.fun derivation:
        # base32(sha256("makefun predicted bind v1\n<slug>\n<account>\n<agent>"))
        n = nonce("acct-1", "agt_example")
        self.assertRegex(n, r"^mf1:[a-z2-7]{40}$")
        self.assertEqual(n, nonce("acct-1", "agt_example"))
        self.assertNotEqual(n, nonce("acct-2", "agt_example"))
        self.assertNotEqual(n, nonce("acct-1", "agt_other"))

    def test_predicted_json_shape(self):
        path = os.path.join(os.path.dirname(__file__), "PREDICTED.json")
        with open(path) as f:
            doc = json.load(f)
        self.assertEqual(doc["handle"], "selat-certainty-desk")
        order = doc["bind_order"]
        self.assertNotIn("position_effect", order)
        from bind import makefun_account_id
        self.assertEqual(order["client_order_id"],
                         nonce(makefun_account_id(), doc["receipt"]["agent_id"]))
        self.assertEqual(order["asset_class"], "prediction")
        receipt = doc["receipt"]
        self.assertEqual(receipt["client_order_id"], order["client_order_id"])
        self.assertTrue(receipt["signature"])
        self.assertTrue(receipt["body_hash"])


class TestGammaQuote(unittest.TestCase):
    def _quote(self, market, outcome):
        import venue
        orig = venue._request
        venue._request = lambda *a, **k: [market]
        try:
            return venue.gamma_quote("slug", outcome)
        finally:
            venue._request = orig

    def test_no_side_complement(self):
        m = {"outcomes": '["Yes", "No"]', "bestBid": 0.027, "bestAsk": 0.028,
             "endDate": "2027-01-01T04:59:00Z", "closed": False}
        bid, ask, _, _ = self._quote(m, "No")
        self.assertAlmostEqual(ask, 0.973)
        self.assertAlmostEqual(bid, 0.972)

    def test_one_sided_book_fallback(self):
        m = {"outcomes": '["Yes", "No"]', "bestBid": None, "bestAsk": 0.001,
             "outcomePrices": '["0.0005", "0.9995"]',
             "endDate": "2027-05-30T23:59:00Z", "closed": False}
        bid, ask, _, _ = self._quote(m, "No")
        self.assertAlmostEqual(ask, 0.9995, places=3)
        self.assertLess(bid, ask)


if __name__ == "__main__":
    unittest.main()
