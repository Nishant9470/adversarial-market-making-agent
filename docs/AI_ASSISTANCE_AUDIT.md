# AI Assistance Audit Log

| Item | Record |
|---|---|
| Tool used | OpenAI Codex (implementation and review) |
| Architecture decision | Kept a deterministic single-writer event loop and integer tick/lot representation; Decimal is used for cash and fees. |
| Genuine issue found | The first end-to-end CLI run raised `TypeError: unsupported operand type(s) for *: 'float' and 'decimal.Decimal'` when the toxicity markout window was empty. Its denominator was an `int`, so `/` produced a float. |
| Evidence and fix | `Toxicity.score` now sums with `Decimal("0")` and divides by `Decimal(max(1, len(...)))`. The full local direct test-function runner and CLI checks were rerun after the correction. |
| Additional edge-case fix | An all-scenario test found that a long negative random walk could propose a sell price below one tick. Taker prices are now clamped to `cfg.tick`; all scenarios then complete with valid prices. |
| Additional invariant fix | The hard-limit test found risk assessed only booked inventory and not live same-side MM orders. Risk now reserves all active MM quantities before admitting a new order, enforcing worst-case position exposure. |
| Additional invariant fix | The same test then found portfolio accounting was booking counterparty fills as MM inventory. Fill accounting is now limited to `owner == "mm"`; counterparties only change the exchange book. |
| Correction audit (2026-12-06) | A deeper review found fees were included in cash and then subtracted again from terminal P&L; realized P&L was always zero; price movement was incorrectly used as signed flow; and absolute execution edge made bad executions positive. Average-cost realized/unrealized accounting, cash-ledger reconciliation, actual aggressive-flow toxicity, signed edge, and causal 5/10-event markouts replaced those shortcuts. New pytest coverage verifies the corrections. |
| Final risk correction (2026-12-06) | A newly added maximum-notional test exposed that risk used midpoint rather than submitted order price. A 101-price buy passed a 100-notional limit at a midpoint of 100. Risk now checks projected inventory against the executable order price; the regression test passes. |
| Benchmark record | Commands and observed results are recorded in `SUBMISSION.md` after local execution. |

No other AI model or development tool was used in this work. This log must be updated if future work uses additional tools.
