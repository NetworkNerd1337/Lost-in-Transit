#!/usr/bin/env python3
"""Break the pipeline the way Lab 04 describes: the payment
queue is declared without its dead-letter exchange, so a
rejected message is dropped instead of dead-lettered.

Run from the repo root:

    python labs/04-dead-letter-queues/break_it.py

Put it back with fix_it.py in the same folder.
"""

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from _common import apply_replacements, repo_root

REPLACEMENTS = [
    (
        "no-dlx",
        "swiftparcel/topology.py",
        """PAYMENT_QUEUE_ARGS = {
    "x-dead-letter-exchange": DLX_EXCHANGE,
    "x-queue-type": "quorum",
}""",
        """PAYMENT_QUEUE_ARGS = {
    "x-queue-type": "quorum",
}""",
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
