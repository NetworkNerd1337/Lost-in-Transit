# Lab 04 — Dead-letter queues

Every queue in this series dead-letters to the same place:
`orders.dead`. This lab is about what that queue is for, and
what happens when a queue forgets to declare it.

## The concept

A dead-letter queue is a holding pen with a workflow:
messages arrive because something decided they could not be
handled, and a human decides what happens next — fix the
message and replay it, fix the code and replay it, or throw
it away knowingly.

A queue dead-letters when it is declared with the argument
`x-dead-letter-exchange`. Every work queue in
`swiftparcel/topology.py` declares `orders.dlx`, a fanout
exchange bound to `orders.dead`. Three things send a message
there: it is nacked or rejected with `requeue=False`; it
expires in a queue with a TTL; or it exceeds its queue's
length limit.

Two things people get wrong:

- **Dead-letter queues only exist if the queue declares
  them.** A queue without `x-dead-letter-exchange` drops
  rejected messages silently. The rejection succeeds; the
  message is just gone.
- **Dead-lettering preserves the message.** The body and
  headers arrive intact, so the dead-letter queue is also the
  evidence.

## Break it

```bash
python labs/04-dead-letter-queues/break_it.py
```

The script changes one thing in `swiftparcel/topology.py`:
the payment queue's arguments lose the dead-letter exchange.
Restart the stack and publish a poison message (the same
one-liner as Lab 03). The worker rejects it — the logs say
so — and then nothing. `orders.dead` stays empty. The
message is gone, and with it the evidence.

## Fix it

Open `swiftparcel/topology.py` and find `PAYMENT_QUEUE_ARGS`.
Put the exchange back. Restart the stack and publish the
poison message again: it appears in `orders.dead`, readable
in full in the management UI.

## Replay it

Get the message from `orders.dead` in the management UI, fix
the JSON (add the missing `order_id`), and publish it to the
`orders` exchange with routing key `order.new`. It flows
through the pipeline like any other order. That is the
workflow: dead-letter, inspect, fix, replay.

## Check your work

```bash
python labs/04-dead-letter-queues/verify.py
```

The checks: the payment queue declares its dead-letter
exchange; a rejected message lands in `orders.dead`; the
message can be read back intact; and a fixed message
replayed into the pipeline is handled normally.

Next: [Lab 05 — Retries and backoff](Lab-05-Retries-Backoff)
