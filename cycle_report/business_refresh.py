# -*- coding: utf-8 -*-
"""Business-table readiness checks for report generation.

Business tables are maintained by crawler-side Python processors.  The website
must never rebuild raw data or call MySQL stored procedures when a user clicks
"refresh report".
"""
from __future__ import unicode_literals

import time
from datetime import date

from . import db


class BusinessTableRefresher(object):
    """Compatibility facade: verify crawler output, do not transform data."""

    TABLES = (
        ('macro', 'macro_interest_rate', 'observation_date'),
        ('fed', 'fed_policy_stance', 'meeting_end_date'),
        ('treasury', 'treasury_liquidity', 'record_date'),
        ('cftc', 'cftc_positioning', 'report_date'),
        ('cftc_price', 'cftc_price_position_signal', 'report_date'),
        ('sec', 'sec_company_financial_metric', 'filed_date'),
        ('market_price', 'market_price_daily', 'trade_date'),
    )

    def __init__(self, today=None):
        self.today = today or date.today()

    def refresh(self):
        started = time.time()
        results = []
        with db.connection() as conn:
            with conn.cursor() as cursor:
                for name, table, date_column in self.TABLES:
                    cursor.execute(
                        'SELECT MAX(`%s`) AS latest_date, COUNT(*) AS row_count FROM `%s`'
                        % (date_column, table)
                    )
                    row = cursor.fetchone() or {}
                    latest = row.get('latest_date')
                    results.append({
                        'name': name,
                        'table': table,
                        'status': 'ready' if latest is not None else 'empty',
                        'latest_date': latest.isoformat() if hasattr(latest, 'isoformat') else latest,
                        'row_count': int(row.get('row_count') or 0),
                    })
        return {
            'status': 'ok',
            'mode': 'crawler_managed',
            'message': '业务表由爬虫结束后的Python处理器更新，本次仅检查数据并生成报告',
            'refreshed_at': self.today.isoformat(),
            'elapsed_seconds': round(time.time() - started, 3),
            'jobs': results,
        }
