# Glossary

- **Ack (acknowledgement)** — the consumer telling the
  broker a message is done. Until it is acked, the message
  is the broker's responsibility.
- **Alternate exchange** — the exchange an unroutable message
  is published to instead of being dropped.
- **At-least-once delivery** — the broker's guarantee: a
  message is delivered until it is acked, so it can be
  delivered more than once, never fewer.
- **Binding** — the rule connecting a queue to an exchange: a
  queue is bound to an exchange with a routing key.
- **Broker** — the message server. Here, RabbitMQ.
- **Competing consumers** — two or more workers consuming
  from the same queue, sharing the work — and breaking
  ordering.
- **Dead-letter exchange (DLX)** — the exchange a queue sends
  dead-lettered messages to.
- **Dead-letter queue (DLQ)** — the queue dead-lettered
  messages land in. `orders.dead` in this series.
- **Durable queue** — a queue that survives a broker restart.
- **Exchange** — the router a producer publishes to. Direct,
  topic, fanout, and headers are the types.
- **Fanout exchange** — copies every message to every queue
  bound to it, ignoring routing keys.
- **Mandatory publish** — a publish that fails loudly when
  nothing matches, instead of the message vanishing.
- **Nack** — negative acknowledgement: the consumer telling
  the broker a message failed. With `requeue=True` it is
  redelivered; with `requeue=False` it is dead-lettered.
- **Persistent message** — a message published with
  `delivery_mode=2`, so it survives a broker restart when its
  queue is durable.
- **Poison message** — a message that can never be valid, so
  retrying it always fails the same way.
- **Prefetch** — how many messages a consumer takes before it
  must ack one. Prefetch 1 means one at a time.
- **Publisher confirms** — the broker confirming a publish
  was accepted. Without them, a publish that vanishes is
  never noticed.
- **Quorum queue** — a replicated queue: its contents are
  copied across the broker's nodes.
- **Retry storm** — failing messages retried immediately and
  all at once, until the retry traffic becomes the outage.
- **Routing key** — the key a message is published with, and
  the key a binding matches against.
- **Topic exchange** — routes by pattern: `*` matches one
  word, `#` matches any number of words.
- **Transient failure** — a failure about the moment, not the
  message: worth retrying later.
- **TTL (time-to-live)** — how long a message may sit in a
  queue before it expires (and dead-letters).

Next: [Contributing](Contributing)
