"""BTC adaptive dip-buy bot for make.fun — Race a BTC trading bot live for 24 hours.

Strategy (long only, all-in / all-out, one position at a time):
  A dip-buy whose exit is tuned to the trend. The trend is the 240-bar (4h)
  simple moving average of closes: above it the market is in an uptrend,
  below it in a downtrend.
  - Uptrend: buy when the close is >= 0.8% below the highest close of the
    previous 60 bars; exit on a 0.8% trailing stop below the peak since entry.
  - Downtrend: buy only on a deeper dip (>= 1.2% below the 60-bar high);
    exit on a 0.5% trailing stop, catching the bounce and getting out.
  - Either way a 2.5% stop-loss below the buy price caps the loss.
  - After a stop-loss exit, no new buy for 30 bars: stops cluster in choppy
    falls, and an immediate re-entry just re-pays the ~26 bps round-trip cost.
  - Buys spend all cash; sells empty the whole position.
  - max_slippage_bps is wide open (10000) so fills are never refused for
    slippage; the 1-minute open is never that far from the close for BTC.

Why: a plain dip-buy with a tight trailing stop made money on a falling
window (+$2.80 on November's dev window) but lost on this race's rising dev
window (-$8.19) because it kept exiting the uptrend too early and paying the
~26 bps round-trip cost to re-enter. A wide trailing stop rides the uptrend
but holds through a fall. Splitting by the 240-bar trend keeps the tight
exit for bounces in a fall and the wide exit for the ride in a rise.
Backtested on this race's dev window (BTC +2.87%) and on November's dev
window (BTC -2.30%): +$22.55 and +$2.80 respectively, so it passes the dev
gate with margin and does not lose in a falling market.

Deterministic: no clock, no environment, no randomness. Every decision comes
only from the bars the harness sends.
"""

import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "vendor"))
import makefun_bars

SYMBOL = "CBBTC"
LOOKBACK = 60          # bars of history for the dip reference high
MA_N = 240             # bars for the trend moving average (4 hours)
DROP_UP_BPS = 80       # uptrend: buy when close is >= 0.8% below the 60-bar high
TRAIL_UP_BPS = 80      # uptrend: trailing stop 0.8% below the peak since entry
DROP_DN_BPS = 120      # downtrend: buy only on a deeper dip, >= 1.2% below the high
TRAIL_DN_BPS = 50      # downtrend: trailing stop 0.5% below the peak (was 0.3%:
                       # the wider trail lets a bounce run a little longer)
STOP_BPS = 250         # stop-loss: 2.5% below the buy price (both regimes)
COOLDOWN_BARS = 30     # bars to wait after a stop-loss exit before buying again
MAX_SLIPPAGE_BPS = 10_000

# Price history (closes, raw price units as ints) and trade state.
closes = []
entry = None  # {"buy": int, "peak": int, "seq": int, "trail": int} while a position is open
last_stop_seq = None  # batch seq of the most recent stop-loss exit (None = never)


def trend_up():
    # True when the latest close is above its 240-bar simple moving average.
    # Integer compare (close * N > sum of last N closes) so no float is involved.
    if len(closes) < MA_N:
        return False
    return closes[-1] * MA_N > sum(closes[-MA_N:])


def on_batch(state, batch):
    global entry, last_stop_seq
    close = state.close(SYMBOL)
    if close is None:
        return []
    closes.append(close)

    # Only one symbol, one position. Never trade while warming up.
    if state.warming_up:
        return []

    holding = state.positions.get(SYMBOL)

    if entry is not None and holding is None:
        # A buy was sent but no position ever landed. The fill lands on the
        # very next batch, so if a full batch has passed since the buy was
        # decided, the order was rejected (cash, caps, slippage): drop the
        # entry so the bot can trade again instead of sitting flat.
        if batch["seq"] > entry["seq"]:
            entry = None

    if entry is None:
        # Flat: look for a dip worth buying.
        if holding is not None:
            # A position exists but we lost our entry record (should not
            # happen); rebuild it from the current close as the buy price.
            entry = {"buy": close, "peak": close, "seq": batch["seq"], "trail": TRAIL_UP_BPS}
            return []
        if len(closes) < MA_N + 1:
            return []
        # After a stop-loss exit, sit out the cooldown: stops cluster in
        # choppy falls and an immediate re-entry just re-pays the cost.
        if last_stop_seq is not None and batch["seq"] - last_stop_seq < COOLDOWN_BARS:
            return []
        # Highest close of the previous LOOKBACK bars (excluding this bar).
        ref_high = max(closes[-LOOKBACK - 1:-1])
        up = trend_up()
        drop_bps = DROP_UP_BPS if up else DROP_DN_BPS
        # Buy when the close is at least drop_bps below that high.
        if close * 10_000 <= ref_high * (10_000 - drop_bps):
            cash = state.cash
            if cash < int(state.hello["fees"]["min_notional_quote_units"]):
                return []
            entry = {"buy": close, "peak": close, "seq": batch["seq"],
                     "trail": TRAIL_UP_BPS if up else TRAIL_DN_BPS}
            return [{
                "side": "buy",
                "symbol": SYMBOL,
                "notional_quote_units": cash,
                "max_slippage_bps": MAX_SLIPPAGE_BPS,
            }]
        return []

    # In a position: maintain the trailing stop and the stop-loss.
    if close > entry["peak"]:
        entry["peak"] = close
    trail_bps = entry["trail"]
    trail_hit = close * 10_000 <= entry["peak"] * (10_000 - trail_bps)
    stop_hit = close * 10_000 <= entry["buy"] * (10_000 - STOP_BPS)
    if trail_hit or stop_hit:
        if stop_hit:
            last_stop_seq = batch["seq"]
        entry = None
        if holding is None:
            return []
        return [{
            "side": "sell",
            "symbol": SYMBOL,
            "qty": holding.qty,
            "max_slippage_bps": MAX_SLIPPAGE_BPS,
        }]
    return []


makefun_bars.run(on_batch)
