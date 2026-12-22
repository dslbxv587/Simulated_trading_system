# Simulated Trading System

**Updated 2026-12-21** · **Day 0 in progress** · **Next milestone: one logged SPY paper order**

Build a system that makes the same trading decisions in a backtest and an IBKR paper account. The first demonstration is one manual run. The final demonstration is five consecutive trading days of unattended operation with reconciliation records. Profitability is outside the acceptance criteria.

## Start here

**Next task** — Make the account check safe to test offline. The current [connection script](check_connection.py) calls `connect()` before checking the account, prints account IDs, and relies on an `assert` that passes for an empty list. No paper session or order has been verified in this review.

1. Require an explicit paper account ID beginning with `DU` before connecting. After connecting, reject an empty account list, a mismatch or any non-paper account. Use explicit checks, redact identifiers and always disconnect.
2. Use a fake broker to test missing, non-paper, empty, mixed, mismatched and valid accounts. Prove that invalid configuration prevents connection and that failed checks prevent orders.
3. Once those tests pass, verify read-only access to the local paper Gateway. Confirm account value and a timestamped SPY quote. Record a redacted result here. Keep order submission separate from this check.

## What is verified

| Status | Evidence in this checkout |
| --- | --- |
| Complete | Git repository on `main`. At review, local `HEAD` and the cached `origin/main` both pointed to `e4d4791`. |
| Complete | Python 3.13.7 virtual environment. All 32 pins in [requirements.txt](requirements.txt) match installed package metadata, including `ib_async`, `yfinance` and `pytest`. A clean install remains untested. |
| Complete | [.gitignore](.gitignore) covers local secrets and virtual environments. Neither is tracked. The local [agent rules](AGENTS.md) specify paper trading only. |
| In progress | The connection script parses as Python. The account checks above, Gateway access, market data and a paper fill still need evidence. |
| Pending | The checkout contains no strategy, backtest engine, order ledger, test suite, CI workflow or deployment configuration. |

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

- [ ] **D0 — Finish setup.** Verify the paper Gateway and SPY quote as above. Exclude the data cache from Git and confirm a clean dependency install.
- [ ] **D1 — Daily bars.** Implement `PriceSource` with yfinance and SQLite. A second identical request works offline. Tests reject missing sessions, nonpositive prices and unordered dates.
- [ ] **D2 — Strategy.** Hold SPY only when its close is strictly above its 200-session moving average. Otherwise hold cash. Pass only data through session *t* into the signal. Altering later bars must leave that signal unchanged.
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

**Later strategy extension** — After Stage 3, evaluate SPY, QQQ, TLT and GLD with the same trend filter, 20-session inverse-volatility weights, a 10% annualized volatility target, no leverage and a rebalance threshold above 5 percentage points.

### Failure drills

- [ ] Gateway interruption triggers an alert and the next run recovers.
- [ ] A same-day rerun creates no duplicate order.
- [ ] Stale data blocks the batch and produces an alert.
- [ ] A market holiday causes a clean exit without orders.
- [ ] A simulated position mismatch triggers a reconciliation alert.
- [ ] The kill switch prevents submission.

## Development history

### 2026-12-21 · Setup review

Compared the local checkout with the *Two-Week Implementation Manual for the Paper Trading System* (2026-12-08). Pages 1–2 define the milestones and acceptance criteria, pages 3–6 the architecture and daily plan, and pages 7–11 the safeguards, tests and drills.

Checked Git references, tracked paths, dependency metadata and Python syntax. No broker connection, order, automated test run or deployment was performed. The next change is the offline account check above.

For each new entry, record the date, change, verification result, remaining issue and next action. Keep the newest entry first and redact account identifiers and credentials.
