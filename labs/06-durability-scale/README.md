# Lab 06 — Durability and scale

Everything so far assumed the broker stays up. It will not.
This lab is about what survives a restart — and what a
second consumer does to your ordering.

## Goal

Restart the broker and prove the orders survive: durable
queues, persistent messages, publisher confirms — and a
quorum queue for the one stage where losing a message means
losing money.

## The concept, in plain language

Durability is three promises, and all three must hold:

1. **The queue is durable.** Declared with `durable=True`.
   A non-durable queue is gone when the broker restarts, and
   its messages go with it.
2. **The message is persistent.** Published with
   `delivery_mode=2`. A transient message (`delivery_mode=1`)
   in a durable queue is still dropped on restart — the
   queue survives, the message does not.
3. **The publisher waits for confirmation.** The channel is
   opened with `confirm_delivery()` (in
   `swiftparcel/broker.py`, `channel_for`), so a publish that
   returns True was accepted by the broker. Without confirms,
   a publish that vanishes — the broker was mid-restart, the
   connection dropped — is never noticed.

Break any one and a restart eats the order. That is why the
lab breaks all three at once.

The payment queue gets one promise more: it is a **quorum
queue** (`x-queue-type: quorum`). Quorum queues replicate
their contents across the broker's nodes, so a single node's
failure does not lose the queue. Payment is the one stage
where a lost message is lost money, so it gets the strongest
guarantee the broker offers. The other queues are classic
durable queues, which is enough for them.

Scale, briefly: a second payment worker is a **competing
consumer** — two workers on the same queue, each taking
messages as they are ready. Throughput doubles, and ordering
breaks: with two consumers, nothing promises that order 1002
is charged before order 1003. That is the trade, and it is
why prefetch matters — with prefetch 1, a slow worker cannot
hoard messages the fast one could be handling. Try it: scale
payment to two replicas and post ten orders, then watch the
management UI show both workers sharing the queue.

```bash
docker compose up -d --scale payment=2
```

## Break it

```bash
python labs/06-durability-scale/break_it.py
```

The script changes four things: the payment queue is no
longer durable and no longer a quorum queue, the API
publishes transient messages, and publisher confirms are off.

Restart the stack, post an order, and restart the broker:

```bash
docker compose up -d
curl -X POST http://127.0.0.1:8000/orders \
  -H 'Content-Type: application/json' \
  -d '{"customer": "Gone Order", "items": ["Widget"], "total": 12.5}'
docker compose restart rabbitmq
```

Wait for the broker to come back up (poll the management
API, as in Lab 00), then look at the queues: `payment` is
gone entirely, and the order with it. The API answered 201 —
it believed the order was accepted — and the broker has no
record of it. That is the failure: the API's promise and the
broker's reality disagreed, and nobody noticed, because
confirms were off.

## Fix it

Three files, four lines:

- `swiftparcel/topology.py`: the payment queue is declared
  `durable=True` again, and `PAYMENT_QUEUE_ARGS` gets
  `"x-queue-type": "quorum"` back.
- `swiftparcel/api.py`: the publish uses `delivery_mode=2`
  again.
- `swiftparcel/broker.py`: `channel_for` calls
  `channel.confirm_delivery()` again.

Restart the stack, post an order, restart the broker: the
queue is still there, the message is still in it, and the
worker picks it up when the broker returns.

## Check your work

```bash
python labs/06-durability-scale/verify.py
```

The checks: the payment queue is durable and a quorum queue;
every work queue is durable; publisher confirms are on; an
order published through the API is persistent; and both the
queue and the message survive a broker restart. If you get
stuck, `python labs/06-durability-scale/fix_it.py` applies
the fix for you.

## What you learned

- Durability is three promises: durable queue, persistent
  message, publisher confirms. All three, or the order is
  not safe.
- A quorum queue replicates; a classic durable queue does not.
  Use the strong guarantee where losing a message costs
  money.
- Competing consumers double throughput and break ordering.
- Prefetch 1 is what keeps a slow worker from hoarding.
