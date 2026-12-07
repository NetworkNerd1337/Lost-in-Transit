# Lab 00: Setup

Get the stack running and prove a message flows end to end:
an order posted to the API travels through RabbitMQ to all
four workers.

## Goal

Bring up the Compose stack, post an order, and watch it move
payment → packing → dispatch → notify.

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
login is `swiftparcel` / `swiftparcel`; a lab credential, not
a secret. Change it if you expose the stack beyond your laptop,
which you should not.

You need Docker and Docker Compose, and Python 3.12 or newer
for the verify scripts. The labs themselves run against the
real broker; the verify scripts run against a small in-memory
stand-in for the broker, so they work even without Docker.

## Bring it up

```bash
docker compose up -d
```

Wait for the broker to answer. Poll, do not guess. The
broker takes a few seconds to start:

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

Then check the API:

```bash
curl http://127.0.0.1:8000/health
curl http://127.0.0.1:8000/orders | python3 -m json.tool | head -20
```

The API lists 8 seed orders. Post a new one:

```bash
curl -X POST http://127.0.0.1:8000/orders \
  -H 'Content-Type: application/json' \
  -d '{"customer": "Ada Lovelace", "items": ["Mechanical keyboard"], "total": 89.99}'
```

Watch it flow through the workers:

```bash
docker compose logs -f payment packing dispatch notify
```

Open the management UI at <http://127.0.0.1:15672> (login
`swiftparcel` / `swiftparcel`) and look at the Queues tab:
`payment`, `packing`, `dispatch`, `notify`, `orders.retry`,
and `orders.dead` should all be there, and the message rates
should show the order moving through.

## The Python side

The verify scripts and the tests need the Python packages:

```bash
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
```

You can also run the API outside Docker, for a quick check:

```bash
bash run.sh
```

That starts the API alone on `127.0.0.1:8000`. The full
pipeline, broker plus workers, only runs from Compose.

## Check your work

```bash
python labs/00-setup/verify.py
```

The checks: the Compose file declares the broker and the five
services, the broker image is pinned, the ports are loopback
only, the topology declares (three exchanges, six queues), the
API answers `/health` and lists the 8 seed orders, and a new
order lands in the payment queue.

## What you learned

- The shape of the whole series: one API, one broker, four
  workers, one pipeline.
- The management UI is where you watch queues: depths, rates,
  and dead letters.
- `curl -f` in the poll loop: a 200 proves the broker is up;
  any other answer is not up yet.

## Stopping and starting

```bash
docker compose down        # stop everything, keep the data
docker compose down -v     # stop everything, wipe the broker data
docker compose up -d       # start again
```

The broker's data lives in a named volume, so queues and
messages survive a `down` without `-v`. Lab 06 is about which
of them survive a broker restart, and which do not.
