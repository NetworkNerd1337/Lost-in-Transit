#!/usr/bin/env python3
"""Break the pipeline the way Lab 03 describes: a poison
message is nacked with requeue=True, so it is redelivered
forever instead of going to the dead-letter queue.

Run from the repo root:

    python labs/03-acknowledgements/break_it.py

Put it back with fix_it.py in the same folder.
"""

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from _common import apply_replacements, repo_root

REPLACEMENTS = [
    (
        "poison-requeued",
        "swiftparcel/worker.py",
        """        except PoisonMessage:
            channel.basic_nack(delivery_tag=method.delivery_tag, requeue=False)
            return""",
        """        except PoisonMessage:
            channel.basic_nack(delivery_tag=method.delivery_tag, requeue=True)
            return""",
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
