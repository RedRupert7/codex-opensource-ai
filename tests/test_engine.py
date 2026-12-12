import unittest
from datetime import datetime, timedelta
from decimal import Decimal

from txmonitor import Transaction, load_csv, run

START = datetime(2026, 1, 1)


def tx(n, amount, direction="in", hours=0, customer="C1", party="P"):
    return Transaction(f"T{n}", customer, START + timedelta(hours=hours),
                       direction, Decimal(amount), party)


def rules(txs):
    return {a.rule for a in run(txs)}


class EngineTests(unittest.TestCase):
    def test_large_amount_boundary(self):
        self.assertIn("large_amount", rules([tx(1, "10000")]))
        self.assertNotIn("large_amount", rules([tx(1, "9999.99")]))

    def test_structuring(self):
        txs = [tx(i, "9000", hours=i) for i in range(3)]
        self.assertIn("structuring", rules(txs))
        self.assertNotIn("structuring", rules(txs[:2]))

    def test_velocity(self):
        self.assertIn("velocity", rules([tx(i, "10", hours=i) for i in range(10)]))
        self.assertNotIn("velocity", rules([tx(i, "10", hours=i * 24) for i in range(10)]))

    def test_pass_through(self):
        txs = [tx(1, "5000"), tx(2, "4800", "out", hours=2)]
        self.assertIn("pass_through", rules(txs))
        late = [tx(1, "5000"), tx(2, "4800", "out", hours=48)]
        self.assertNotIn("pass_through", rules(late))

    def test_dormant(self):
        self.assertIn("dormant_reactivation",
                      rules([tx(1, "10"), tx(2, "10", hours=24 * 90)]))

    def test_shared_counterparty(self):
        txs = [tx(i, "10", "out", customer=f"C{i}") for i in range(3)]
        self.assertIn("shared_counterparty", rules(txs))
        self.assertNotIn("shared_counterparty", rules(txs[:2]))

    def test_example_file_triggers_every_expected_rule(self):
        found = rules(load_csv("examples/transactions.csv"))
        self.assertEqual(found, {"large_amount", "structuring", "pass_through",
                                 "dormant_reactivation", "shared_counterparty"})


if __name__ == "__main__":
    unittest.main()
