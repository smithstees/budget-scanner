"""Decide whether a scanner may text a contract. Does not send the text."""
from __future__ import annotations

import math

import config
import signal_log

# Same-process guard so one run cannot text the same contract twice
# even if the log write has not landed yet.
_SEEN = set()


def reset_seen():
    _SEEN.clear()


def contract_key(sig):
    """Ticker, strike, and expiry identify one contract for the day."""
    ticker = str(sig.get("ticker") or "").upper()
    expiry = sig.get("expiry") or sig.get("real_expiry")
    strike = sig.get("strike")
    if strike is None:
        strike = sig.get("real_strike")
    if not ticker or not expiry or strike is None:
        return None
    try:
        strike_value = float(strike)
    except (TypeError, ValueError):
        return None
    if not math.isfinite(strike_value) or strike_value <= 0:
        return None
    return (ticker, f"{strike_value:.2f}", str(expiry))


def premium_dollars(sig):
    """Dollars to buy one contract, from the ask when we have one."""
    for key in ("entry_ask", "real_ask", "est_cost"):
        if sig.get(key) is None:
            continue
        try:
            per_share = float(sig[key])
        except (TypeError, ValueError):
            continue
        if math.isfinite(per_share) and per_share > 0:
            return per_share * 100
    return None


def push_block_reason(sig, kind="long", rows=None, day=None):
    """Return a short reason to skip the text, or None when it may be sent.

    ``rows`` and ``day`` are for tests. Production reads signals.jsonl and
    today's New York date.
    """
    key = contract_key(sig)
    if key is None:
        return "missing exact contract"
    if kind == "long":
        cost = premium_dollars(sig)
        cap = config.CONTRACT_MAX * 100
        if cost is None or cost > cap + 1e-9:
            return "contract cost above budget"
    elif kind == "wheel":
        try:
            collateral = float(sig.get("collateral"))
        except (TypeError, ValueError):
            return "missing collateral"
        if (not math.isfinite(collateral)
                or collateral > config.WHEEL_MAX_COLLATERAL + 1e-9):
            return "collateral above account cap"
    else:
        return "unknown push kind"
    if key in _SEEN:
        return "already pushed today"
    when = day or signal_log._et_date_str()
    history = signal_log.read_signals() if rows is None else rows
    for row in history:
        if not row.get("pushed") or row.get("date") != when:
            continue
        if contract_key(row) == key:
            return "already pushed today"
    return None


def mark_pushed(sig):
    key = contract_key(sig)
    if key:
        _SEEN.add(key)
