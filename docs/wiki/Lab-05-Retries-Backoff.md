# Lab 05 — Retries and backoff

Some failures are worth retrying. The trick is retrying
later, not now — and stopping after a sane number of tries.

## The concept

The retry path lives in `swiftparcel/retry.py`:

1. A stage raises `TransientError` — the card processor
   timed out. The failure is about the moment, not the
   message.
2. The handler sends the message to the **retry exchange**
   (`orders.retry`) with the attempt counter in its headers,
   then acks the original. The message is parked, not lost.
3. The retry queue holds the message for 5 seconds
   (`x-message-ttl: 5000`), then dead-letters it back to the
   `orders` exchange with its original routing key, so it
   rejoins the pipeline at the stage it came from.
4. Each attempt raises the counter. Past `MAX_ATTEMPTS` (3),
   the handler dead-letters the message instead.

The delay matters more than the count. If a failing message
goes straight back to the work queue, it is redelivered
immediately — and if the failure is a struggling downstream
service, every consumer retries at once, the service gets
hammered harder, more calls fail, and more retries pile on.
That is a **retry storm**. The delay breaks the loop, and
the backoff in `retry_delay_ms` (5s, 10s, 20s, with random
jitter) keeps a fleet of workers that all failed together
from all retrying together.

The flaky card: an order with total exactly `13.37` always
fails the charge with a transient error, on purpose. Post an
order for 13.37 and the payment stage will fail it, every
time.

## Break it

```bash
python labs/05-retries-backoff/break_it.py
```

The script changes one thing in `swiftparcel/retry.py`: a
failed message is published straight back to the `orders`
exchange instead of the retry exchange. No delay, no parking,
no backoff. Restart the stack and post the flaky order:

```bash
curl -X POST http://127.0.0.1:8000/orders \
  -H 'Content-Type: application/json' \
  -d '{"customer": "Flaky Card", "items": ["Widget"], "total": 13.37}'
```

Watch the payment worker's logs: the same order is charged,
fails, charged, fails — four deliveries in a fraction of a
second, then it is dead-lettered. The retry queue stays empty
the whole time.

## Fix it

Open `swiftparcel/retry.py` and find `send_to_retry`. Put the
message back on the retry exchange. Restart the stack and post
the flaky order again: the management UI shows it sitting in
`orders.retry`, waiting out its 5 seconds, then rejoining the
payment queue, failing again, and waiting again. After the
third attempt it lands in `orders.dead`.

## Check your work

```bash
python labs/05-retries-backoff/verify.py
```

The checks: the failing message is delivered once and then
parked in the retry queue; the retry carries attempt 1 in its
headers; after the delay it is back in the payment queue; and
after the maximum attempts it is dead-lettered.

Next: [Lab 06 — Durability and scale](Lab-06-Durability-Scale)
