# -*- coding: utf-8 -*-
from __future__ import unicode_literals

import importlib.util
import os
import unittest
from decimal import Decimal
from unittest import mock


ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
MODULE_PATH = os.path.join(ROOT, "crawler", "stocks_crawler", "processors", "direct.py")
spec = importlib.util.spec_from_file_location("direct_processors", MODULE_PATH)
direct = importlib.util.module_from_spec(spec)
spec.loader.exec_module(direct)


class SequenceCursor(object):
    def __init__(self, results):
        self.results = list(results)
        self.current = []
        self.executed = []

    def execute(self, sql, params=()):
        self.executed.append((sql, params))
        self.current = self.results.pop(0) if self.results else []

    def fetchall(self):
        return list(self.current)

    def fetchone(self):
        return self.current[0] if self.current else None


class CftcCalculationTests(unittest.TestCase):
    def test_percentile_and_zscore(self):
        values = [Decimal("10"), Decimal("20"), Decimal("30"), Decimal("40")]
        self.assertEqual(Decimal("75"), direct._percentile(values, Decimal("30")))
        self.assertGreater(direct._zscore(values, Decimal("40")), Decimal("1"))

    def test_trend_calculates_4_13_26_week_changes(self):
        rows = []
        for index in range(27):
            rows.append({
                "report_date": "2026-11-%02d" % max(1, 26 - index),
                "net_position": 1000 - index * 10,
                "percentile_5y": Decimal("80") - index,
                "zscore_5y": Decimal("1.0") - Decimal(index) / Decimal("100"),
                "crowding_signal": "crowded_long" if index < 3 else "neutral",
            })
        cursor = SequenceCursor([rows])
        captured = {}
        with mock.patch.object(direct, "_plain_upsert", side_effect=lambda c, t, k, v: captured.update(v)):
            direct._cftc_recalc_trend(cursor, "2026-11-26", "GOLD", "managed_money", "2026-11-26 00:00:00")
        self.assertEqual(40, captured["net_change_4w"])
        self.assertEqual(130, captured["net_change_13w"])
        self.assertEqual(260, captured["net_change_26w"])
        self.assertEqual("decelerating_long", captured["position_momentum"])
        self.assertEqual(3, captured["weeks_in_extreme"])
        self.assertEqual("persisted_crowded_long", captured["extreme_transition"])

    def test_price_confirmation_and_returns(self):
        position = [{
            "net_position": 1200, "open_interest": 10000,
            "source_crawled_at": "2026-11-26 01:00:00",
            "net_change_4w": 200, "net_change_13w": 350,
            "position_percentile": Decimal("85"), "flow_signal": "bullish_building",
        }]
        dates = [{"report_date": "2026-11-%02d" % (26 - i)} for i in range(13)]
        prices = []
        for index in range(13):
            prices.append([{
                "return_direction": 1, "price_date": dates[index]["report_date"],
                "close_price": Decimal("120") - Decimal(index * 2),
                "crawled_at": "2026-11-26 02:00:00",
            }])
        cursor = SequenceCursor([position, dates] + prices)
        captured = {}
        with mock.patch.object(direct, "_plain_upsert", side_effect=lambda c, t, k, v: captured.update(v)):
            direct._cftc_recalc_price_signal(cursor, "2026-11-26", "GOLD", "managed_money", None)
        self.assertEqual("bullish_confirmation", captured["price_position_regime"])
        self.assertEqual("none", captured["divergence_signal"])
        self.assertGreater(captured["price_return_4w"], 0)
        self.assertGreater(captured["price_return_12w"], 0)
        self.assertIsNotNone(captured["composite_score"])

    def test_bearish_divergence(self):
        position = [{
            "net_position": 100, "open_interest": 1000, "source_crawled_at": None,
            "net_change_4w": -100, "net_change_13w": -150,
            "position_percentile": Decimal("50"), "flow_signal": "long_liquidation",
        }]
        dates = [{"report_date": "2026-11-%02d" % (26 - i)} for i in range(5)]
        prices = [[{"return_direction": 1, "price_date": d["report_date"],
                   "close_price": Decimal("100") - Decimal(i * 2), "crawled_at": None}]
                  for i, d in enumerate(dates)]
        cursor = SequenceCursor([position, dates] + prices)
        captured = {}
        with mock.patch.object(direct, "_plain_upsert", side_effect=lambda c, t, k, v: captured.update(v)):
            direct._cftc_recalc_price_signal(cursor, "2026-11-26", "SP500", "asset_manager", None)
        self.assertEqual("bearish_divergence", captured["price_position_regime"])
        self.assertEqual("bearish_divergence", captured["divergence_signal"])


if __name__ == "__main__":
    unittest.main()
