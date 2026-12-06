# FAQ

## Do I need Docker?

Yes, for the live stack: RabbitMQ runs in a container. The
verify scripts and the tests do not need it — they run
against a small in-memory stand-in for the broker
(`swiftparcel/broker.py`).

## Do I need to know RabbitMQ already?

No. Lab 00 assumes nothing, and each lab explains the concept
in plain language before it breaks anything. Some Python
helps.

## How long does a lab take?

About 30–45 minutes each. The capstone takes a bit longer —
it is five bugs at once.

## What if I break something I cannot fix?

Run the lab's `fix_it.py`, or `python labs/reset-all.py` to
restore the whole pipeline. `docker compose down -v` wipes
the broker data and starts fresh.

## Where do I start?

Lab 00, then the labs. The capstone pulls the other labs
together.

## Why does the verify script not need Docker?

The verify scripts run against `FakeBroker`, an in-memory
model of the broker that speaks the same small slice of the
pika API the workers use. It models routing, dead letters,
TTL, acks, and restarts — the behaviours the labs teach.
The live-stack steps in each lab README are for watching the
real broker do the same things.

## Is the flaky card real?

No. An order totalling exactly 13.37 always fails the charge
with a transient error, on purpose, so Lab 05 can watch a
retry happen on demand. Real processors fail the same way,
just less predictably.

## Are the broker credentials real?

`swiftparcel` / `swiftparcel` is a lab credential, not a
secret. Everything publishes on `127.0.0.1` only. Change the
credentials if you expose the stack beyond your laptop —
which you should not.

Next: [Glossary](Glossary)
