# Tournament Integration Boundary

No organizer SDK, wire protocol, authentication method, latency limit, order schema,
or recovery contract was supplied with this project. The simulator must not infer them.

## Available protocol-neutral boundary

`market_maker.adapter` defines validated `MarketObservation`, `OrderIntent`, and
`ExecutionUpdate` records plus normalized fixture-event validation. `Strategy.quotes`
and `RiskManager.check` remain deterministic and can be called behind an adapter.

## Required organizer specifications

1. Market-data snapshot/incremental-update schema and sequencing guarantees.
2. Price/quantity units, tick/lot rules, fees, rebates, and market-session rules.
3. Order submission, replace/cancel, acknowledgement, fill, rejection, and duplicate-message semantics.
4. Authentication, runtime image restrictions, network transport, rate limits, and timeout rules.
5. Disconnect recovery, position/cash reconciliation, leaderboard scoring, and final-round deployment process.

## Minimum adapter work after receipt

Map official messages to the neutral records, persist exchange/client order-ID mappings,
enforce idempotency and sequencing, run risk validation before submissions, implement
resync/reconciliation, and benchmark end-to-end latency on the official environment.

Until then this project is simulator-ready and protocol-independent, not tournament-connectable.
