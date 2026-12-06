# Verification

How this series was verified, what the results were, and what
was not verified live.

## Pinned versions

| Package | Version |
| --- | --- |
| Python | 3.12.3 (local build), 3.13 (CI) |
| RabbitMQ | 4.4.1-management (image `rabbitmq:4.4.1-management`) |
| pika | 1.5.1 |
| fastapi | 0.165.2 |
| uvicorn | 0.55.0 |
| httpx | 0.29.0 |
| pytest | 9.2.0 |
| PyYAML | 6.0.4 |

Every pinned version was checked before it was written in:
the RabbitMQ tag exists on Docker Hub, the Python packages
exist on PyPI at the pinned versions.

## Local verification

A fresh virtualenv was created and `pip install -r requirements.txt`
run. Then:

- **pytest: all tests pass.** Baseline pipeline tests, one
  drill per lab (break makes verify fail, fix makes it pass),
  the capstone drill (broken state fails 9 checks), the
  reset-all drill, and the docs checks (wiki Next chain,
  wiki links, README lab table, no forbidden attribution, no
  series ordinals).
- **Full pipeline on the stand-in:** an order was published
  to the FakeBroker and drained through all four workers —
  payment, packing, dispatch, notify — ending with status
  `notified` and one notification recorded. A poison message
  was dead-lettered after exactly one delivery. A flaky-card
  order (total 13.37) retried three times with the 5-second
  delay and then dead-lettered. An unroutable message landed
  in the dead-letter queue through the alternate exchange. A
  broker restart kept the durable queue and its persistent
  message and dropped the transient one.
- **Live API:** Uvicorn was started on 127.0.0.1:8000 and the
  read endpoints were curled: `/health` (200), `/orders` (8
  seed orders), `/docs` (200). Writes were exercised through
  the TestClient against the FakeBroker (201, order in the
  payment queue, persistent).
- **Break/fix cycle:** every lab's break-it script was run,
  its verify script failed, its fix-it script was run, and
  its verify script passed. The capstone's broken state fails
  exactly nine checks and passes after the fix.
- **YAML:** every `.yml` file parses, including the Compose
  file and both workflows. **JSON:** `data/seed.json` parses
  (8 orders). **Shell:** `bash -n` passes on `run.sh`.
- **Grep:** clean for attribution words, series ordinals, and
  leftover markers outside the tests.

## Bugs found during the build

1. **The API's 503 path was garbled.** The first draft of
   `create_order` returned a nonsense expression when the
   broker was unreachable. Fix: return the error envelope
   directly, and store the order only after a successful
   publish — an order the pipeline never saw must not sit in
   the store as if it had.
2. **`Store.get` took no default.** Several verify scripts
   called `STORE.get(order_id, {})`; the method takes one
   argument. Fix: `(STORE.get(order_id) or {}).get("status")`.
3. **The capstone verify used the wrong parents index.**
   `capstone/verify.py` sits one level below the repo root,
   not two. Fix: `parents[1]`, not `parents[2]`.
4. **The Lab 06 break did not match the API's indentation.**
   The replacement text for `delivery_mode` used 12 spaces
   where the file has 16. Fix: match the file exactly.
5. **The capstone verify counted the wrong deliveries.** The
   first draft drained the good order and the poison message
   together and expected one delivery. Fix: drain the order
   first, then publish the poison message.
6. **Starlette's TestClient deprecation warning.** Starlette
   1.x warns on importing its TestClient with httpx installed.
   The warning class is `StarletteDeprecationWarning`, a
   subclass of `UserWarning`, so the `pytest.ini` filter on
   `UserWarning` with the exact message silences it.
7. **Unmatched routes bypassed the error envelope.** A request
   to a path with no route returned FastAPI's default
   `{"detail": "Not Found"}`. Cause: the router raises
   Starlette's `HTTPException` for an unmatched path, while
   routes raise FastAPI's subclass — and the handler was only
   registered for FastAPI's class. Fix: register the handler
   for both classes in `create_app()`. The test
   `test_unknown_route_uses_envelope` covers it.
8. **The Lab 00 drill could not find the Compose file.** The
   drill copies the pipeline code, seed data, and lab scripts
   into a throwaway tree, but Lab 00's verify also reads
   `docker-compose.yml` — which was never copied. Fix: the
   drill copies the Compose file too.

## What was not verified live

- **Docker Compose stack.** This machine has no Docker
  daemon, so the stack was never started here: no live
  RabbitMQ, no live workers, no management UI. The Compose
  file, the Dockerfile, and the service commands follow the
  proven pattern from the Blind Spot series (same Compose
  shape, same Dockerfile shape, same loopback-only ports).
  The broker image tag and the Python base image tag were
  verified to exist. The first live run should be Lab 00 on
  a machine with Docker.
- **CI on GitHub.** The workflows are written from the proven
  pattern used by the earlier series (same actions versions,
  same wiki publish flow), but the CI run itself happens
  after the push.
- **The wiki on GitHub.** The pages live in `docs/wiki/` and
  the Next chain was verified locally; the publish happens
  through the wiki workflow after the push.

## Example outputs

Health check:

```json
{"status": "ok", "version": "1.0.0"}
```

Missing order:

```json
{"error": {"code": "not_found", "message": "Order not found"}}
```

A dead-lettered poison message, read back from `orders.dead`:

```json
{"customer": "Nobody", "items": ["Widget"], "total": 9.99}
```
