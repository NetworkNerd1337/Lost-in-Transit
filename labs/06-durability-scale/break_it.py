#!/usr/bin/env python3
"""Break the pipeline the way Lab 06 describes: nothing is
durable — the payment queue is not durable and not a quorum
queue, orders are published transient, and publisher confirms
are off.

Run from the repo root:

    python labs/06-durability-scale/break_it.py

Put it back with fix_it.py in the same folder.
"""

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from _common import apply_replacements, repo_root

REPLACEMENTS = [
    (
        "payment-not-durable",
        "swiftparcel/topology.py",
        """    channel.queue_declare(
        queue=PAYMENT_QUEUE,
        durable=True,
        arguments=PAYMENT_QUEUE_ARGS,
    )""",
        """    channel.queue_declare(
        queue=PAYMENT_QUEUE,
        durable=False,
        arguments=PAYMENT_QUEUE_ARGS,
    )""",
    ),
    (
        "payment-not-quorum",
        "swiftparcel/topology.py",
        """PAYMENT_QUEUE_ARGS = {
    "x-dead-letter-exchange": DLX_EXCHANGE,
    "x-queue-type": "quorum",
}""",
        """PAYMENT_QUEUE_ARGS = {
    "x-dead-letter-exchange": DLX_EXCHANGE,
}""",
    ),
    (
        "transient-publish",
        "swiftparcel/api.py",
        """                properties=BasicProperties(
                    delivery_mode=2, content_type="application/json"
                ),""",
        """                properties=BasicProperties(
                    delivery_mode=1, content_type="application/json"
                ),""",
    ),
    (
        "confirms-off",
        "swiftparcel/broker.py",
        """    if isinstance(source, FakeBroker):
        channel = source
    else:
        channel = source.channel()
    channel.confirm_delivery()
    return channel""",
        """    if isinstance(source, FakeBroker):
        channel = source
    else:
        channel = source.channel()
    # Publisher confirms off: a publish that vanishes is never noticed.
    return channel""",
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
