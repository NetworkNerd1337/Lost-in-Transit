# Lost in Transit

![Python](https://img.shields.io/badge/Python-3.12%2B-blue)
![RabbitMQ](https://img.shields.io/badge/RabbitMQ-4.4-FF6600)
![License](https://img.shields.io/badge/License-Apache--2.0-blue)

Message queues and event-driven systems, learned by breaking
them. One small pipeline, eight labs, one real thing broken
and fixed in each.

The reference app is **SwiftParcel**: a parcel-delivery
pipeline. Orders come in through a small API and flow through
RabbitMQ to four workers: payment, packing, dispatch,
notify. Docker Compose, pure Python, runs on any laptop. Each
lab breaks one thing about how message queues work (the ack,
the routing key, the dead letter, the retry, the durability)
and you fix it, then prove it with a script.

## Quick start

```bash
git clone https://github.com/NetworkNerd1337/Lost-in-Transit.git
cd Lost-in-Transit
docker compose up -d
```

Wait for the broker (poll, do not guess):

```bash
for _ in $(seq 1 30); do
  if curl -fsS -u swiftparcel:swiftparcel \
      http://127.0.0.1:15672/api/overview >/dev/null 2>&1; then
    echo "broker is up"
    break
  fi
  sleep 2
done
```

Then post an order and watch it flow:

```bash
curl -X POST http://127.0.0.1:8000/orders \
  -H 'Content-Type: application/json' \
  -d '{"customer": "Ada Lovelace", "items": ["Mechanical keyboard"], "total": 89.99}'
docker compose logs -f payment packing dispatch notify
```

Open the management UI at <http://127.0.0.1:15672> (login
`swiftparcel` / `swiftparcel`). Lab 00 walks through all of
this in detail.

For the verify scripts and the tests:

```bash
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
```

## The labs

| Lab | Title | What breaks |
| --- | --- | --- |
| 00-setup | Setup | Nothing (get the stack running) |
| 01-first-queue | First queue | A worker acks on delivery, so a crash loses the order |
| 02-exchanges-routing | Exchanges and routing | The payment queue binds the wrong key, so orders vanish |
| 03-acknowledgements | Acknowledgements | A poison message is requeued forever instead of dead-lettered |
| 04-dead-letter-queues | Dead-letter queues | The payment queue declares no dead-letter exchange, so rejected messages vanish |
| 05-retries-backoff | Retries and backoff | A failed message retries immediately, with no delay: a retry storm |
| 06-durability-scale | Durability and scale | Nothing is durable, so a broker restart eats the orders |
| capstone | Black Friday | All five bugs at once, on the biggest sale day |

## How a lab works

```mermaid
flowchart LR
    classDef charcoal fill:#1A1A1A,stroke:#C9A86A,color:#F5F1E8
    classDef green fill:#1A1A1A,stroke:#4ADE80,color:#4ADE80
    classDef bronze fill:#1A1A1A,stroke:#C9A86A,color:#C9A86A
    classDef blue fill:#1A1A1A,stroke:#38BDF8,color:#38BDF8
    A[Break it]:::green --> B[See it fail]:::blue
    B --> C[Fix it]:::bronze
    C --> D[Prove it]:::green
    D -->|verify.py green| A
    class A,B,C,D charcoal
```

1. **Break it**: run the lab's `break_it.py`. It changes one
   small piece of the pipeline, the way a real mistake would.
2. **See it fail**: post an order, watch the management UI
   and the worker logs, and see the wrong behaviour with your
   own eyes. Every lab README shows the exact commands.
3. **Fix it**: edit the code, following the fix-it steps.
4. **Prove it**: run the lab's `verify.py`. All checks green
   means the lab is done. The verify scripts run against a
   small in-memory stand-in for the broker
   (`swiftparcel/broker.py`), so they work without Docker.

Stuck? A lab's `fix_it.py` applies the fix for you, try it by
hand first. To undo every lab's break at once:
`python labs/reset-all.py`.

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

## The pipeline at a glance

| Stage | Queue | Routing key | Does |
| --- | --- | --- | --- |
| API | none | `order.new` | Takes the order, publishes it |
| Payment | `payment` | `order.new` | Charges, publishes `order.paid` |
| Packing | `packing` | `order.paid` | Packs, publishes `order.packed` |
| Dispatch | `dispatch` | `order.packed` | Books the courier, publishes `order.dispatched` |
| Notify | `notify` | `order.dispatched` | Tells the customer |

Dead letters go to `orders.dead` through the `orders.dlx`
fanout exchange. Retries wait in `orders.retry` (5 second
TTL) and rejoin the pipeline at the stage they came from.

## FAQ

**Do I need Docker?**
Yes, for the live stack: RabbitMQ runs in a container. The
verify scripts and the tests do not need it. They run
against the in-memory broker stand-in.

**Do I need to know RabbitMQ already?**
No. Lab 00 assumes nothing, and each lab explains the concept
in plain language before it breaks anything. Some Python helps.

**How long does a lab take?**
About 30 to 45 minutes each. The capstone takes a bit longer; it
is five bugs at once.

**What if I break something I cannot fix?**
Run the lab's `fix_it.py`, or `python labs/reset-all.py` to
restore the whole pipeline. `docker compose down -v` wipes
the broker data and starts fresh.

**Where do I start?**
Lab 00, then the labs. The capstone pulls the other labs
together.

## License

Apache-2.0. See [LICENSE](LICENSE).
