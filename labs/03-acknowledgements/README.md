# Lab 03 — Acknowledgements

Ack, nack, reject: three verbs that decide whether a message
is done, retried, or dead. This lab is about the one that
gets it wrong most often.

## Goal

Send a poison message through the pipeline and prove it is
dead-lettered after exactly one delivery — not redelivered
forever.

## The concept, in plain language

The shared handler in `swiftparcel/worker.py` — `make_on_message`
— sorts every failure into one of three buckets:

- **Handled cleanly** → `basic_ack`. The message is done.
- **Poison** (the message can never be a valid order: bad
  JSON, missing fields, a negative total) → `basic_nack` with
  `requeue=False`. The message goes to the dead-letter queue.
  Retrying it would fail the same way forever.
- **Transient** (the card processor timed out, the warehouse
  API is briefly down) → send to the retry exchange, then ack
  the original. Lab 05 is about that path.

`basic_nack` and `basic_reject` both settle a message, and
both take a `requeue` flag. With `requeue=True` the message
goes back to the front of the queue and is delivered again —
immediately, to the next available consumer. With
`requeue=False` the message is dead-lettered (if the queue
declares a dead-letter exchange) or dropped. The flag is one
boolean, and getting it backwards is the difference between
a dead letter and an infinite loop.

The poison check itself lives in `swiftparcel/store.py`, in
`parse_order`: the message must be a JSON object with
`order_id`, `customer`, a non-empty `items` list, and a
positive `total`. Anything else raises `PoisonMessage`.

## Break it

```bash
python labs/03-acknowledgements/break_it.py
```

The script changes one thing in `swiftparcel/worker.py`: the
poison handler nacks with `requeue=True`. Restart the stack
and send a poison message — a valid JSON object that is not
an order:

```bash
docker compose up -d
curl -X POST http://127.0.0.1:8000/orders \
  -H 'Content-Type: application/json' \
  -d '{"customer": "Nobody", "items": ["Widget"], "total": 9.99}'
```

Wait — the API validates its input, so that order is refused
with a 422. The poison has to come from somewhere the API
does not guard. Publish it straight to the broker with the
management UI (Queues → payment → Publish message), or with
a one-liner:

```bash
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

Watch the payment worker's logs: the same message is
delivered, rejected, delivered, rejected — the delivery
count climbs and never stops. Every good order behind it
waits, because the poison message is always at the front of
the queue. That is a poison loop, and it is the most common
way a queue goes from "slow" to "wedged" in production.

## Fix it

Open `swiftparcel/worker.py` and find the `PoisonMessage`
handler. Put the flag back:

```python
except PoisonMessage:
    channel.basic_nack(delivery_tag=method.delivery_tag, requeue=False)
    return
```

The rule: **a message that can never succeed is dead-lettered,
not requeued.** Restart the stack and publish the poison
message again: it is delivered once, then appears in
`orders.dead`, and the queue moves on to the good orders.

## Check your work

```bash
python labs/03-acknowledgements/verify.py
```

The checks: the poison message is delivered exactly once,
it lands in the dead-letter queue, the payment queue ends
empty, and a good order behind it still gets paid. If you get
stuck, `python labs/03-acknowledgements/fix_it.py` applies
the fix for you.

## What you learned

- `ack` means done; `nack`/`reject` with `requeue=False`
  means dead-letter it; with `requeue=True` means try again.
- Poison is a property of the message, not the moment: if it
  can never be valid, retrying it is pure waste.
- A poison loop wedges the queue — the bad message stays at
  the front and everything behind it waits.
