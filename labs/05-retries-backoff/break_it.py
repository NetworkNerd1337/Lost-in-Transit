#!/usr/bin/env python3
"""Break the pipeline the way Lab 05 describes: a failed
message is sent straight back to the work exchange instead of
to the retry exchange, so it is retried immediately, with no
delay and no backoff — a retry storm.

Run from the repo root:

    python labs/05-retries-backoff/break_it.py

Put it back with fix_it.py in the same folder.
"""

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from _common import apply_replacements, repo_root

REPLACEMENTS = [
    (
        "retry-import",
        "swiftparcel/retry.py",
        "from .topology import RETRY_EXCHANGE, RETRY_TTL_MS",
        "from .topology import ORDERS_EXCHANGE, RETRY_EXCHANGE, RETRY_TTL_MS",
    ),
    (
        "retry-straight-back",
        "swiftparcel/retry.py",
        """    channel.basic_publish(
        exchange=RETRY_EXCHANGE,
        routing_key=routing_key,
        body=body,
        properties=properties,
    )""",
        """    channel.basic_publish(
        exchange=ORDERS_EXCHANGE,
        routing_key=routing_key,
        body=body,
        properties=properties,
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
