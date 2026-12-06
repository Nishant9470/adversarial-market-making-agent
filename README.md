# Adversarial Market-Making Agent

Offline, deterministic simulation research for two-sided quoting under inventory and adverse-selection risk. It has no broker integration, credential handling, or invented tournament API.

## One-command evaluation

```sh
docker build -t yubi-mm . && docker run --rm yubi-mm
```

The command runs `data/sample/sample_events.json`, a version-controlled normalized fixture. The Docker build pins Python by digest, verifies a hash-locked uv bootstrap, rejects lock drift, builds a wheel, and installs that wheel without source-path execution.

Local development (Python 3.12):

```sh
uv sync --frozen --all-extras && uv run pytest && uv run market-maker run --input data/sample/sample_events.json --output results.json
```

## Design

One single-writer queue sorts events by `(timestamp, sequence)`. The order book uses price priority then a monotonic arrival sequence, prunes cancelled/filled IDs before every best-price, depth, match and validity calculation, supports partial fills and definitive cancellation, and never remains crossed after matching. Prices are integer ticks and quantities integer lots. A later official adapter must preserve event ordering, definitive cancellation, tick/lot rules, fees and lifecycle semantics.

Fair value is `mid + displayed-book imbalance − inventory × skew`. Quote half-spread is `base + volatility/2 + 4×toxicity`; size contracts as toxicity rises and quoting withdraws at a configured threshold. This is a defensible simulator heuristic, not a prediction model or investment recommendation.

Toxicity uses only causal information: rolling signed *aggressive trade quantity* (buy positive, sell negative), displayed imbalance, rolling volatility, and completed historical adverse markouts. Each 5- and 10-event markout is converted to a per-lot adverse move; their mean is normalized against a configurable five-tick scale, so large fills do not arbitrarily saturate the score. An informed participant’s direction is correlated with its own subsequent simulated fundamental move; the market maker sees that trade only when it arrives, never future midpoint data.

The independent risk manager checks every MM order before the book sees it: kill switch, actual market-data age, volatility, order size, worst-case same-side outstanding reservations, inventory and notional. Opposite quotes never net for limit purposes.

## Accounting and execution quality

Portfolio accounting uses average cost. Closing lots create realized P&L; remaining inventory is marked for unrealized P&L. Cash already includes fees, and `gross = realized + unrealized`, `net = gross − fees = cash + inventory×mid`; fees are therefore deducted exactly once. Fill IDs are idempotent.

Signed spread capture uses execution-time midpoint: MM buy `mid − execution`, MM sell `execution − mid`, both multiplied by quantity. Each MM fill records its midpoint/event index. At 5 and 10 processed-event horizons the simulator records signed markout; only negative markouts add to adverse-selection cost. End-of-run pending horizons are reported, never invented.

Metrics include periodic marked account equity (`starting_capital + net P&L`), terminal P&L decomposition, fees, drawdown, and a non-annualized per-event Sharpe using consecutive account-equity returns. Default starting capital is 10,000 ticks of currency. Sharpe is zero with insufficient observations or zero dispersion; if any observed account equity is zero or negative, no conventional returns are calculated and the result explicitly reports `sharpe_status=nonpositive_equity`, zero observations, and skipped periods. Order fill rate is `MM quote orders with any fill / accepted MM quote orders`; quantity fill rate is `filled MM lots / accepted MM quote lots`. Both are bounded in `[0,1]` and are reported separately.

## CLI and evaluation

```sh
market-maker run --scenario normal --seed 7 --events 300 --output results.json
market-maker benchmark --seeds 101,103,107,109,113 --scenario adversarial --events 500 --output benchmark.json
```

Scenarios are `normal`, `high_volatility`, `low_liquidity`, `jump`, `informed`, `one_sided`, `adversarial`, `delayed`, and `high_rate`. Benchmarks replay identical seed/scenario settings for fixed-spread, inventory-aware, and toxicity-aware variants. Report mean/median/min/max/std net P&L, drawdown, fill/trade metrics, adverse cost and throughput. Do not infer strategy superiority from one metric or scenario.

`--input` consumes a normalized JSON fixture with unique ID, non-negative timestamp,
kind, and integer payload validation. Unsupported kinds, malformed fields, duplicate IDs,
and invalid prices/quantities fail before entering the event queue. The fixture models
sample data; generated scenarios remain separate for stress and adversarial evaluation.

Current out-of-sample benchmark artifact: `data/sample/benchmark_out_of_sample.json`.
On macOS 26.6.2 arm64, Python 3.12.16, five adversarial seeds (101/103/107/109/113),
500 events per seed, fee 2 bps, inventory limit 30, fixed/inventory/toxicity mean net
P&L were 7,128.25 / 7,329.94 / 7,802.76. Toxicity had lower mean drawdown (674.07)
and adverse-selection cost (1,493.20), but these simulated results do not guarantee profit.

## Verification and limits

`pytest` covers accounting reversals, fee idempotency, signed edge/markouts, toxicity causality/recovery, matching, cancellation, explicit order/notional/stale/kill risk rejection, external-event validation, replay, adversarial scenarios and high rate. The recorded 10x run (3,000 events) is in `data/sample/workload_10x.json`; it processed 8,146 events/s on the stated machine. List re-sorting and linear cancellation scans remain the measured code-path bottleneck; replace them with per-price FIFO queues and a price tree while retaining the single-writer boundary. Market impact, hidden liquidity, realistic latency, queue-position modelling, and an official tournament protocol remain outside this simulator. See `docs/TOURNAMENT_INTEGRATION.md`.
