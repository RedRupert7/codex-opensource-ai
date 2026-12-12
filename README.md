# codex-opensource-ai: transaction monitoring rules engine

A small Python tool that flags payment transactions for **human review**.
It is for small fintech teams and students who want monitoring rules they can read, test and explain.

Status: early stage. Not used in production.

## Run it

Needs Python 3.9 or later. No other packages.

```bash
python -m txmonitor examples/transactions.csv
python -m unittest -v
```

## Rules

| Rule | Flags |
| --- | --- |
| large_amount | One transaction of 10,000 or more |
| structuring | 3 or more deposits just below that amount within 3 days |
| velocity | 10 or more transactions within 24 hours |
| pass_through | Most of a deposit sent out within 24 hours |
| dormant_reactivation | Activity after 90 quiet days |
| shared_counterparty | 3 or more customers paying the same party |

Thresholds are examples. Set your own from your risk assessment and local law.
Use one currency per file.

## Input

CSV columns: `tx_id, customer_id, timestamp, direction, amount, counterparty`.

## Limits

An alert is not a finding of wrongdoing. The tool does not block, close or report anything.
All sample data is made up. Never commit real customer data.

## Roadmap

- Rule settings from a config file
- Customer risk levels
- Measuring false positives from review outcomes
- AI-drafted alert summaries for a reviewer to check

## Licence

MIT
