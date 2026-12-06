# Submission Header: Problem 3 – Adversarial Market-Making Agent

Candidate Name: [Placeholder — legal name not confirmed]
Institution & Roll Identifier: [Placeholder — not confirmed]
GitHub Repository Link: [Final repository URL — not supplied]
Target Commit Hash: [Placeholder — no commit created]

## 1. Problem Definition

An offline deterministic simulator tests whether a two-sided market maker can manage inventory, execution cost and adverse selection. It intentionally contains no live exchange, credentials or fabricated tournament protocol.

## 2. Solution Approach with usecase

The user selects a seed and market regime. A single writer sorts events by timestamp/sequence, updates the book, calculates causal toxicity, proposes/cancels quotes, applies independent risk, matches, books fills and writes JSON metrics. Determinism and auditability were preferred over concurrency.

## 3. User Interface Design

`market-maker run --scenario --seed --events --max-inventory --output` runs an evaluation; `benchmark --seeds --scenario --events --output` compares strategies. The Docker one-command routine is in README. A dashboard was omitted to retain a fast, reproducible workflow.

## 4. System Architecture & Technical Approach

Prices/lots are integers; cash/P&L are `Decimal`. Fair value is `mid + imbalance − inventory×skew`; half-spread is `base + volatility/2 + 4×toxicity`. Toxicity uses actual signed aggressive volume, liquidity imbalance, volatility and prior completed adverse markouts—not price movement mislabeled as flow. Each 5/10-event markout contributes a per-lot observation normalized by a configurable five-tick scale. Severe toxicity widens, shrinks or withdraws quotes. Informed flow is correlated to the participant’s next simulated move without exposing that future move to the maker.

Average-cost accounting realizes P&L on closes and marks remaining inventory. `gross=realized+unrealized`; `net=gross−fees=cash+inventory×mid`, so fees are deducted once. Signed execution edge is buy `mid−price`, sell `price−mid`. Each fill receives causal 5/10-event markouts; negative markouts form adverse-selection cost.

## 5. Invariants, Concurrency & Edge Conditions

Price-time matching, partial fills, duplicate IDs/fills, cancellation, definitive order states and deterministic ties are tested. Inactive book IDs are pruned before every price-sensitive operation. Risk is independent: stale-data age, kill switch, volatility, order quantity, notional and worst-case live same-side reservations are checked before admission. One writer owns all state. Adapter correctness requires future protocol ordering and definitive-cancel guarantees.

## 6. Empirical Benchmarks & Performance Metrics

Actual local run: macOS 26.6.2 arm64, Python 3.12.16; out-of-sample adversarial seeds 101,103,107,109,113; 500 events/seed; starting capital 10,000, fee 2 bps, inventory limit 30. Mean net P&L / mean drawdown / adverse cost: fixed 7,128.25 / 828.33 / 2,734.60; inventory 7,329.94 / 826.93 / 2,800.20; toxicity 7,802.76 / 674.07 / 1,493.20. Thus toxicity led this simulated sample while evaluation should not infer universal superiority. Output reports order/quantity fill rates, median/min/max/std, trade counts and throughput. Sharpe is non-annualized periodic return Sharpe on 10,000 starting capital plus net P&L; zero/negative equity reports status instead.

## 7. Trade-Off Analysis & Scalability Limits

At 10× events, list sorting and cancellation scans dominate. Replace with per-price FIFO queues and a price tree while retaining the sequencer. The official adapter needs protocol, tick/lot, fee, latency, queue and lifecycle rules. Market impact, hidden liquidity and real latency are not modeled.

## 8. AI Assistance Audit Log

Tool used: OpenAI Codex. Genuine defects discovered in generated code: fees were double-counted in net P&L; realized P&L was absent; price changes were incorrectly fed into order-flow toxicity; and absolute execution edge made losses appear positive. Tests exposed and the correction introduced cash-ledger reconciliation, average-cost realized/unrealized P&L, actual signed trade flow, signed edge and causal markouts. Details are in `docs/AI_ASSISTANCE_AUDIT.md`.
