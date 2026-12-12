import json
import sys
from dataclasses import asdict

from .engine import load_csv, run


def main():
    if len(sys.argv) != 2:
        sys.exit("usage: python -m txmonitor transactions.csv")
    alerts = run(load_csv(sys.argv[1]))
    print(json.dumps([asdict(a) for a in alerts], indent=2))


main()
