# Lab 05 — Retries and backoff

Some failures are worth retrying. The trick is retrying later,
not now — and stopping after a sane number of tries.

## Goal

Fail an order transiently and watch it wait in the retry
queue, come back after a delay, and — after the maximum
attempts — land in the dead-letter queue.

## The concept, in plain language

The retry path lives in `swiftparcel/retry.py`:

1. A stage raises `TransientError` — the card processor
   timed out, the warehouse API is briefly down. The failure
   is about the moment, not the message.
2. The shared handler sends the message to the **retry
   exchange** (`orders.retry`) with the attempt counter in its
   headers, then acks the original. The message is not lost;
   it is parked.
3. The retry queue holds the message for 5 seconds
   (`x-message-ttl: 5000`), then dead-letters it back to the
   `orders` exchange with its original routing key — so it
   rejoins the pipeline at the stage it came from.
4. Each attempt raises the counter. Past `MAX_ATTEMPTS` (3),
   the handler dead-letters the message instead. Three
   chances, then a human looks at it.

The delay matters more than the count. If a failing message
goes straight back to the work queue, it is redelivered
immediately — and if the failure is a struggling downstream
service, every consumer retries at once, the service gets
hammered harder, more calls fail, and more retries pile on.
That is a **retry storm**: the retry traffic becomes the
outage. The delay breaks the loop, and the backoff in
`retry_delay_ms` (5s, 10s, 20s, with random jitter) keeps a
fleet of workers that all failed together from all retrying
together.

The flaky card: an order with total exactly `13.37` always
fails the charge with a transient error, on purpose. It is
the lab's way to watch a retry happen on demand — post an
order for 13.37 and the payment stage will fail it, every
time.

## Break it

```bash
python labs/05-retries-backoff/break_it.py
```

The script changes one thing in `swiftparcel/retry.py`: a
failed message is published straight back to the `orders`
exchange instead of the retry exchange. No delay, no parking,
no backoff.

Restart the stack and post the flaky order:

```bash
docker compose up -d
curl -X POST http://127.0.0.1:8000/orders \
  -H 'Content-Type: application/json' \
  -d '{"customer": "Flaky Card", "items": ["Widget"], "total": 13.37}'
```

Watch the payment worker's logs: the same order is charged,
fails, charged, fails — four deliveries in a fraction of a
second, then it is dead-lettered. Nothing waited. The retry
queue stays empty the whole time. On a quiet laptop that
looks harmless; under load, with a hundred orders failing
against a struggling payment provider, that immediate retry
is what turns a bad minute into an outage.

## Fix it

Open `swiftparcel/retry.py` and find `send_to_retry`. Put
the message back on the retry exchange:

```python
channel.basic_publish(
    exchange=RETRY_EXCHANGE,
    routing_key=routing_key,
    body=body,
    properties=properties,
)
```

Restart the stack and post the flaky order again. This time
the management UI shows it sitting in `orders.retry` — one
message, waiting out its 5 seconds — then rejoining the
payment queue, failing again, and waiting again. After the
third attempt it lands in `orders.dead`.

## Check your work

```bash
python labs/05-retries-backoff/verify.py
```

The checks: the failing message is delivered once and then
parked in the retry queue (not stormed); the retry carries
attempt 1 in its headers; after the delay it is back in the
payment queue; and after the maximum attempts it is
dead-lettered. If you get stuck,
`python labs/05-retries-backoff/fix_it.py` applies the fix
for you.

## What you learned

- Transient failures are retried; poison is not. Telling
  them apart is the handler's job.
- A retry needs a delay, or it is a retry storm.
- The TTL-plus-dead-letter pattern is the delay: park the
  message, let it expire back into the pipeline.
- Backoff and jitter keep a fleet from retrying in lockstep.
- Three attempts, then a human: retries are bounded.
