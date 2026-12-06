# Troubleshooting

When something goes wrong, start here.

## The broker is not up

`curl: (7) Failed to connect to 127.0.0.1 port 15672`.

The broker takes a few seconds to start. Poll the
management API until it answers (Lab 00 shows the loop), and
check the container is actually running:

```bash
docker compose ps
docker compose logs rabbitmq | tail -20
```

## The API answers 503 on POST /orders

The API cannot reach the broker, or the publish could not be
routed. Check the broker is healthy (`docker compose ps`),
then check the API's logs:

```bash
docker compose logs api | tail -20
```

A 503 with "could not be routed" means the publish was
mandatory and matched no binding — the topology is wrong.
See Lab 02.

## Orders sit in a queue and nobody consumes them

Open the management UI and look at the queue: if it has
consumers, the worker is running but not acking — check its
logs. If it has no consumers, the worker is not running:

```bash
docker compose ps
docker compose logs payment | tail -20
docker compose up -d payment
```

## A worker logs the same message over and over

A poison loop (Lab 03) or a retry storm (Lab 05). Look at
the queue depth in the management UI: if the message count
never falls, the message is being requeued. Check the nack
flag in `swiftparcel/worker.py` and the retry exchange in
`swiftparcel/retry.py`.

## The dead-letter queue is empty but messages are missing

The queue that dropped them never declared a dead-letter
exchange (Lab 04). Check `swiftparcel/topology.py`: every
work queue needs `x-dead-letter-exchange: orders.dlx`.

## Everything is gone after a broker restart

Durability (Lab 06): the queue must be durable, the message
must be persistent, and the publisher must use confirms.
Check all three — one missing is enough to lose the order.

## The verify scripts fail but the live stack works

The verify scripts run against the in-memory broker
stand-in, not the live stack. A failure there is a code
problem, not a Docker problem: read the failing check, then
look at the file it names. Run one verify script on its own
with its full output:

```bash
python labs/03-acknowledgements/verify.py
```

## Starting over

```bash
python labs/reset-all.py   # undo every lab's break
docker compose down -v     # wipe the broker data
docker compose up -d       # start fresh
```

Next: [FAQ](FAQ)
