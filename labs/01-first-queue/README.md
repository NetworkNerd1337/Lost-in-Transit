# Lab 01 — First queue

Publish a message, consume it, and learn the one rule the
whole series rests on: a message is not done until it is
acknowledged.

## Goal

Post an order, watch the payment worker take it, and prove
that a worker crashing mid-message does not lose the order.

## The concept, in plain language

A queue is a waiting line with a guarantee attached. The
producer puts a message on the line; the consumer takes it
off. The guarantee is **at-least-once delivery**: the broker
keeps the message until the consumer says "done" — the
acknowledgement, or ack — and if the consumer dies before
acking, the broker hands the message to someone else. The
price of that guarantee is duplicates: a message can be
delivered more than once, so every handler in this series is
written to be safe to run twice.

Two more facts that matter everywhere in this series:

- **Ordering holds within a queue.** Messages leave a queue
  in the order they arrived. It does not hold across queues,
  and it does not hold after a redelivery.
- **Prefetch is 1.** A worker takes one message at a time and
  does not get a second until it acks the first. Without that,
  a slow worker hoards messages other workers could be
  handling. The setting lives in `swiftparcel/worker.py`,
  in `start_consuming`.

The consumer registers with `auto_ack=False`, which means "do
not remove the message on delivery — wait for my ack." The
ack itself is the last line of the shared handler in
`swiftparcel/worker.py`, in `make_on_message`: handle the
message, then `basic_ack`.

## Break it

```bash
python labs/01-first-queue/break_it.py
```

The script changes one thing in `swiftparcel/worker.py`: the
consumer now registers with `auto_ack=True`. The message is
removed from the queue the moment it is delivered — before
the handler runs, before the charge happens.

Prove it on the live stack. Restart the workers so they pick
up the change, then post an order and kill the payment worker
mid-charge:

```bash
docker compose restart payment
curl -X POST http://127.0.0.1:8000/orders \
  -H 'Content-Type: application/json' \
  -d '{"customer": "Crash Test", "items": ["Widget"], "total": 12.5}'
docker compose kill payment
docker compose up -d payment
```

Then look at the payment queue in the management UI: the order
is gone. Nobody charged it, nobody will — the broker removed
it on delivery, and the crash took the only copy with it. That
is what `auto_ack=True` costs: a crash is no longer a
redelivery, it is a loss.

## Fix it

Open `swiftparcel/worker.py` and find `start_consuming`. Put
the acknowledgement back where it belongs:

```python
channel.basic_consume(
    queue=queue,
    on_message_callback=make_on_message(handle),
    auto_ack=False,
)
```

The rule: **ack after handling, never on delivery.** With
`auto_ack=False`, a crash leaves the message unacked, and the
broker requeues it for the next delivery. The order is charged
on the retry — late, but charged.

Restart the workers and post another order: it flows through
to `notify`, and the management UI shows the queue draining
to zero.

## Check your work

```bash
python labs/01-first-queue/verify.py
```

The checks run against the in-memory broker stand-in: a
worker that crashes on its first charge attempt still gets
the order paid on redelivery, the payment queue ends empty,
nothing is dead-lettered, and prefetch is 1. If you get
stuck, `python labs/01-first-queue/fix_it.py` applies the
fix for you.

## What you learned

- A queue guarantees at-least-once delivery, not exactly-once.
- `auto_ack=False` plus an explicit ack is the whole mechanism.
- A crash with `auto_ack=True` loses the message; with
  `auto_ack=False` it costs a redelivery.
- Prefetch 1 keeps a slow worker from hoarding messages.
