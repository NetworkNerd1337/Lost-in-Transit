# Lab 00: Setup

Get the stack running and prove a message flows end to end.

## The stack

| Service | What it is | Port |
| --- | --- | --- |
| `rabbitmq` | RabbitMQ 4.4.1 with the management plugin | 5672 (AMQP), 15672 (UI) |
| `api` | The SwiftParcel order API (FastAPI) | 8000 |
| `payment` | Charges the order | none |
| `packing` | Packs the order | none |
| `dispatch` | Books the courier | none |
| `notify` | Tells the customer | none |

Everything publishes on `127.0.0.1` only. The broker's demo
login is `swiftparcel` / `swiftparcel`, a lab credential, not
a secret.

You need Docker and Docker Compose, and Python 3.12 or newer
for the verify scripts.

## Bring it up

```bash
docker compose up -d
```

Wait for the broker to answer. Poll, do not guess:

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

Then check the API and post an order:

```bash
curl http://127.0.0.1:8000/health
curl http://127.0.0.1:8000/orders | python3 -m json.tool | head -20
curl -X POST http://127.0.0.1:8000/orders \
  -H 'Content-Type: application/json' \
  -d '{"customer": "Ada Lovelace", "items": ["Mechanical keyboard"], "total": 89.99}'
docker compose logs -f payment packing dispatch notify
```

Open the management UI at <http://127.0.0.1:15672> and look
at the Queues tab: `payment`, `packing`, `dispatch`,
`notify`, `orders.retry`, and `orders.dead` should all be
there.

## The Python side

```bash
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
```

You can also run the API outside Docker: `bash run.sh`
starts it alone on `127.0.0.1:8000`. The full pipeline only
runs from Compose.

## Check your work

```bash
python labs/00-setup/verify.py
```

The checks: the Compose file declares the broker and the five
services, the broker image is pinned, the ports are loopback
only, the topology declares (three exchanges, six queues),
the API answers `/health` and lists the 8 seed orders, and a
new order lands in the payment queue.

## Stopping and starting

```bash
docker compose down        # stop everything, keep the data
docker compose down -v     # stop everything, wipe the broker data
docker compose up -d       # start again
```

Next: [Lab 01: First queue](Lab-01-First-Queue)
