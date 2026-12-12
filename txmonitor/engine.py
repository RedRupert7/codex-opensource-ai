"""Rules that flag transactions for human review.

Every alert names its rule, gives a plain reason and lists the
transactions behind it. Thresholds are examples only.
Use one currency per input file.
"""
import csv
from collections import defaultdict
from dataclasses import dataclass
from datetime import datetime, timedelta
from decimal import Decimal


@dataclass(frozen=True)
class Transaction:
    tx_id: str
    customer_id: str
    timestamp: datetime
    direction: str  # "in" or "out"
    amount: Decimal
    counterparty: str


@dataclass(frozen=True)
class Alert:
    rule: str
    customer_id: str
    reason: str
    tx_ids: tuple


DEFAULTS = {
    "large_amount": Decimal("10000"),
    "structuring_floor": Decimal("0.8"),  # share of large_amount
    "structuring_count": 3,
    "structuring_window": timedelta(days=3),
    "velocity_count": 10,
    "velocity_window": timedelta(hours=24),
    "pass_through_share": Decimal("0.9"),
    "pass_through_window": timedelta(hours=24),
    "pass_through_min": Decimal("1000"),
    "dormant_after": timedelta(days=90),
    "shared_counterparty_customers": 3,
}


def load_csv(path):
    with open(path, newline="", encoding="utf-8") as handle:
        rows = []
        for row in csv.DictReader(handle):
            direction = row["direction"].strip().lower()
            if direction not in ("in", "out"):
                raise ValueError(f"{row['tx_id']}: direction must be in or out")
            rows.append(Transaction(
                row["tx_id"], row["customer_id"],
                datetime.fromisoformat(row["timestamp"]), direction,
                Decimal(row["amount"]), row["counterparty"],
            ))
    return rows


def _burst(txs, window, count):
    """Return the first group of $COUNT or more inside the window."""
    start = 0
    for end, tx in enumerate(txs):
        while tx.timestamp - txs[start].timestamp > window:
            start += 1
        if end - start + 1 >= count:
            return txs[start:end + 1]
    return []


def _ids(txs):
    return tuple(t.tx_id for t in txs)


def large_amount(cid, txs, cfg):
    for t in txs:
        if t.amount >= cfg["large_amount"]:
            yield Alert("large_amount", cid,
                        f"Single transaction of {t.amount}", (t.tx_id,))


def structuring(cid, txs, cfg):
    top = cfg["large_amount"]
    floor = top * cfg["structuring_floor"]
    near = [t for t in txs if t.direction == "in" and floor <= t.amount < top]
    hit = _burst(near, cfg["structuring_window"], cfg["structuring_count"])
    if hit:
        yield Alert("structuring", cid,
                    f"{len(hit)} deposits just below {top}", _ids(hit))


def velocity(cid, txs, cfg):
    hit = _burst(txs, cfg["velocity_window"], cfg["velocity_count"])
    if hit:
        yield Alert("velocity", cid,
                    f"{len(hit)} transactions in a short period", _ids(hit))


def pass_through(cid, txs, cfg):
    for i, money_in in enumerate(txs):
        if money_in.direction != "in" or money_in.amount < cfg["pass_through_min"]:
            continue
        outs = [t for t in txs[i + 1:] if t.direction == "out"
                and t.timestamp - money_in.timestamp <= cfg["pass_through_window"]]
        total = sum((t.amount for t in outs), Decimal("0"))
        if total >= money_in.amount * cfg["pass_through_share"]:
            yield Alert("pass_through", cid,
                        f"{total} sent out soon after receiving {money_in.amount}",
                        _ids([money_in] + outs))
            return


def dormant_reactivation(cid, txs, cfg):
    for before, after in zip(txs, txs[1:]):
        gap = after.timestamp - before.timestamp
        if gap >= cfg["dormant_after"]:
            yield Alert("dormant_reactivation", cid,
                        f"Activity after {gap.days} quiet days", (after.tx_id,))


def shared_counterparty(txs, cfg):
    groups = defaultdict(list)
    for t in txs:
        if t.direction == "out":
            groups[t.counterparty].append(t)
    for name, group in groups.items():
        customers = sorted({t.customer_id for t in group})
        if len(customers) >= cfg["shared_counterparty_customers"]:
            for cid in customers:
                yield Alert(
                    "shared_counterparty", cid,
                    f"{len(customers)} customers paid {name}",
                    _ids([t for t in group if t.customer_id == cid]))


CUSTOMER_RULES = (large_amount, structuring, velocity,
                  pass_through, dormant_reactivation)


def run(transactions, config=None):
    cfg = {**DEFAULTS, **(config or {})}
    ordered = sorted(transactions, key=lambda t: (t.timestamp, t.tx_id))
    by_customer = defaultdict(list)
    for t in ordered:
        by_customer[t.customer_id].append(t)
    alerts = []
    for cid, txs in by_customer.items():
        for rule in CUSTOMER_RULES:
            alerts.extend(rule(cid, txs, cfg))
    alerts.extend(shared_counterparty(ordered, cfg))
    return alerts
