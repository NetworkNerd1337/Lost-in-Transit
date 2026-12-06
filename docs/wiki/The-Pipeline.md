# The Pipeline

How an order moves through SwiftParcel, and what each service
does with it.

## The flow

```mermaid
flowchart LR
    classDef charcoal fill:#1A1A1A,stroke:#C9A86A,color:#F5F1E8
    classDef green fill:#1A1A1A,stroke:#4ADE80,color:#4ADE80
    classDef bronze fill:#1A1A1A,stroke:#C9A86A,color:#C9A86A
    classDef blue fill:#1A1A1A,stroke:#38BDF8,color:#38BDF8
    API[API: POST /orders]:::blue --> PAY[payment]:::green
    PAY --> PACK[packing]:::green
    PACK --> DISP[dispatch]:::green
    DISP --> NOT[notify]:::bronze
    class API,PAY,PACK,DISP,NOT charcoal
```

1. **API** — `POST /orders` validates the order, stores it,
   and publishes `order.new` to the `orders` exchange:
   mandatory, persistent, with publisher confirms on. If the
   broker is unreachable it answers 503 instead of
   pretending the order was accepted.
2. **Payment** — consumes `order.new`, charges the customer
   (simulated), publishes `order.paid`.
3. **Packing** — consumes `order.paid`, packs the items,
   publishes `order.packed`.
4. **Dispatch** — consumes `order.packed`, books the courier,
   publishes `order.dispatched`.
5. **Notify** — consumes `order.dispatched` and tells the
   customer. Nothing is published after this stage.

## The order

```json
{
  "order_id": "ORD-1001",
  "customer": "Ada Lovelace",
  "items": ["Mechanical keyboard"],
  "total": 89.99,
  "status": "received"
}
```

`status` moves `received` → `paid` → `packed` →
`dispatched` → `notified`. The seed file (`data/seed.json`)
holds 8 orders, all starting at `received`.

## The flaky card

An order with total exactly `13.37` always fails the charge
with a transient error, on purpose. It is the lab's way to
watch a retry happen on demand — Lab 05 uses it.

## The services

| Service | Module | Queue | Publishes |
| --- | --- | --- | --- |
| api | `swiftparcel/api.py` | — | `order.new` |
| payment | `swiftparcel/payment.py` | `payment` | `order.paid` |
| packing | `swiftparcel/packing.py` | `packing` | `order.packed` |
| dispatch | `swiftparcel/dispatch.py` | `dispatch` | `order.dispatched` |
| notify | `swiftparcel/notify.py` | `notify` | — |

Every worker shares the same loop in `swiftparcel/worker.py`:
declare the topology, take one message at a time, handle it,
ack it only when it is done.

Next: [The Topology](The-Topology)
