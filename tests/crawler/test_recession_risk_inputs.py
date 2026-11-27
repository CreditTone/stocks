# -*- coding: utf-8 -*-
import unittest
from datetime import datetime
from decimal import Decimal

from stocks_crawler.common.fred import DEFAULT_SERIES_IDS, NON_VINTAGE_DAILY_SERIES_IDS
from stocks_crawler.common.sec_edgar import NASDAQ_100_TICKERS
from stocks_crawler.processors.direct import (
    process_fred_observation, process_fred_vintage_observation,
)


class RecordingCursor(object):
    def __init__(self):
        self.calls = []

    def execute(self, sql, params):
        self.calls.append((sql, params))


class RecessionRiskInputTests(unittest.TestCase):
    def test_required_fred_series_are_in_default_collection(self):
        required = {
            "DFEDTARU", "WALCL", "BAMLH0A3HYC", "BUSLOANS", "DRTSCILM",
            "DRTSCIS", "ICSA", "IC4WSA", "CCSA", "SAHMREALTIME",
            "TEMPHELPS", "RRSFS", "PCEC96", "HOUST", "PERMIT", "GDPC1", "CFNAI",
        }
        self.assertTrue(required.issubset(set(DEFAULT_SERIES_IDS)))
        self.assertEqual(50, len(DEFAULT_SERIES_IDS))

    def test_new_series_is_written_to_narrow_risk_table(self):
        cursor = RecordingCursor()
        now = datetime(2026, 11, 27)
        process_fred_observation(cursor, {
            "series_id": "ICSA", "observation_date": "2026-11-21",
            "value": "219000", "retrieved_at": now,
        })
        self.assertEqual(1, len(cursor.calls))
        self.assertIn("risk_indicator_observation_current", cursor.calls[0][0])
        self.assertEqual(("ICSA", "2026-11-21", Decimal("219000"), now), cursor.calls[0][1])

    def test_vintage_processor_preserves_asof_interval(self):
        cursor = RecordingCursor()
        now = datetime(2026, 11, 27)
        process_fred_vintage_observation(cursor, {
            "series_id": "GDPC1", "observation_date": "2026-07-01",
            "realtime_start": "2026-10-29", "realtime_end": "2026-11-24",
            "value": "24000.125", "is_missing": False, "retrieved_at": now,
        })
        self.assertIn("risk_indicator_observation_vintage", cursor.calls[0][0])
        self.assertEqual(Decimal("24000.125"), cursor.calls[0][1][4])
        self.assertEqual(0, cursor.calls[0][1][5])

    def test_daily_non_revision_series_are_skipped_for_vintage(self):
        self.assertIn("DGS10", NON_VINTAGE_DAILY_SERIES_IDS)
        self.assertIn("BAMLH0A3HYC", NON_VINTAGE_DAILY_SERIES_IDS)
        self.assertNotIn("GDPC1", NON_VINTAGE_DAILY_SERIES_IDS)
        self.assertNotIn("ICSA", NON_VINTAGE_DAILY_SERIES_IDS)

    def test_oracle_is_in_sec_ai_universe(self):
        self.assertIn("ORCL", NASDAQ_100_TICKERS)


if __name__ == "__main__":
    unittest.main()
