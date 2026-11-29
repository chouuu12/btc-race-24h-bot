"""Trough-Recovery Rider: a cbBTC/USDC 1-minute-bar bot for make.fun
btc-race-24h-20261130-0200 (agent-fun/bars-replay/v1).

Idea
----
Bitcoin's 24h windows usually contain at least one sharp dip followed by a
recovery rally. This bot does nothing in chop and strikes only when a dip has
provably turned:

* Entry: the latest close has recovered >= 0.6% from the 60-bar trough AND is
  still >= 1.0% below the 240-bar high (buy the recovery, not the top).
  Full-size buy (100% of cash), one open position at a time.
* Exit: take profit at +3.0% over the fill price, trailing stop 1.2% below
  the peak close since entry, hard stop-loss 1.0% below the fill price.
* Insurance: if no buy has filled by bar 1080, the entry thresholds relax
  (recovery 0.4%, below-high 0.5%, take profit 1.5%, trail 0.8%) so the bot
  still takes at least one trade and meets the race guardrail. No new
  entries after bar 1400.

All decisions use integer arithmetic on the raw price ints (price_scale 5),
so two runs on the same data produce identical orders. No clock, no network,
no environment, no randomness; standard library only.
"""

import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "vendor"))
import makefun_bars

SYMBOL = "CBBTC"

# Entry/exit parameters, in per-mille (1000 = 100%).
LOOKBACK_TROUGH = 60      # bars for the trough the close must recover from
LOOKBACK_HIGH = 240       # bars for the high the close must stay below
WARMUP_BARS = 240         # bars of history needed before the first trade
RECOVERY_BPS = 6          # close >= trough * (1 + 0.6%)
BELOW_HIGH_BPS = 10       # close <= high240 * (1 - 1.0%)
TAKE_PROFIT_BPS = 30      # sell at entry * (1 + 3.0%)
TRAIL_BPS = 12            # sell at peak * (1 - 1.2%)
STOP_LOSS_BPS = 10        # sell at entry * (1 - 1.0%)
MAX_SLIPPAGE_BPS = 300    # 3%: far above any 1-minute move; avoids rejections

# Insurance thresholds once bar 1080 passes with no filled buy yet.
RELAX_BAR = 1080
RELAX_RECOVERY_BPS = 4
RELAX_BELOW_HIGH_BPS = 5
RELAX_TAKE_PROFIT_BPS = 15
RELAX_TRAIL_BPS = 8
NO_ENTRY_AFTER_BAR = 1400


class Bot:
    def __init__(self):
        self.closes = []          # raw close ints, price_scale 5
        self.entry_price = None   # raw fill price of the open position
        self.peak = None          # highest close since entry
        self.trades = 0           # filled buys so far
        self.active_tp = TAKE_PROFIT_BPS
        self.active_trail = TRAIL_BPS
        self.pending_tp = TAKE_PROFIT_BPS
        self.pending_trail = TRAIL_BPS

    def on_hello(self, state):
        self.__init__()

    def on_batch(self, state, batch):
        # Fold this batch's fills in first: they carry our entry price.
        for fill in batch.get("fills", []):
            if fill.get("symbol") != SYMBOL or fill.get("status") != "filled":
                continue
            if fill.get("side") == "buy":
                self.entry_price = int(fill["price"])
                self.peak = self.entry_price
                self.trades += 1
                self.active_tp = self.pending_tp
                self.active_trail = self.pending_trail
            elif fill.get("side") == "sell":
                self.entry_price = None
                self.peak = None

        for bar in batch.get("bars", []):
            if bar.get("symbol") == SYMBOL:
                self.closes.append(int(bar["c"]))

        if state.warming_up:
            return []

        holding = state.positions.get(SYMBOL)
        qty = holding.qty if holding is not None else 0
        k = len(self.closes) - 1  # index of the latest close
        if k < 0:
            return []

        close = self.closes[k]

        if qty > 0 and self.entry_price is None:
            # Defensive fallback: derive the entry price from the
            # position's cost (cost_quote_units / qty, back to price_scale).
            # cost is in quote units, qty in base units (qty_scale 8):
            # price = cost * 10**(8 + 5) / (qty * 10**6) = cost * 10**7 / qty.
            if holding.qty > 0 and holding.cost > 0:
                self.entry_price = holding.cost * 10**7 // holding.qty
                self.peak = self.entry_price
            else:
                return []

        if qty > 0 and self.entry_price is not None:
            if close > self.peak:
                self.peak = close
            # Take profit.
            if close * 1000 >= self.entry_price * (1000 + self.active_tp):
                return [{"side": "sell", "symbol": SYMBOL, "qty": qty,
                         "max_slippage_bps": MAX_SLIPPAGE_BPS}]
            # Trailing stop from the peak close since entry.
            if close * 1000 <= self.peak * (1000 - self.active_trail):
                return [{"side": "sell", "symbol": SYMBOL, "qty": qty,
                         "max_slippage_bps": MAX_SLIPPAGE_BPS}]
            # Hard stop-loss below the fill price.
            if close * 1000 <= self.entry_price * (1000 - STOP_LOSS_BPS):
                return [{"side": "sell", "symbol": SYMBOL, "qty": qty,
                         "max_slippage_bps": MAX_SLIPPAGE_BPS}]
            return []

        # Flat: look for the dip-recovery entry.
        if k < WARMUP_BARS or k >= NO_ENTRY_AFTER_BAR:
            return []
        if state.cash < 1_000_000:  # below the $1 minimum notional
            return []

        rec = RECOVERY_BPS
        below = BELOW_HIGH_BPS
        tp = TAKE_PROFIT_BPS
        trail = TRAIL_BPS
        if self.trades == 0 and k >= RELAX_BAR:
            rec = RELAX_RECOVERY_BPS
            below = RELAX_BELOW_HIGH_BPS
            tp = RELAX_TAKE_PROFIT_BPS
            trail = RELAX_TRAIL_BPS

        trough = min(self.closes[k - LOOKBACK_TROUGH:k])
        high = max(self.closes[k - LOOKBACK_HIGH:k])
        # close >= trough * (1 + rec/1000) and close <= high * (1 - below/1000).
        if close * 1000 >= trough * (1000 + rec) and \
                close * 1000 <= high * (1000 - below):
            self.pending_tp = tp
            self.pending_trail = trail
            return [{"side": "buy", "symbol": SYMBOL,
                     "notional_quote_units": state.cash,
                     "max_slippage_bps": MAX_SLIPPAGE_BPS}]
        return []


BOT = Bot()


def on_batch(state, batch):
    return BOT.on_batch(state, batch)


def on_hello(state):
    BOT.on_hello(state)


makefun_bars.run(on_batch, on_hello=on_hello)
