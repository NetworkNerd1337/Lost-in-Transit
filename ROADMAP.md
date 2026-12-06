# Roadmap

Where this series goes next. Items are in rough order; nothing
here is promised on a date.

## Done

- The reference pipeline: SwiftParcel on RabbitMQ, in-memory
  broker stand-in for the verify scripts and tests.
- Labs 00 to 06 and the capstone, each with break-it, fix-it, and
  verify scripts.
- CI drills that prove every break fails and every fix passes.
- The wiki: one page per lab plus reference pages.

## Next

- **A second topology.** A second Compose stack (a fanout
  broadcast, one order event, many subscribers) so learners
  can re-run the routing lab against an unfamiliar shape.
- **A competing-consumer lab.** A lab on scaling a stage to
  two workers: what happens to ordering, and what prefetch
  does about it. Lab 06 introduces it; a full lab would let
  learners measure it.
- **A delayed-message plugin lab.** RabbitMQ's delayed
  message exchange plugin versus the TTL-plus-dead-letter
  pattern: when the plugin is worth installing, and what it
  hides.
- **A streams lab.** RabbitMQ streams for replayable logs:
  what changes when the queue keeps history instead of
  deleting on ack.
- **A second data set.** A second seed file (a different
  shop, or bigger orders) so learners can re-run the labs
  against unfamiliar data.

## Not planned

- A real payment provider. The charge is simulated on
  purpose: the series teaches queues, not payments.
- Clustering. The quorum queue in Lab 06 is a single-node
  quorum queue; a real cluster is a different series.
- Deployment. The stack runs on `127.0.0.1` and that is enough.
