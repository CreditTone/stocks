# -*- coding: utf-8 -*-
from __future__ import unicode_literals

import bisect
import statistics
from collections import defaultdict
from datetime import date

from .engine import GlobalCycleEngine, json_safe


ASSETS = {
    'nasdaq100': 'NQ=F', 'sp500': 'ES=F', 'gold': 'GC=F', 'oil': 'CL=F',
    'copper': 'HG=F', 'usd': 'DX-Y.NYB', 'long_treasury': 'ZB=F',
    'vix': '^VIX',
}
HORIZONS = (21, 63, 126, 252)


class CycleBacktester(object):
    def __init__(self, repository):
        self.repo = repository
        self.engine = GlobalCycleEngine(repository)

    def run(self, start_year=2007, end_date=None):
        end_date = end_date or date.today()
        anchor_prices = self._prices('NQ=F')
        sample_dates = month_end_trading_dates(anchor_prices, start_year, end_date)
        regimes = []
        for sample_date in sample_dates:
            report = self.engine.build(sample_date)
            regimes.append((sample_date, report['regime']['code']))
        buckets = defaultdict(list)
        for asset_code, symbol in ASSETS.items():
            series = self._prices(symbol)
            dates = [x[0] for x in series]
            closes = [x[1] for x in series]
            for sample_date, regime in regimes:
                idx = bisect.bisect_right(dates, sample_date) - 1
                if idx < 0 or not closes[idx]:
                    continue
                for horizon in HORIZONS:
                    target = idx + horizon
                    if target >= len(closes):
                        continue
                    value = closes[target] / closes[idx] - 1
                    buckets[(regime, asset_code, horizon)].append(value)
        as_of = end_date
        results, db_rows = [], []
        for (regime, asset, horizon), values in sorted(buckets.items()):
            row = {
                'as_of_date': as_of, 'regime_code': regime, 'asset_code': asset,
                'horizon_days': horizon, 'sample_count': len(values),
                'average_return': sum(values)/len(values),
                'median_return': statistics.median(values),
                'positive_ratio': sum(1 for x in values if x > 0)/float(len(values)),
                'best_return': max(values), 'worst_return': min(values),
            }
            results.append(json_safe(row))
            db_rows.append((as_of, regime, asset, horizon, len(values), row['average_return'],
                            row['median_return'], row['positive_ratio'], row['best_return'], row['worst_return']))
        self.repo.save_backtest_results(db_rows)
        return {'as_of_date': as_of.isoformat(), 'start_year': start_year,
                'sample_months': len(regimes), 'results': results,
                'warning': '使用当前修订后的宏观历史序列，属于修订后数据回测；下一阶段应使用FRED vintage避免前视偏差。'}

    def _prices(self, symbol):
        rows = self.repo.price_series(symbol)
        result = []
        for row in rows:
            value = row.get('adjusted_close') or row.get('close_price')
            if value is not None:
                result.append((row['price_date'], float(value)))
        return result


def month_end_trading_dates(prices, start_year, end_date):
    result, last_by_month = [], {}
    for observed, _ in prices:
        if observed.year >= start_year and observed <= end_date:
            last_by_month[(observed.year, observed.month)] = observed
    for key in sorted(last_by_month): result.append(last_by_month[key])
    return result
