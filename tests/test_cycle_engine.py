# -*- coding: utf-8 -*-
from datetime import date, timedelta
from decimal import Decimal
import unittest

from cycle_report.engine import GlobalCycleEngine


class FakeRepository(object):
    def __init__(self):
        today = date(2026, 11, 24)
        self.rows = {
            'rates': [{'observation_date': today, 'spread_2s10s': Decimal('0.3'),
                       'breakeven_inflation_10y': Decimal('2.1'), 'real_rate_10y': Decimal('1.8'),
                       'fed_funds_effective_rate': Decimal('3.5')} for _ in range(21)],
            'inflation': [{'observation_date': today, 'cpi_yoy_pct': Decimal('2.2'),
                           'core_cpi_yoy_pct': Decimal('2.3'), 'core_pce_yoy_pct': Decimal('2.2'),
                           'ppi_yoy_pct': Decimal('2.0')}],
            'labor': [{'observation_date': today-timedelta(days=i*30),
                       'nonfarm_payrolls_change': Decimal('175'), 'unemployment_rate': Decimal('4.1')} for i in range(5)],
            'activity': [{'observation_date': today, 'industrial_production_yoy_pct': Decimal('2.0'),
                          'industrial_production_mom_pct': Decimal('0.2')}],
            'financial': [{'observation_date': today, 'high_yield_oas': Decimal('3.5'),
                           'investment_grade_oas': Decimal('0.9'), 'nfci': Decimal('-0.2')}],
            'money': [{'observation_date': today, 'bank_credit_yoy_pct': Decimal('5.0')}],
        }
    def latest_rows(self, name, limit=24, as_of=None): return self.rows[name]
    def latest_fed_stance(self, report_date=None):
        return {'meeting_end_date': report_date, 'stance_score': Decimal('-10'), 'policy_stance': 'dovish', 'rationale': 'test'}
    def latest_cftc_signals(self, as_of=None): return []
    def upcoming_risks(self, report_date=None, limit=6): return []
    def freshness(self, as_of=None): return [{'source_name': k, 'data_date': date(2026,11,24)} for k in self.rows]


class CycleEngineTest(unittest.TestCase):
    def test_builds_auditable_report(self):
        report = GlobalCycleEngine(FakeRepository()).build(date(2026,11,24))
        self.assertIn(report['regime']['code'], ('goldilocks','reflation','stagflation','deflation'))
        self.assertEqual(report['report_date'], '2026-11-24')
        self.assertTrue(report['dimensions']['growth']['evidence'])
        self.assertEqual(report['freshness'][0]['data_date'], '2026-11-24')
        self.assertEqual(len(report['asset_views']), 10)


if __name__ == '__main__': unittest.main()
