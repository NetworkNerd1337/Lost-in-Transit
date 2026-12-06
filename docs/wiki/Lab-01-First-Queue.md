# Lab 01 — First queue

Publish a message, consume it, and learn the one rule the
whole series rests on: a message is not done until it is
acknowledged.

## The concept

A queue guarantees **at-least-once delivery**: the broker
keeps the message until the consumer acks it, and if the
consumer dies before acking, the broker hands the message to
someone else. The price is duplicates — a message can be
delivered more than once — so every handler here is written
to be safe to run twice.

Ordering holds within a queue. It does not hold across
queues, and it does not hold after a redelivery.

Prefetch is 1: a worker takes one message at a time and does
not get a second until it acks the first. The setting lives in
`swiftparcel/worker.py`, in `start_consuming`. The consumer
registers with `auto_ack=False` — do not remove the message
on delivery, wait for my ack — and the ack is the last line
of the shared handler, `make_on_message`.

## Break it

```bash
python labs/01-first-queue/break_it.py
```

The script changes one thing in `swiftparcel/worker.py`: the
consumer registers with `auto_ack=True`. The message is
removed from the queue the moment it is delivered — before
the handler runs, before the charge happens. Restart the
workers, post an order, and kill the payment worker
mid-charge: the order is gone. Nobody charged it, nobody
will.

## Fix it

Open `swiftparcel/worker.py` and find `start_consuming`. Put
the acknowledgement back where it belongs: `auto_ack=False`.
The rule: **ack after handling, never on delivery.** With
`auto_ack=False`, a crash leaves the message unacked, and the
broker requeues it. The order is charged on the retry — late,
but charged.

## Check your work

```bash
python labs/01-first-queue/verify.py
```

The checks run against the in-memory broker stand-in: a
worker that crashes on its first charge attempt still gets
the order paid on redelivery, the payment queue ends empty,
nothing is dead-lettered, and prefetch is 1.

Next: [Lab 02 — Exchanges and routing](Lab-02-Exchanges-Routing)
