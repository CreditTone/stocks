# -*- coding: utf-8 -*-
from __future__ import unicode_literals

import os
import unittest


ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
CRAWLER = os.path.join(ROOT, "crawler", "stocks_crawler")


class DirectBusinessArchitectureTests(unittest.TestCase):
    def test_runtime_sql_assets_are_absent(self):
        self.assertFalse(os.path.isdir(os.path.join(CRAWLER, "business_sql")))
        self.assertFalse(os.path.exists(os.path.join(CRAWLER, "processors", "sql_runner.py")))

    def test_spiders_do_not_emit_legacy_sql_or_raw_payload(self):
        spider_dir = os.path.join(CRAWLER, "spiders")
        for name in os.listdir(spider_dir):
            if not name.endswith(".py"):
                continue
            with open(os.path.join(spider_dir, name), "r") as handle:
                source = handle.read()
            self.assertNotIn('"_sql"', source, name)
            self.assertNotIn("raw_payload", source, name)

    def test_active_spiders_use_business_pipeline_contract(self):
        active = (
            "CftcDisaggregatedPosition.py", "CftcTffPosition.py", "FedEconomicProjection.py",
            "FedEventCalendar.py", "FedFomcMeeting.py", "FedSpeech.py",
            "FredEconomicObservationCurrent.py", "FredEconomicReleaseEvent.py",
            "MarketPriceDaily.py", "SecCompanyFact.py", "TreasuryOperatingCashBalance.py",
            "TreasuryPublicDebtTransaction.py", "TreasurySecurityAuction.py",
        )
        for name in active:
            with open(os.path.join(CRAWLER, "spiders", name), "r") as handle:
                source = handle.read()
            self.assertTrue("_business" in source or "business_price_item" in source, name)


if __name__ == "__main__":
    unittest.main()
