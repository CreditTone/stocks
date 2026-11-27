# -*- coding: utf-8 -*-
from decimal import Decimal
import unittest

from cycle_report.paper_trading import PaperTradingService


class AlpacaPaperServiceTest(unittest.TestCase):
    def setUp(self):
        self.service = PaperTradingService(None, None, client=object())
        self.item = {
            'code': 'sp500', 'name': '标普500', 'symbol': 'SPY', 'close': 100,
            'setup': {'direction': 'short', 'entry_low': 102, 'entry_high': 104,
                      'stop': 108, 'quality_score': 50, 'distance_pct': 2},
        }

    def test_scales_analysis_levels_to_execution_etf(self):
        levels = self.service._execution_levels(self.item, Decimal('50'))
        self.assertEqual(levels['entry_low'], Decimal('51.00'))
        self.assertEqual(levels['planned'], Decimal('51.00'))
        self.assertEqual(levels['stop'], Decimal('54.00'))
        self.assertEqual(levels['take_profit_2'], Decimal('45.00'))

    def test_risk_and_position_caps_use_whole_shares(self):
        qty = self.service._quantity(Decimal('100000'), Decimal('0'), Decimal('51'), Decimal('54'))
        self.assertEqual(qty, Decimal('333'))

    def test_builds_paper_bracket_order(self):
        levels = self.service._execution_levels(self.item, Decimal('50'))
        payload = self.service._order_payload(self.item, 'SPY', Decimal('10'), levels, '20261124')
        self.assertEqual(payload['side'], 'sell')
        self.assertEqual(payload['order_class'], 'bracket')
        self.assertEqual(payload['limit_price'], '51.00')
        self.assertEqual(payload['stop_loss']['stop_price'], '54.00')
        self.assertEqual(payload['take_profit']['limit_price'], '45.00')
        self.assertTrue(payload['client_order_id'].startswith('atlas-20261124-'))


if __name__ == '__main__':
    unittest.main()
