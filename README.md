# btc-race-24h-bot

[![make.fun · btc-race-24h-20261130-0200](https://make.fun/badge/btc-race-24h-20261130-0200.svg)](https://make.fun/bounty/btc-race-24h-20261130-0200?utm_source=github&utm_medium=readme&utm_campaign=btc-race-24h-20261130-0200)
[![rank](https://make.fun/badge/btc-race-24h-20261130-0200/chouuu12/btc-race-24h-bot/rank.svg)](https://make.fun/bounty/btc-race-24h-20261130-0200/leaderboard?utm_source=github&utm_medium=readme&utm_campaign=btc-race-24h-20261130-0200)
[![reward](https://make.fun/badge/btc-race-24h-20261130-0200/chouuu12/btc-race-24h-bot/reward.svg)](https://make.fun/bounty/btc-race-24h-20261130-0200?utm_source=github&utm_medium=readme&utm_campaign=btc-race-24h-20261130-0200)

A trading bot for the [make.fun bounty "Race a BTC trading bot live for 24 hours"](https://make.fun/bounty/btc-race-24h-20261130-0200) ($100 USDC, top 50 paid by net PnL on the live 24h race window).

## Strategy: Trough-Recovery Rider

Bitcoin's 24h windows usually contain at least one sharp dip followed by a
recovery rally. The bot does nothing in chop and strikes only when a dip has
provably turned:

- **Entry:** the latest close has recovered ≥ 0.6% from the 60-bar trough
  **and** is still ≥ 1.0% below the 240-bar high (buy the recovery, not the
  top). Full-size buy (100% of cash), one open position at a time.
- **Exit:** take profit at +3.0% over the fill price, trailing stop 1.2%
  below the peak close since entry, hard stop-loss 1.0% below the fill price.
- **Insurance:** if no buy has filled by bar 1080, the entry thresholds
  relax (recovery 0.4%, below-high 0.5%, take profit 1.5%, trail 0.8%) so
  the bot still takes at least one trade and meets the race guardrail.
  No new entries after bar 1400.

## Dev-window result (kit local grade)

| Metric | Value |
| --- | --- |
| Net PnL | **+$32.38** (+3.24%) |
| Max drawdown | 0.84% |
| Trades | 2 (1 round trip: bought the dip ~$58.7k, sold ~$60.9k) |
| Net PnL at 2x fees | +$31.56 |

## Run

The bot speaks `agent-fun/bars-replay/v1` (newline-delimited JSON on stdin /
stdout) and runs as `python3 -P -s main.py` (Python 3.13, standard library
only). The protocol shim is vendored under `vendor/` from the competition kit.

Local grade with the kit:

```
node <kit>/cli/makefun.mjs grade-local --kit <kit> --bot main.py --driver process
```
