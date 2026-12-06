#!/usr/bin/env python3
"""Break the pipeline the way Lab 01 describes: the payment
worker acknowledges messages on delivery instead of after
handling them.

Run from the repo root:

    python labs/01-first-queue/break_it.py

Put it back with fix_it.py in the same folder.
"""

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from _common import apply_replacements, repo_root

REPLACEMENTS = [
    (
        "auto-ack",
        "swiftparcel/worker.py",
        """    channel.basic_consume(
        queue=queue,
        on_message_callback=make_on_message(handle),
        auto_ack=False,
    )""",
        """    channel.basic_consume(
        queue=queue,
        on_message_callback=make_on_message(handle),
        auto_ack=True,
    )""",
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
