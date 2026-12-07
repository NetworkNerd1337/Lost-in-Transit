# Lost in Transit

Message queues and event-driven systems, learned by breaking
them. One small pipeline, eight labs, one real thing broken
and fixed in each.

The reference app is **SwiftParcel**: a parcel-delivery
pipeline. Orders come in through a small API and flow through
RabbitMQ to four workers: payment, packing, dispatch,
notify. Docker Compose, pure Python, runs on any laptop.

## Quick start

```bash
git clone https://github.com/NetworkNerd1337/Lost-in-Transit.git
cd Lost-in-Transit
docker compose up -d
```

Wait for the broker (poll, do not guess), then post an order:

```bash
for _ in $(seq 1 30); do
  if curl -fsS -u swiftparcel:swiftparcel \
      http://127.0.0.1:15672/api/overview >/dev/null 2>&1; then
    echo "broker is up"
    break
  fi
  sleep 2
done
curl -X POST http://127.0.0.1:8000/orders \
  -H 'Content-Type: application/json' \
  -d '{"customer": "Ada Lovelace", "items": ["Mechanical keyboard"], "total": 89.99}'
```

Open the management UI at <http://127.0.0.1:15672> (login
`swiftparcel` / `swiftparcel`). Lab 00 walks through all of
this in detail.

## The labs

| Lab | Title | What breaks |
| --- | --- | --- |
| 00 | [Setup](Lab-00-Setup) | Nothing (get the stack running) |
| 01 | [First queue](Lab-01-First-Queue) | A worker acks on delivery, so a crash loses the order |
| 02 | [Exchanges and routing](Lab-02-Exchanges-Routing) | The payment queue binds the wrong key, so orders vanish |
| 03 | [Acknowledgements](Lab-03-Acknowledgements) | A poison message is requeued forever instead of dead-lettered |
| 04 | [Dead-letter queues](Lab-04-Dead-Letter-Queues) | The payment queue declares no dead-letter exchange, so rejected messages vanish |
| 05 | [Retries and backoff](Lab-05-Retries-Backoff) | A failed message retries immediately, with no delay: a retry storm |
| 06 | [Durability and scale](Lab-06-Durability-Scale) | Nothing is durable, so a broker restart eats the orders |
| Capstone | [Black Friday](Capstone-Black-Friday) | All five bugs at once, on the biggest sale day |

## How a lab works

1. **Break it**: run the lab's `break_it.py`.
2. **See it fail**: post an order, watch the management UI
   and the worker logs.
3. **Fix it**: edit the code, following the fix-it steps.
4. **Prove it**: run the lab's `verify.py`. All checks green
   means the lab is done. The verify scripts run against a
   small in-memory stand-in for the broker, so they work
   without Docker.

Stuck? A lab's `fix_it.py` applies the fix for you. To undo
every lab's break at once: `python labs/reset-all.py`.

## Answers

**Spoiler warning.** Every lab folder has a `fix_it.py` that applies the finished fix for that lab, and `capstone/fix_it.py` fixes every fault in the capstone. They live on the `main` branch, not a separate one, and the repo's CI runs them.

Opening one gives away that lab's answer, and running one skips the exercise. `break_it.py` only sets up the fault, so it is safe to run. Each lab's README walks through its own steps, so reading ahead in a lab can give those away too.

Try each lab on your own first. Using these when you are truly stuck is fine.

## The series

This is one of six labs in the Application Platform Series. Same formula every time: one thing, built up lab by lab, on your laptop, for $0. Pick any of them, start at Lab 00, and go in order inside that repo. You don't need to have done the others first.

- [404 Not Found](https://github.com/NetworkNerd1337/404-Not-Found): APIs and backends with FastAPI (versioning, pagination, rate limits)
- **Lost in Transit** (this repo): message queues with RabbitMQ (dead letters, retries, durability)
- [Cache Money](https://github.com/NetworkNerd1337/Cache-Money): caching with Redis (TTLs, stampedes, stale reads)
- [Trust No One](https://github.com/NetworkNerd1337/Trust-No-One): identity, auth and secrets with Keycloak and Vault
- [Hack Yourself](https://github.com/NetworkNerd1337/Hack-Yourself): web app security, attacking and then patching a vulnerable shop
- [Run It Again](https://github.com/NetworkNerd1337/Run-It-Again): configuration management with Ansible (idempotency, drift, roles)

More series live on the [Learning Labs](https://ryanthomashuff.com/learning-labs/) page.

Next: [Lab 00: Setup](Lab-00-Setup)
