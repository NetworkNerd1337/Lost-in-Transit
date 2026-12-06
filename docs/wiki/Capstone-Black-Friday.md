# Capstone — Black Friday

Everything you have learned, at once. The shop's biggest
sale day starts in an hour, and the pipeline is broken in
five ways.

## The situation

Five bugs, one from each of Labs 02, 03, 04, 05, and 06:

1. **"Orders are not being charged."** (Lab 02)
2. **"The payment worker is stuck on one message."** (Lab 03)
3. **"Rejected orders just disappear."** (Lab 04)
4. **"The payment provider is being hammered."** (Lab 05)
5. **"We restarted the broker and lost orders."** (Lab 06)

## Break it

```bash
python capstone/break_it.py
```

Then run the verifier and read the failures — they are your
bug list:

```bash
python capstone/verify.py
```

## Fix it

Work through the failures one at a time. A map, if you want
it:

| Failure | Where to look | Lab |
| --- | --- | --- |
| `order.new` never reaches payment | The payment binding in `swiftparcel/topology.py` — the routing key is wrong | 02 |
| The poison message is delivered over and over | The poison handler in `swiftparcel/worker.py` — the nack requeues it | 03 |
| The payment queue declares no dead-letter exchange | `PAYMENT_QUEUE_ARGS` in `swiftparcel/topology.py` — the DLX is gone | 04 |
| The failing message never waits in the retry queue | `send_to_retry` in `swiftparcel/retry.py` — it publishes straight back to the work exchange | 05 |
| The payment queue is not durable, and orders publish transient | The payment declaration in `swiftparcel/topology.py` and the publish in `swiftparcel/api.py` | 06 |

Fix each one, then re-run the verifier after each fix to
watch the failure count fall. The verify script checks the
behaviour, not the code — any fix that makes the behaviour
right passes.

On the live stack, the same five bugs show up as five
symptoms: orders stuck in `orders.dead`, a payment worker
spinning on one message, a dead-letter queue that stays
empty, a retry queue that stays empty while the payment
queue churns, and a queue that does not survive a broker
restart. The management UI is the fastest way to see all
five at once.

## Check your work

```bash
python capstone/verify.py
```

All checks green means Black Friday is saved: orders reach
payment, poison is dead-lettered after one delivery,
rejected messages land in the dead-letter queue, failing
orders wait in the retry queue, and the payment queue and
its messages survive a restart.

If you get stuck, `python capstone/fix_it.py` applies all
five fixes at once — but the point of the capstone is finding
them yourself. Try to get at least three by hand before you
reach for it.

Next: [The Pipeline](The-Pipeline)
