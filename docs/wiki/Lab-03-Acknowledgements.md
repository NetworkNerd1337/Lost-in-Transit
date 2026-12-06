# Lab 03 — Acknowledgements

Ack, nack, reject: three verbs that decide whether a message
is done, retried, or dead.

## The concept

The shared handler in `swiftparcel/worker.py` sorts every
failure into one of three buckets:

- **Handled cleanly** → `basic_ack`. The message is done.
- **Poison** (the message can never be a valid order) →
  `basic_nack` with `requeue=False`. The message goes to the
  dead-letter queue. Retrying it would fail the same way
  forever.
- **Transient** → send to the retry exchange, then ack the
  original. Lab 05 is about that path.

`basic_nack` and `basic_reject` both take a `requeue` flag.
With `requeue=True` the message goes back to the front of
the queue and is delivered again, immediately. With
`requeue=False` it is dead-lettered (if the queue declares a
dead-letter exchange) or dropped. The flag is one boolean,
and getting it backwards is the difference between a dead
letter and an infinite loop.

The poison check lives in `swiftparcel/store.py`, in
`parse_order`: the message must be a JSON object with
`order_id`, `customer`, a non-empty `items` list, and a
positive `total`.

## Break it

```bash
python labs/03-acknowledgements/break_it.py
```

The script changes one thing in `swiftparcel/worker.py`: the
poison handler nacks with `requeue=True`. Restart the stack
and publish a poison message straight to the broker (the API
validates its input, so the poison has to bypass it):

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
delivered, rejected, delivered, rejected — and every good
order behind it waits, because the poison message is always
at the front of the queue.

## Fix it

Open `swiftparcel/worker.py` and find the `PoisonMessage`
handler. Put the flag back: `requeue=False`. The rule: **a
message that can never succeed is dead-lettered, not
requeued.** Restart the stack and publish the poison message
again: it is delivered once, then appears in `orders.dead`.

## Check your work

```bash
python labs/03-acknowledgements/verify.py
```

The checks: the poison message is delivered exactly once, it
lands in the dead-letter queue, the payment queue ends empty,
and a good order behind it still gets paid.

Next: [Lab 04 — Dead-letter queues](Lab-04-Dead-Letter-Queues)
