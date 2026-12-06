#!/usr/bin/env python3
"""The shared shape of a SwiftParcel worker.

Every stage is the same loop: declare the topology, take one
message at a time, handle it, and ack it only when it is done.
The differences between stages are the handler and the queue;
everything else lives here so a fix in one place fixes all four.

The acknowledgement rules, in one place:

- handled cleanly -> ack. The message is done.
- poison (can never be valid) -> nack with requeue=False. The
  message goes to the dead-letter queue, where a human can look
  at it. Requeueing it would redeliver it forever.
- transient failure -> send to the retry exchange, then ack the
  original. The message is not lost; it comes back after a
  delay, with its attempt counter one higher. Past
  `MAX_ATTEMPTS`, nack with requeue=False instead: the message
  has had its chances, and the dead-letter queue is where it
  belongs.
- the handler raises anything else -> no ack, no nack. The
  message stays unacked; when the worker's channel closes the
  broker requeues it. That is the crash case Lab 01 teaches:
  with auto_ack off, a crash costs a redelivery, not the order.
"""

import os
import sys

from . import broker, retry, topology
from .store import PoisonMessage, TransientError


def make_on_message(handle):
    """Build a pika consumer callback around a stage handler."""

    def on_message(channel, method, properties, body):
        try:
            handle(body, channel)
        except PoisonMessage:
            channel.basic_nack(delivery_tag=method.delivery_tag, requeue=False)
            return
        except TransientError:
            attempt = retry.attempt_of(properties)
            if attempt >= retry.MAX_ATTEMPTS:
                channel.basic_nack(delivery_tag=method.delivery_tag, requeue=False)
            else:
                retry.send_to_retry(channel, body, method.routing_key, attempt)
                channel.basic_ack(delivery_tag=method.delivery_tag)
            return
        # Handled cleanly: the message is done, so ack it. With
        # auto_ack=False this is the line that removes it from the queue.
        channel.basic_ack(delivery_tag=method.delivery_tag)

    return on_message


def start_consuming(channel, queue, handle):
    """Register a stage's handler on its queue.

    Prefetch is 1: a worker takes one message at a time and does
    not get a second until it acks the first. Without that, a
    slow worker hoards messages other workers could be handling.
    """
    channel.basic_qos(prefetch_count=1)
    channel.basic_consume(
        queue=queue,
        on_message_callback=make_on_message(handle),
        auto_ack=False,
    )


def run(queue, handle):
    """Connect to the broker and consume until stopped."""
    connection = broker.connect()
    channel = broker.channel_for(connection)
    topology.declare_topology(channel)
    start_consuming(channel, queue, handle)
    print(f"listening on queue {queue!r}; Ctrl-C to stop", flush=True)
    try:
        channel.start_consuming()
    except KeyboardInterrupt:
        print("stopping", flush=True)
    finally:
        connection.close()


def main() -> int:
    """Entry point for `python -m swiftparcel.worker <queue>`.

    The stage modules are the real entry points; this one exists
    so a worker can be started by queue name for a quick check.
    """
    if len(sys.argv) != 2:
        print("usage: python -m swiftparcel.worker <queue>", file=sys.stderr)
        return 2
    from . import dispatch, notify, packing, payment

    stages = {
        "payment": payment.handle,
        "packing": packing.handle,
        "dispatch": dispatch.handle,
        "notify": notify.handle,
    }
    handle = stages.get(sys.argv[1])
    if handle is None:
        print(f"unknown queue: {sys.argv[1]}", file=sys.stderr)
        return 2
    run(sys.argv[1], handle)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
