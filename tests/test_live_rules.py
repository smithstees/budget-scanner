"""RSI, session clock, stale bars, price band, and the wheel collateral cap."""
import sys
import types
import unittest
from datetime import datetime, timezone
from unittest.mock import patch
from zoneinfo import ZoneInfo

sys.modules.setdefault('requests', types.ModuleType('requests'))
import chatty_scanner
import config
import indicators
import live_scanner
import scanner
import wheel_scanner

ET = ZoneInfo('America/New_York')
SUMMER = datetime(2026, 10, 28, 15, tzinfo=timezone.utc)  # 11:00 EDT
WINTER = datetime(2026, 12, 1, 16, tzinfo=timezone.utc)   # 11:00 EST


def session_bars(now, prior=True):
    start = now.astimezone(ET).replace(hour=9, minute=30, second=0, microsecond=0).timestamp()
    bars = []
    if prior:
        bars.append(dict(t=start - 3600, c=5, o=5, h=10, l=1, v=100))
        bars.append(dict(t=start - 7200, c=5, o=5, h=9, l=2, v=100))
    i = 0
    while start + i * 300 <= now.timestamp():
        bars.append(dict(t=start + i * 300, c=4.05, o=4.0, h=5, l=4, v=100))
        i += 1
    return bars


class RsiTests(unittest.TestCase):
    def test_flat_bars_are_neutral_not_overbought(self):
        flat = [10.0] * 20
        for fn in (indicators.calc_rsi, live_scanner.calc_rsi, wheel_scanner.calc_rsi):
            self.assertEqual(fn(flat), 50)
        self.assertEqual(scanner.calc_rsi([{'c': 10}] * 20), 50)

    def test_one_way_moves_still_reach_the_extremes(self):
        up = list(range(1, 20))
        down = list(range(20, 1, -1))
        self.assertEqual(indicators.calc_rsi(up), 100)
        self.assertEqual(indicators.calc_rsi(down), 0)
        self.assertIsNone(indicators.calc_rsi([1, 2, 3]))


class SessionTests(unittest.TestCase):
    def test_scheduled_slots_match_both_daylight_seasons(self):
        cases = [
            (datetime(2026, 12, 2, 15, 15, tzinfo=timezone.utc), True),   # 10:15 EST
            (datetime(2026, 12, 2, 14, 15, tzinfo=timezone.utc), False),  # 09:15 EST
            (datetime(2026, 12, 2, 19, 15, tzinfo=timezone.utc), True),   # 14:15 EST
            (datetime(2026, 12, 2, 18, 15, tzinfo=timezone.utc), False),  # 13:15 EST
            (datetime(2026, 10, 28, 14, 15, tzinfo=timezone.utc), True),  # 10:15 EDT
            (datetime(2026, 10, 28, 15, 15, tzinfo=timezone.utc), False), # 11:15 EDT
            (datetime(2026, 10, 28, 18, 15, tzinfo=timezone.utc), True),  # 14:15 EDT
            (datetime(2026, 10, 28, 19, 15, tzinfo=timezone.utc), False), # 15:15 EDT
            (datetime(2026, 11, 28, 15, 15, tzinfo=timezone.utc), False), # Saturday
        ]
        for moment, expected in cases:
            self.assertEqual(live_scanner.in_scheduled_slot(moment), expected, moment.isoformat())

    def test_regular_session_uses_new_york(self):
        self.assertTrue(live_scanner.in_regular_session(SUMMER))
        self.assertTrue(live_scanner.in_regular_session(WINTER))
        closed = WINTER.astimezone(ET).replace(hour=16, minute=5)
        self.assertFalse(live_scanner.in_regular_session(closed))
        self.assertFalse(live_scanner.in_regular_session(datetime(2026, 11, 28, 15, tzinfo=timezone.utc)))

    def test_stale_or_prior_session_bars_do_not_signal(self):
        now = SUMMER
        stale = session_bars(now)
        stale[-1]['t'] = now.timestamp() - 45 * 60
        self.assertIsNone(live_scanner.analyze('TEST', stale, 5, now=now))

        start = now.astimezone(ET).replace(hour=9, minute=30, second=0, microsecond=0)
        early = start.replace(minute=40)
        before = [dict(t=start.timestamp() - 1200 - (24 - i) * 60, c=4.05, o=4, h=5, l=4, v=100)
                  for i in range(25)]
        self.assertIsNone(live_scanner.analyze('TEST', before, 5, now=early))

        closed = now.astimezone(ET).replace(hour=16, minute=10)
        self.assertIsNone(live_scanner.analyze('TEST', session_bars(now), 5, now=closed))

    def test_prior_session_extreme_does_not_set_the_day_range(self):
        sig = live_scanner.analyze('TEST', session_bars(SUMMER), 5, now=SUMMER)
        self.assertIsNotNone(sig)
        self.assertEqual(sig['day_low'], 4)
        self.assertEqual(sig['day_high'], 5)


class PriceBandTests(unittest.TestCase):
    def test_chatty_rejects_a_stock_above_the_band(self):
        bars = [{'o': 100, 'h': 101, 'l': 99, 'c': 100, 'v': 1_000_000} for _ in range(10)]
        with patch.object(chatty_scanner, 'get_bars', return_value=bars):
            self.assertIsNone(chatty_scanner.analyze('IWM', {'type': 'etf', 'required': False}))

    def test_wheel_collateral_defaults_to_a_small_account(self):
        self.assertLessEqual(config.WHEEL_MAX_COLLATERAL, config.ACCOUNT_SIZE)
        self.assertEqual(config.WHEEL_MAX_COLLATERAL, 250)
        self.assertEqual(wheel_scanner.MAX_PRICE, 2.5)


if __name__ == '__main__':
    unittest.main()
