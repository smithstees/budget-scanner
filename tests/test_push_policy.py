"""No repeat text of the same contract, and no contract over the budget."""
import unittest

import alerts
import config


def contract(**kw):
    base = dict(ticker='sofi', strike=5, expiry='2026-12-18', entry_ask=0.20,
                contract_type='CALL')
    base.update(kw)
    return base


class PushPolicyTests(unittest.TestCase):
    def setUp(self):
        alerts.reset_seen()

    def test_missing_contract_and_over_budget_do_not_send(self):
        self.assertEqual(alerts.push_block_reason(contract(expiry=None), rows=[]),
                         'missing exact contract')
        pricey = contract(entry_ask=config.CONTRACT_MAX + 0.01)
        self.assertEqual(alerts.push_block_reason(pricey, rows=[]),
                         'contract cost above budget')
        self.assertIsNone(alerts.push_block_reason(contract(), rows=[], day='2026-12-02'))

    def test_same_contract_is_not_texted_twice_in_a_day(self):
        prior = [dict(ticker='SOFI', strike=5, expiry='2026-12-18', pushed=True, date='2026-12-02')]
        self.assertEqual(
            alerts.push_block_reason(contract(), rows=prior, day='2026-12-02'),
            'already pushed today')
        self.assertIsNone(
            alerts.push_block_reason(contract(), rows=prior, day='2026-12-03'))
        alerts.mark_pushed(contract())
        self.assertEqual(
            alerts.push_block_reason(contract(), rows=[], day='2026-12-02'),
            'already pushed today')

    def test_wheel_collateral_above_the_account_does_not_send(self):
        idea = dict(ticker='F', strike=5, expiry='2026-12-18', collateral=500)
        self.assertEqual(alerts.push_block_reason(idea, kind='wheel', rows=[]),
                         'collateral above account cap')
        cheap = dict(ticker='F', strike=2, expiry='2026-12-18', collateral=200)
        self.assertIsNone(alerts.push_block_reason(cheap, kind='wheel', rows=[], day='2026-12-02'))


if __name__ == '__main__':
    unittest.main()
