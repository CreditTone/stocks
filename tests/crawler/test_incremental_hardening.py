# -*- coding: utf-8 -*-
import csv
import io
import unittest
import zipfile
from decimal import Decimal

from stocks_crawler.common.cftc import bulk_rows, bulk_url
from stocks_crawler.common.treasury import date_filter
from stocks_crawler.processors.direct import _plain_upsert


class RecordingCursor(object):
    def __init__(self):
        self.sql = None
        self.params = None

    def execute(self, sql, params):
        self.sql = sql
        self.params = params


class IncrementalHardeningTests(unittest.TestCase):
    def test_cftc_bulk_zip_normalizes_and_filters_dates(self):
        output = io.BytesIO()
        with zipfile.ZipFile(output, "w", zipfile.ZIP_DEFLATED) as archive:
            text = io.StringIO()
            writer = csv.writer(text)
            writer.writerow(["Report_Date_as_YYYY-MM-DD", "CFTC_Contract_Market_Code"])
            writer.writerow(["2026-11-10", "001"])
            writer.writerow(["2026-11-17", "002"])
            archive.writestr("report.txt", text.getvalue())
        rows = list(bulk_rows(output.getvalue(), "2026-11-16", "2026-11-26"))
        self.assertEqual(["002"], [row["cftc_contract_market_code"] for row in rows])
        self.assertIn("fut_fin_txt_2026.zip", bulk_url("tff", 2026))
        self.assertIn("fut_disagg_txt_2026.zip", bulk_url("disaggregated", 2026))

    def test_treasury_filter_uses_endpoint_date_field(self):
        self.assertEqual(
            "record_date:gte:2026-11-19,record_date:lte:2026-11-26",
            date_filter("incremental", "2026-11-19", "2026-11-26", 7),
        )
        self.assertEqual(
            "record_date:gte:2026-11-12,record_date:lte:2026-11-26",
            date_filter("incremental", "2026-11-12", "2026-11-26", 14, "record_date"),
        )

    def test_sec_extreme_ratios_become_null_and_upsert_uses_alias(self):
        cursor = RecordingCursor()
        _plain_upsert(cursor, "sec_company_demand_signal", ("cik",), {
            "cik": "0000000001",
            "revenue_yoy_pct": Decimal("999999999999999999"),
            "demand_score": Decimal("NaN"),
        })
        self.assertIn("VALUES (%s,%s,%s) AS new ON DUPLICATE KEY UPDATE", cursor.sql)
        self.assertNotIn("VALUES(`", cursor.sql)
        self.assertEqual(("0000000001", None, None), cursor.params)

    def test_non_finite_treasury_score_becomes_null(self):
        cursor = RecordingCursor()
        _plain_upsert(cursor, "treasury_funding_pressure", ("week_start_date",), {
            "week_start_date": "2026-11-23",
            "funding_pressure_score": Decimal("NaN"),
        })
        self.assertEqual(("2026-11-23", None), cursor.params)

    def test_decimal_values_are_quantized_to_schema_scale(self):
        cursor = RecordingCursor()
        _plain_upsert(cursor, "treasury_funding_pressure", ("week_start_date",), {
            "week_start_date": "2026-11-23",
            "funding_pressure_score": Decimal("52.11926789"),
        })
        self.assertEqual(("2026-11-23", Decimal("52.1193")), cursor.params)

        _plain_upsert(cursor, "cftc_positioning_extreme", ("report_date",), {
            "report_date": "2026-11-17",
            "percentile_52w": Decimal("33.333333333"),
            "zscore_52w": Decimal("1.23456789"),
        })
        self.assertEqual(("2026-11-17", Decimal("33.3333"), Decimal("1.234568")), cursor.params)

    def test_treasury_auction_values_use_schema_scale_and_half_up_rounding(self):
        cursor = RecordingCursor()
        _plain_upsert(cursor, "treasury_auction_signal", ("auction_id",), {
            "auction_id": "auction-1",
            "offering_amt": Decimal("123.456"),
            "bid_to_cover_ratio": Decimal("2.123456785"),
            "direct_bidder_pct": Decimal("5.678075005"),
            "indirect_bidder_pct": Decimal("57.121552995"),
            "primary_dealer_pct": Decimal("27.386526004"),
            "bid_to_cover_zscore": Decimal("-0.612470245"),
            "auction_strength_score": Decimal("63.66235"),
        })
        self.assertEqual((
            "auction-1",
            Decimal("123.46"),
            Decimal("2.12345679"),
            Decimal("5.67807501"),
            Decimal("57.12155300"),
            Decimal("27.38652600"),
            Decimal("-0.61247025"),
            Decimal("63.6624"),
        ), cursor.params)


if __name__ == "__main__":
    unittest.main()
