#!/usr/bin/env python3
"""Break the pipeline the way Lab 02 describes: the payment
queue is bound with the wrong routing key, so new orders never
reach it.

Run from the repo root:

    python labs/02-exchanges-routing/break_it.py

Put it back with fix_it.py in the same folder.
"""

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from _common import apply_replacements, repo_root

REPLACEMENTS = [
    (
        "wrong-binding-key",
        "swiftparcel/topology.py",
        '    channel.queue_bind(\n        queue=PAYMENT_QUEUE, exchange=ORDERS_EXCHANGE, routing_key="order.new"\n    )',
        '    channel.queue_bind(\n        queue=PAYMENT_QUEUE, exchange=ORDERS_EXCHANGE, routing_key="order.created"\n    )',
    ),
]


def apply(direction: str, root: Path, names: list[str] | None = None) -> None:
    apply_replacements(root, REPLACEMENTS, direction, names)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=repo_root())
    parser.add_argument("--names", nargs="*", default=None)
    args = parser.parse_args()
    apply("break", args.root, args.names)


if __name__ == "__main__":
    main()
