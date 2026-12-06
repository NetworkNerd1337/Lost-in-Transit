#!/usr/bin/env python3
"""Break the pipeline the way the capstone describes: Black
Friday morning, five things wrong at once — one from each of
Labs 02, 03, 04, 05, and 06.

Run from the repo root:

    python capstone/break_it.py

Put it back with fix_it.py in the same folder.
"""

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "labs"))
from _common import apply_replacements, repo_root

REPLACEMENTS = [
    (
        "wrong-binding-key",
        "swiftparcel/topology.py",
        '    channel.queue_bind(\n        queue=PAYMENT_QUEUE, exchange=ORDERS_EXCHANGE, routing_key="order.new"\n    )',
        '    channel.queue_bind(\n        queue=PAYMENT_QUEUE, exchange=ORDERS_EXCHANGE, routing_key="order.created"\n    )',
    ),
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
        "transient-publish",
        "swiftparcel/api.py",
        """                properties=BasicProperties(
                    delivery_mode=2, content_type="application/json"
                ),""",
        """                properties=BasicProperties(
                    delivery_mode=1, content_type="application/json"
                ),""",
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
