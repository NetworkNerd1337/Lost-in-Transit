# The Topology

Every exchange, queue, and binding in the SwiftParcel
topology, in one place. The source of truth is
`swiftparcel/topology.py`.

## Exchanges

| Exchange | Type | Durable | Notes |
| --- | --- | --- | --- |
| `orders` | topic | yes | The pipeline. Alternate exchange: `orders.dlx` |
| `orders.dlx` | fanout | yes | Collects dead letters |
| `orders.retry` | topic | yes | Feeds the retry queue |

## Queues

| Queue | Durable | Type | Arguments |
| --- | --- | --- | --- |
| `payment` | yes | quorum | `x-dead-letter-exchange: orders.dlx` |
| `packing` | yes | classic | `x-dead-letter-exchange: orders.dlx` |
| `dispatch` | yes | classic | `x-dead-letter-exchange: orders.dlx` |
| `notify` | yes | classic | `x-dead-letter-exchange: orders.dlx` |
| `orders.retry` | yes | classic | `x-message-ttl: 5000`, `x-dead-letter-exchange: orders` |
| `orders.dead` | yes | classic | none |

## Bindings

| Exchange | Routing key | Queue |
| --- | --- | --- |
| `orders` | `order.new` | `payment` |
| `orders` | `order.paid` | `packing` |
| `orders` | `order.packed` | `dispatch` |
| `orders` | `order.dispatched` | `notify` |
| `orders.retry` | `#` | `orders.retry` |
| `orders.dlx` | (any) | `orders.dead` |

## The retry loop, step by step

1. Payment fails transiently. The handler publishes the
   message to `orders.retry` with routing key `order.new`
   and header `x-attempt: 1`, then acks the original.
2. The message waits in `orders.retry` for 5 seconds.
3. The TTL expires. The queue dead-letters the message to
   the `orders` exchange (with no routing-key override, so
   the message's original key (`order.new`) is used) and
   it lands back in `payment`.
4. Each attempt raises `x-attempt`. Past 3 attempts, the
   handler dead-letters the message to `orders.dlx` instead.

Next: [Troubleshooting](Troubleshooting)
