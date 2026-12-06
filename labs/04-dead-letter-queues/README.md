# Lab 04 — Dead-letter queues

Every queue in this series dead-letters to the same place:
`orders.dead`. This lab is about what that queue is for, and
what happens when a queue forgets to declare it.

## Goal

Reject a message and watch it land in the dead-letter queue,
read it back, fix it, and replay it into the pipeline.

## The concept, in plain language

A dead-letter queue is not an error log. It is a holding pen
with a workflow: messages arrive there because something
decided they could not be handled, and a human (or a tool)
decides what happens next — fix the message and replay it, fix
the code and replay it, or throw it away knowingly.

A queue dead-letters when it is declared with the argument
`x-dead-letter-exchange`. Every work queue in
`swiftparcel/topology.py` declares `orders.dlx`:

```python
WORK_QUEUE_ARGS = {
    "x-dead-letter-exchange": DLX_EXCHANGE,
}
```

`orders.dlx` is a fanout exchange bound to `orders.dead`, so
every dead-lettered message from every queue ends up in the
one place. Three things send a message there:

1. It is nacked or rejected with `requeue=False` (Lab 03).
2. It expires in a queue with a TTL (Lab 05).
3. It exceeds its queue's length limit — not used in this
   series, but the same mechanism.

Two things people get wrong about dead-letter queues:

- **They only exist if the queue declares them.** A queue
  without `x-dead-letter-exchange` drops rejected messages
  silently. The rejection succeeds; the message is just gone.
- **Dead-lettering preserves the message.** The body and
  headers arrive intact, so the dead-letter queue is also the
  evidence: you can read the message back and see exactly
  what failed.

## Break it

```bash
python labs/04-dead-letter-queues/break_it.py
```

The script changes one thing in `swiftparcel/topology.py`:
the payment queue's arguments lose the dead-letter exchange.
Restart the stack and publish a poison message (the same
one-liner as Lab 03):

```bash
docker compose up -d
.venv/bin/python - <<'EOF'
import pika
conn = pika.BlockingConnection(pika.URLParameters(
    "amqp://swiftparcel:swiftparcel@127.0.0.1:5672/"))
ch = conn.channel()
ch.basic_publish(exchange="orders", routing_key="order.new",
                 body=b'{"customer": "Nobody", "items": ["Widget"], "total": 9.99}')
conn.close()
EOF
```

The worker rejects it — the logs say so — and then nothing.
`orders.dead` stays empty. The message is gone, and with it
the evidence of what went wrong. That is the break: the
rejection worked, the dead-lettering did not, because the
queue never declared where dead letters go.

## Fix it

Open `swiftparcel/topology.py` and find `PAYMENT_QUEUE_ARGS`.
Put the exchange back:

```python
PAYMENT_QUEUE_ARGS = {
    "x-dead-letter-exchange": DLX_EXCHANGE,
    "x-queue-type": "quorum",
}
```

Restart the stack and publish the poison message again: it
appears in `orders.dead`. Read it back in the management UI
(Queues → orders.dead → Get messages) and you can see the
whole poison message, exactly as it arrived.

## Replay it

A dead-letter queue earns its keep when a message is fixed
and replayed. In the management UI, get the message from
`orders.dead`, fix the JSON (add the missing `order_id`),
and publish it to the `orders` exchange with routing key
`order.new`. It flows through the pipeline like any other
order. That is the workflow: dead-letter, inspect, fix,
replay.

## Check your work

```bash
python labs/04-dead-letter-queues/verify.py
```

The checks: the payment queue declares its dead-letter
exchange; a rejected message lands in `orders.dead`; the
message can be read back intact; and a fixed message
replayed into the pipeline is handled normally. If you get
stuck, `python labs/04-dead-letter-queues/fix_it.py` applies
the fix for you.

## What you learned

- A dead-letter queue is a holding pen with a workflow, not
  an error log.
- It only exists if the queue declares `x-dead-letter-exchange`.
- Without it, rejected messages vanish — and so does the
  evidence.
- Dead-lettering preserves the message, so it can be fixed
  and replayed.
