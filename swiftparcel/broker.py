#!/usr/bin/env python3
"""Talking to RabbitMQ, and a small in-memory stand-in for it.

The real path is `pika`: `connect()` opens a BlockingConnection
and `channel_for()` returns a channel with publisher confirms on.

The stand-in is `FakeBroker`. It implements the same small slice
of the pika channel API the workers use — exchange_declare,
queue_declare, queue_bind, basic_publish, basic_get, basic_ack,
basic_nack, basic_reject, basic_qos, basic_consume,
confirm_delivery — so the labs' verify scripts and the test suite
can run without a broker. A lab that needs the live stack says so
in its README; everything else runs against the fake.

The fake models the broker behaviours the labs teach, and no
others:

- routing: direct (exact key), topic (`*` one word, `#` any
  number of words), fanout (every bound queue).
- mandatory publishes: if nothing matches and there is no
  alternate exchange, `basic_publish` raises `UnroutableError`.
  With an alternate exchange declared, the message goes there.
- dead letters: a message nacked or rejected with
  `requeue=False`, and a message that expires in a queue with a
  TTL, is dead-lettered through that queue's
  `x-dead-letter-exchange` (with its `x-dead-letter-routing-key`
  if set, otherwise the message's original routing key). Without
  a dead-letter exchange the message is dropped.
- TTL: `advance_time()` moves the fake clock and expires messages
  in queues that declare `x-message-ttl`. Real RabbitMQ only
  expires from the head of a queue; the fake expires any message
  past its TTL, which is close enough for the labs.
- acknowledgements: with `auto_ack=False` a delivered message
  stays in flight until it is acked, nacked, or rejected. If a
  consumer callback raises, the fake requeues the message — the
  way a broker requeues a message when its consumer's channel
  closes. With `auto_ack=True` the message is gone on delivery,
  whatever the handler does.
- durability: `restart()` drops non-durable queues and every
  message that was not published persistent (`delivery_mode=2`).
- publisher confirms: `confirm_delivery()` records that confirms
  are on; `basic_publish` returns True when the message was
  routed (the way pika returns True once the broker confirms).

The fake is a teaching model, not a broker. It does not do
clustering, flow control, mirroring, or any of the rest.
"""

import os
from collections import deque

import pika
from pika import BasicProperties

DEFAULT_URL = "amqp://swiftparcel:swiftparcel@127.0.0.1:5672/"

MAX_QUEUE_NAME = 255


class UnroutableError(Exception):
    """A mandatory publish matched no queue and no alternate exchange."""


class UnknownDeliveryTag(Exception):
    """An ack/nack/reject named a tag that is not in flight."""


def connect(url: str | None = None):
    """Open a BlockingConnection to the broker.

    The URL comes from `RABBITMQ_URL` when set, so the Compose
    stack can point the services at the `rabbitmq` container.
    """
    return pika.BlockingConnection(
        pika.URLParameters(url or os.environ.get("RABBITMQ_URL", DEFAULT_URL))
    )


def channel_for(source):
    """Return a channel with publisher confirms on.

    `source` is a real BlockingConnection or a FakeBroker (which
    is its own channel). Either way the channel that comes back
    has confirms enabled — a publish that returns True was
    accepted by the broker.
    """
    if isinstance(source, FakeBroker):
        channel = source
    else:
        channel = source.channel()
    channel.confirm_delivery()
    return channel


class _Method:
    """The delivery info pika hands a consumer callback."""

    def __init__(self, delivery_tag, redelivered, exchange, routing_key):
        self.delivery_tag = delivery_tag
        self.redelivered = redelivered
        self.exchange = exchange
        self.routing_key = routing_key


class _QueueDeclareResult:
    """Mimics the object pika's queue_declare returns."""

    class _Method:
        def __init__(self, queue):
            self.queue = queue

    def __init__(self, queue):
        self.method = self._Method(queue)


class _Message:
    def __init__(self, body, properties, exchange, routing_key):
        self.body = body
        self.properties = properties or BasicProperties()
        self.exchange = exchange
        self.routing_key = routing_key
        self.deliveries = 0
        self.delivery_tag = None
        self.queue = None
        self.enqueued_at = 0


class _Queue:
    def __init__(self, name, durable, arguments):
        self.name = name
        self.durable = durable
        self.arguments = dict(arguments or {})
        self.messages: deque[_Message] = deque()
        self.inflight: dict[int, _Message] = {}
        self.consumers: list[tuple] = []

    @property
    def queue_type(self):
        return self.arguments.get("x-queue-type", "classic")

    @property
    def dead_letter_exchange(self):
        return self.arguments.get("x-dead-letter-exchange")

    @property
    def dead_letter_routing_key(self):
        return self.arguments.get("x-dead-letter-routing-key")

    @property
    def message_ttl(self):
        ttl = self.arguments.get("x-message-ttl")
        return int(ttl) if ttl is not None else None


class FakeBroker:
    """An in-memory broker that speaks the workers' slice of pika."""

    def __init__(self):
        self.exchanges: dict[str, dict] = {}
        self.queues: dict[str, _Queue] = {}
        self.bindings: list[tuple[str, str, str]] = []
        self.confirms = False
        self.prefetch_count = 0
        self._next_tag = 1
        self._now_ms = 0

    # -- declarations -------------------------------------------------

    def exchange_declare(self, exchange, exchange_type="direct", durable=False,
                         arguments=None):
        self.exchanges[exchange] = {
            "type": exchange_type,
            "durable": durable,
            "arguments": dict(arguments or {}),
        }

    def queue_declare(self, queue, durable=False, arguments=None, passive=False):
        if passive:
            if queue not in self.queues:
                raise KeyError(f"no such queue: {queue}")
            return _QueueDeclareResult(queue)
        if queue not in self.queues:
            self.queues[queue] = _Queue(queue, durable, arguments)
        return _QueueDeclareResult(queue)

    def queue_bind(self, queue, exchange, routing_key=""):
        binding = (exchange, routing_key, queue)
        if binding not in self.bindings:
            self.bindings.append(binding)

    def queue_purge(self, queue):
        self.queues[queue].messages.clear()

    def queue_depth(self, queue):
        """How many messages are waiting in a queue (not in flight)."""
        return len(self.queues[queue].messages)

    # -- channel settings ----------------------------------------------

    def basic_qos(self, prefetch_count=0, prefetch_size=0, global_qos=False):
        self.prefetch_count = prefetch_count

    def confirm_delivery(self):
        self.confirms = True

    # -- publishing ------------------------------------------------------

    def basic_publish(self, exchange, routing_key, body, properties=None,
                      mandatory=False):
        if isinstance(body, str):
            body = body.encode("utf-8")
        message = _Message(body, properties, exchange, routing_key)
        routed = self._route(message)
        if not routed and mandatory:
            alternate = self.exchanges.get(exchange, {}).get("arguments", {}).get(
                "alternate-exchange"
            )
            if not alternate:
                raise UnroutableError(
                    f"no queue matched {exchange!r} with key {routing_key!r}"
                )
        return routed

    def _route(self, message):
        exchange = self.exchanges.get(message.exchange)
        if exchange is None:
            return False
        matched = [
            queue
            for (ex, key, queue) in self.bindings
            if ex == message.exchange and self._key_matches(exchange["type"], key, message.routing_key)
        ]
        if not matched:
            alternate = exchange["arguments"].get("alternate-exchange")
            if alternate:
                alt = _Message(message.body, message.properties, alternate, message.routing_key)
                return self._route(alt)
            return False
        for queue in matched:
            self._enqueue(queue, message)
        return True

    @staticmethod
    def _key_matches(exchange_type, binding_key, routing_key):
        if exchange_type == "fanout":
            return True
        if exchange_type == "direct":
            return binding_key == routing_key
        # topic: * is one word, # is zero or more words.
        pattern = binding_key.split(".")
        words = routing_key.split(".")
        return FakeBroker._topic_match(pattern, words)

    @staticmethod
    def _topic_match(pattern, words):
        if not pattern:
            return not words
        if pattern[0] == "#":
            return any(
                FakeBroker._topic_match(pattern[1:], words[i:])
                for i in range(len(words) + 1)
            )
        if not words:
            return False
        if pattern[0] == "*":
            return FakeBroker._topic_match(pattern[1:], words[1:])
        return pattern[0] == words[0] and FakeBroker._topic_match(pattern[1:], words[1:])

    def _enqueue(self, queue_name, message):
        queue = self.queues[queue_name]
        copy = _Message(message.body, message.properties, message.exchange, message.routing_key)
        copy.queue = queue_name
        copy.enqueued_at = self._now_ms
        queue.messages.append(copy)

    # -- consuming ---------------------------------------------------------

    def basic_get(self, queue, auto_ack=False):
        q = self.queues[queue]
        if not q.messages:
            return None, None, None
        message = q.messages.popleft()
        tag = self._next_tag
        self._next_tag += 1
        message.delivery_tag = tag
        message.deliveries += 1
        method = _Method(tag, message.deliveries > 1, message.exchange, message.routing_key)
        if not auto_ack:
            message.queue = queue
            q.inflight[tag] = message
        return method, message.properties, message.body

    def basic_ack(self, delivery_tag):
        for queue in self.queues.values():
            if delivery_tag in queue.inflight:
                del queue.inflight[delivery_tag]
                return
        raise UnknownDeliveryTag(f"no in-flight message with tag {delivery_tag}")

    def basic_nack(self, delivery_tag, multiple=False, requeue=True):
        self._settle(delivery_tag, requeue)

    def basic_reject(self, delivery_tag, requeue=False):
        self._settle(delivery_tag, requeue)

    def _settle(self, delivery_tag, requeue):
        for queue in self.queues.values():
            message = queue.inflight.pop(delivery_tag, None)
            if message is None:
                continue
            if requeue:
                message.redelivered = True
                queue.messages.appendleft(message)
            else:
                self._dead_letter(queue, message)
            return
        raise UnknownDeliveryTag(f"no in-flight message with tag {delivery_tag}")

    def _dead_letter(self, from_queue, message):
        exchange = from_queue.dead_letter_exchange
        if not exchange:
            return  # no dead-letter exchange: the message is dropped.
        key = from_queue.dead_letter_routing_key or message.routing_key
        dead = _Message(message.body, message.properties, exchange, key)
        self._route(dead)

    def basic_consume(self, queue, on_message_callback, auto_ack=False):
        self.queues[queue].consumers.append((on_message_callback, auto_ack))
        return f"ctag-{queue}"

    def drain(self, queue=None, limit=100):
        """Deliver waiting messages to the registered consumers.

        Returns the number of deliveries made. A callback that
        raises is treated as a crashed worker: with auto_ack off
        the message is requeued, with auto_ack on it is already
        gone. The limit bounds the loop, so a poison message being
        requeued forever cannot spin forever here.
        """
        delivered = 0
        names = [queue] if queue else list(self.queues)
        while delivered < limit:
            progressed = False
            for name in names:
                q = self.queues[name]
                if not q.messages or not q.consumers:
                    continue
                callback, auto_ack = q.consumers[0]
                method, properties, body = self.basic_get(name, auto_ack=auto_ack)
                if method is None:
                    continue
                delivered += 1
                progressed = True
                try:
                    callback(self, method, properties, body)
                except Exception:
                    # The worker crashed mid-message. With auto_ack
                    # the message is already gone; without it the
                    # broker requeues it for the next delivery.
                    if not auto_ack:
                        message = q.inflight.pop(method.delivery_tag, None)
                        if message is not None:
                            q.messages.appendleft(message)
                if delivered >= limit:
                    break
            if not progressed:
                break
        return delivered

    # -- time and restarts --------------------------------------------------

    def advance_time(self, milliseconds):
        """Move the fake clock and expire messages past their TTL."""
        self._now_ms += milliseconds
        for queue in list(self.queues.values()):
            ttl = queue.message_ttl
            if ttl is None:
                continue
            expired = [
                m for m in queue.messages if self._now_ms - m.enqueued_at >= ttl
            ]
            for message in expired:
                queue.messages.remove(message)
                self._dead_letter(queue, message)

    def restart(self):
        """Simulate the broker restarting.

        Non-durable queues are gone, and with them their messages.
        Durable queues keep only the messages that were published
        persistent. In-flight messages are requeued, the way a
        broker requeues unacked messages when a channel closes.
        """
        for name in list(self.queues):
            queue = self.queues[name]
            if not queue.durable:
                del self.queues[name]
                continue
            queue.messages = deque(
                m
                for m in queue.messages
                if (m.properties.delivery_mode or 1) == 2
            )
            for message in queue.inflight.values():
                queue.messages.appendleft(message)
            queue.inflight.clear()
