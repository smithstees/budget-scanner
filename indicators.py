"""Shared price indicators. Flat bars are not a trend."""
from __future__ import annotations


def calc_rsi(closes, period=14):
    """Simple RSI. No gains and no losses is 50, not overbought."""
    if len(closes) < period + 1:
        return None
    gains = 0.0
    losses = 0.0
    for i in range(len(closes) - period, len(closes)):
        change = closes[i] - closes[i - 1]
        if change > 0:
            gains += change
        else:
            losses += abs(change)
    if gains == 0 and losses == 0:
        return 50
    if losses == 0:
        return 100
    if gains == 0:
        return 0
    rs = (gains / period) / (losses / period)
    return round(100 - (100 / (1 + rs)))
