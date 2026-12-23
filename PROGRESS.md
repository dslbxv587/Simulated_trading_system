# Simulated Trading System

**Updated 2026-12-23** · **Paper order script tested offline** · **Next milestone: one logged SPY paper order**

Build a system that makes the same trading decisions in a backtest and an IBKR paper account. The first demonstration is one manual run. The final demonstration is five consecutive trading days of unattended operation with reconciliation records. Profitability is outside the acceptance criteria.

## Start here

**Next task** — Run the one-share SPY paper test (Stage 1).

1. Preview with `python paper_order.py`. The project owner then sends the order with `python paper_order.py --submit` before 09:15 New York time or after the close.
2. After the open on the same day, run `python paper_order.py --status` to match the fill to the log.
3. Define the initial position size and the CAD/USD treatment (see the open design questions) before any strategy-sized order.

## What is verified

| Status | Evidence in this checkout |
| --- | --- |
| Complete | Git repository on `main`. At review, local `HEAD` and the cached `origin/main` both pointed to `e4d4791`. |
| Complete | Python 3.13.7 virtual environment. All 36 pins in [requirements.txt](requirements.txt) match installed package metadata, including `ib_async`, `yfinance` and `pytest`. A clean install into a new virtual environment passed `pip check` and the test suite on 2026-12-23. |
| Complete | [.gitignore](.gitignore) covers local secrets, virtual environments and the data cache directory `/.cache/`. None is tracked. The local [agent rules](AGENTS.md) specify paper trading only. |
| Complete | The [connection check](check_connection.py) validates the account before and after connecting, redacts identifiers and always disconnects. 11 offline tests pass. |
| Complete | Read-only paper Gateway access, account value and a delayed SPY quote (2026-12-22). |
| Complete | [SPY daily closes](daily_bars.py) are downloaded from Yahoo Finance and validated, including against the NYSE calendar. A [SQLite cache](price_cache.py) makes later runs for the same session work offline. 26 offline tests pass. |
| In progress | The [one-share paper order](paper_order.py) passes 24 offline tests. No order has been sent and no fill is verified. |
| Complete | The [SPY signal](strategy.py) compares the latest close with the 200-session simple moving average. All 7 [strategy tests](tests/test_strategy.py) pass. |
| Complete | The [manual run](manual_run.py) logs one line per run and submits no orders. 7 offline tests pass. |
| Pending | A backtest engine, an order ledger, CI and deployment. |

## Six milestones

The manual's opening roadmap sets the implementation order. Its two-week schedule below supplies the detailed checks. Start with **SPY only**. Keep the four-ETF model for after the SPY backtest and the web dashboard for after core acceptance.

| Stage | Status | Evidence required to close |
| --- | --- | --- |
| 1. Manual paper run | In progress | Read daily bars, calculate the signal and run the paper-only checks. Match a visible SPY paper order to one log entry. |
| 2. Automated checks | Pending | Extract small functions. Run 5–8 initial tests in GitHub Actions, including look-ahead and share sizing. Save a passing run. |
| 3. Reproducible backtest | Pending | Reuse the signal and order logic. One command reproduces the equity curve, benchmark and reported metrics. |
| 4. Durable records | Pending | Persist runs, orders and fills in SQLite. A same-day rerun and recovery after submission each leave one set of orders. |
| 5. Read-only web view | Deferred | A FastAPI page displays current positions and order history. This is outside the two-week acceptance criteria. |
| 6. Scheduled operation | Pending | Run the app and Gateway on a server for five consecutive trading days. Keep daily reconciliation and alert evidence. |

## Two-week checklist

Day numbers refer to the manual, not elapsed time. Check a box only when its evidence is available. If the five-day observation window extends past Day 10, keep it open.

### Week 1 · Data, strategy and backtesting

- [x] **D0 — Finish setup.** Verify the paper Gateway and SPY quote. Exclude the data cache from Git and confirm a clean dependency install.
- [ ] **D1 — Daily bars.** Implement `PriceSource` with yfinance and SQLite. A second identical request works offline. Tests reject missing sessions, nonpositive prices and unordered dates.
- [ ] **D2 — Strategy.** Hold SPY only when its close is strictly above its 200-session moving average. Otherwise hold cash. Pass only data through session *t* into the signal. Altering later bars must leave that signal unchanged. The signal is done; a committed look-ahead test is still needed with the backtest loop.
- [ ] **D3 — Orders and costs.** Convert targets to whole shares without negative cash. Model configured commissions and 2 bps of slippage per trade. Verify next-session opening fills against a hand-calculated example.
- [ ] **D4 — Report.** The planned command `trader backtest --start 2015-01-01` produces an equity curve, SPY buy-and-hold comparison, annualized return, volatility, Sharpe ratio, maximum drawdown and turnover.
- [ ] **D5 — Robustness.** Compare 150/200/250-session averages and 3/5/10 percentage-point rebalance thresholds. Show 2022 separately. Document assumptions, limitations and reproduction commands. Tag `v0.1` after CI passes.

### Week 2 · Paper execution and operations

- [ ] **D6 — IBKR integration.** Compare overlapping IBKR and yfinance closes within 0.5%. Verify account value and positions. For an authorized paper test, match a one-share SPY market-on-open order to its Gateway reference and local log.
- [ ] **D7 — Persistence and risk.** Store runs, signals, orders, fills, positions and reconciliations. Verify that `run-daily --dry-run` records decisions without submitting. Test same-day retries, crash recovery and both kill switches.
- [ ] **D8 — Deployment.** Run the app and Gateway with Docker Compose. Verify a scheduled run, reconnection after restart and separate client IDs for execution and reconciliation.
- [ ] **D9 — Reconciliation.** Compare expected and actual positions, fills, slippage and replayed signals. Confirm delivery of a daily summary and a deliberately triggered mismatch alert. Test failed-run and missing-run alerts.
- [ ] **D10 — Failure drills.** Record all six results below. Add an architecture diagram, redacted operating evidence, quickstart, design decisions, reproducible results and limitations to the README.

## Checks before accepting the system

| Area | Pass condition |
| --- | --- |
| Decision timing | Use the close on *t* and the next trading session's open for execution. Share strategy, sizing and risk logic between `SimBroker` and the paper-only `IBKRBroker`. Identical inputs produce identical proposed orders. |
| Duplicate prevention | Use a unique trading day and a deterministic date-symbol-side key in SQLite and IBKR `orderRef`. Check both stores before retrying a submission whose outcome is uncertain. |
| Risk | Reject the entire batch and alert on account, allowlist, session or data-freshness failures. Limit one order to 50% of net asset value and daily turnover to 100%. A `KILL` file or `TRADING_DISABLED=1` blocks orders. |
| Schedule | Use `America/Toronto` and an exchange calendar. Plan at 17:30, target the next session's 09:30 open and reconcile at 10:00. Store timestamps in UTC. |
| Alerts | Flag any position mismatch, unfilled or rejected order, slippage above 20 bps, or replayed target-weight difference above 0.1 percentage point. |
| Tests and delivery | At least 25 unit tests in CI with a fake broker. Keep Gateway integration tests separate. Track the manual's goal of 40+ focused commits and record decisions in `docs/decisions.md`. |
| Operational evidence | Retain five consecutive trading days of unattended runs, reconciliations and summaries. Record the actual dates and redacted evidence before closing Stage 6. |

**Open design question** — A move from cash to a full SPY position can exceed the single-order limit. Define the initial position size before the first order. Keep the risk limit in force.

**Open design question** — The paper account's base currency is CAD and SPY trades in USD. Convert net asset value to USD before sizing orders and applying risk limits, and decide how USD purchases are funded.

**Later strategy extension** — After Stage 3, evaluate SPY, QQQ, TLT and GLD with the same trend filter, 20-session inverse-volatility weights, a 10% annualized volatility target, no leverage and a rebalance threshold above 5 percentage points.

### Failure drills

- [ ] Gateway interruption triggers an alert and the next run recovers.
- [ ] A same-day rerun creates no duplicate order.
- [ ] Stale data blocks the batch and produces an alert.
- [ ] A market holiday causes a clean exit without orders.
- [ ] A simulated position mismatch triggers a reconciliation alert.
- [ ] The kill switch prevents submission.

## Development history

### 2026-12-23 · Local price cache

- **Issue and cause** — A manual run failed with `YFRateLimitError`. Every run downloaded the full history again, so repeated runs could reach Yahoo's request limit.
- **Solution** — Added `price_cache.py`. A validated download is saved to `.cache/prices.sqlite` and reused until the next session completes. Saved prices must pass the same checks as a download, so old prices are never used as current. A rate limit is now logged as `rejected` with advice to wait.
- **Verification** — `python -m pytest -q`: 75 passed. With real data through 2026-12-21, one download and one cache-only read returned the same 3262 dates and closes.
- **Remaining** — At 10:44 UTC Yahoo still had no close for 2026-12-22. Rejected data is not saved, so each rerun downloads again until Yahoo is complete. IBKR daily bars (D6) would provide a second source. D1 still needs the `PriceSource` interface.

### 2026-12-23 · Stage 1 one-share order script

- **Change** — Added `paper_order.py` and `tests/test_paper_order.py`. The script previews by default and can only buy one SPY share, market on open. It checks the kill switch, session, log, paper account and IBKR order references before sending. `connect_paper` gained a `readonly` argument.
- **Correction** — In `ib_async`, `readonly=True` only limits startup requests and does not block orders. `check_connection.py` is safe because it contains no order call.
- **Retry rule** — The intent is logged before sending. Only a definite rejection may be retried. A crash or unclear result blocks a retry until it is checked in IBKR.
- **Verification** — `python -m pytest -q`: 71 passed offline. No Gateway connection was made and no order was sent.
- **Open risk** — IBKR lists "Auction" orders as unsupported in paper accounts and does not say whether market-on-open orders are affected. Orders are also expected to fail if "Read-Only API" is enabled in the Gateway. The one-share test will settle both.
- **Next** — The project owner runs the preview and the paper test, suggested for 2026-12-28.

### 2026-12-23 · Stage 1 trading-calendar check

- **Change** — Added `validate_sessions` to `daily_bars.py`, using `exchange_calendars` (named in the manual). Closes must match every completed NYSE session since 2014-01-01. An absent latest bar, a gap or a bar on a holiday is rejected with its date. `requirements.txt` gains four pins and is now UTF-8 instead of UTF-16, so Git can show its changes.
- **Verification** — `python -m pytest -q`: 47 passed, also in a clean virtual environment. All 3262 real sessions through 2026-12-21 match the calendar. A real run at 08:24 UTC still logged `rejected`, because Yahoo had not filled in the 2026-12-22 close.
- **Remaining** — D1 still needs the `PriceSource` interface and SQLite cache.
- **Next** — Decide the position size and CAD/USD treatment, then prepare the one-share paper test.

### 2026-12-23 · Stage 1 manual run without orders

- **Change** — Added `manual_run.py` and `tests/test_manual_run.py`. Each run appends one JSON line to `logs/decisions.jsonl`, which Git ignores. A valid run records the session, close, average and target. Rejected data and unexpected errors record a reason and no target.
- **Issue and cause** — Yahoo Finance returned the 2026-12-22 bar without a close, so price validation failed. The error did not name the date.
- **Solution** — Keep rejecting the series, because dropping the bar would present an older signal as current. The error now names the date. Rerun after Yahoo fills in the close.
- **Verification** — `python -m pytest -q`: 37 passed. A real run at 07:48 UTC logged `rejected` for 2026-12-22. A real-data run with the clock set to 2026-12-22 08:00 UTC logged session 2026-12-21, close 731.48, average 731.8802 and target `CASH`.
- **Remaining** — If Yahoo omits the latest bar entirely, the run uses the previous session without a warning. Fixed later the same day by the trading-calendar check.
- **Next** — The stale-data check, completed on the same day.

### 2026-12-22 · Stage 1 SPY signal

- **Change** — Implemented `should_hold_spy` in `strategy.py`. Fewer than 200 closes raise `ValueError`. The last 200 sessions include the decision day. Only a close strictly above their mean returns `True`.
- **Rounding** — A pandas mean of 200 identical closes of 731.48 rounded down to 731.4799999999999 locally. Using `statistics.mean` kept that flat series at 731.48 and avoided a false hold signal.
- **Verification** — All 7 existing strategy tests and all 30 project tests passed offline. Additional one-off checks covered flat prices, adjacent floats and 601 rolling windows against an integer reference. Changing future bars left the signal unchanged when the caller passed `history.loc[:t]`.
- **Next** — Integrate the signal with validated daily closes and log each decision. The caller must enforce the date cutoff. D1 cache and data checks remain open. No broker connection or order was involved.

### 2026-12-22 · Stage 1: SPY daily closes

- **Change** — Added `daily_bars.py` and `tests/test_daily_bars.py`. Closes are adjusted for dividends and splits. Today's bar is ignored until 17:00 New York time. History starts on 2014-01-01, so the 200-session average is available when a backtest starts in 2015.
- **Verification** — `python -m pytest -q`: 23 passed. `python daily_bars.py`: 3262 completed sessions from 2014-01-02 to 2026-12-21, close 731.48.
- **Remaining** — No SQLite cache, missing-session check or staleness check yet, so D1 stays open.
- **Next** — The signal function, written by the project owner.

### 2026-12-22 · Day 0 completed

- **Change** — Rewrote `check_connection.py` and added `tests/test_check_connection.py`. Added `/.cache/` to `.gitignore`; a plain `data/` rule would also have ignored the planned `src/trader/data/` package.
- **Issue and cause** — The old script connected before checking the account, printed account IDs, and used an `assert` that passes for an empty list.
- **Solution** — An invalid `IB_ACCOUNT` now prevents connection. Empty, non-paper, mixed or mismatched Gateway accounts raise an error and disconnect. The connection is read-only and fetches no account data before verification.
- **Verification** — `python -m pytest -q`: 11 passed. `python check_connection.py` at 08:06 UTC: paper account `DU***` verified, net liquidation returned in CAD, SPY last 730.10 (delayed). The time shown is when the quote was received, not when the trade occurred. No order was submitted.
- **Remaining** — The order path does not exist yet, so "failed checks prevent orders" must be tested when it is added.
- **Next** — Stage 1 manual run, as described under Start here.

### 2026-12-21 · Setup review

Compared the local checkout with the *Two-Week Implementation Manual for the Paper Trading System* (2026-12-08). Pages 1–2 define the milestones and acceptance criteria, pages 3–6 the architecture and daily plan, and pages 7–11 the safeguards, tests and drills.

Checked Git references, tracked paths, dependency metadata and Python syntax. No broker connection, order, automated test run or deployment was performed. The next change was the offline account check, completed on 2026-12-22.

For each new entry, record the date, change, verification result, remaining issue and next action. Keep the newest entry first and redact account identifiers and credentials.
