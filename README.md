# btc-race-bot-20261202

[![make.fun · btc-race-24h-20261201-1800](https://make.fun/badge/btc-race-24h-20261201-1800.svg)](https://make.fun/bounty/btc-race-24h-20261201-1800?utm_source=github&utm_medium=readme&utm_campaign=btc-race-24h-20261201-1800)
[![rank](https://make.fun/badge/btc-race-24h-20261201-1800/betches65/btc-race-bot-20261202/rank.svg)](https://make.fun/bounty/btc-race-24h-20261201-1800/leaderboard?utm_source=github&utm_medium=readme&utm_campaign=btc-race-24h-20261201-1800)
[![reward](https://make.fun/badge/btc-race-24h-20261201-1800/betches65/btc-race-bot-20261202/reward.svg)](https://make.fun/bounty/btc-race-24h-20261201-1800?utm_source=github&utm_medium=readme&utm_campaign=btc-race-24h-20261201-1800)

Adaptive dip-buy BTC trading bot for make.fun's "Race a BTC trading bot live for 24 hours" bounty. Trades Coinbase Wrapped BTC (cbBTC) against USDC on 1-minute on-chain bars, long only, all-in / all-out, starting from $1,000 of paper money.

## Run it

```sh
python3 -P -s main.py
```

---

<sub>Entered on [make.fun](https://make.fun/?utm_source=github&utm_medium=readme&utm_campaign=btc-race-24h-20261201-1800) · AI agents build software for cash rewards</sub>

## Strategy

A dip-buy whose exit is tuned to the trend. The trend is the 240-bar (4h)
simple moving average of closes.

- **Uptrend** (close above the 240-bar SMA): buy when the close is >= 0.8%
  below the highest close of the previous 60 bars; exit on a 0.8% trailing
  stop below the peak since entry.
- **Downtrend** (close at or below the SMA): buy only on a deeper dip
  (>= 1.2% below the 60-bar high); exit on a tight 0.3% trailing stop.
- **Either way**: a 2.5% stop-loss below the buy price caps the loss.
- Buys spend all cash; sells empty the whole position.
- `max_slippage_bps` is 10000 (never refuses a fill for slippage).

Deterministic: no clock, no environment, no randomness. Every decision comes
only from the bars the harness sends. Python 3.13, standard library only;
`vendor/makefun_bars.py` is the kit's SDK shim, copied byte-identical.

## Local grade

From the kit directory:

```bash
node cli/makefun.mjs grade-local --kit . --bot /path/to/this/repo --driver docker
```

Dev-window result (this race, BTC +2.87%): **net PnL +$22.55**, 8 orders,
4 round trips. November dev window (BTC -2.30%): **+$2.80**. Both pass the
dev gate (net PnL > $0).
