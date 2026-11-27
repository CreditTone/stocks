# -*- coding: utf-8 -*-
import io
import unittest
from unittest.mock import patch

import openpyxl
from scrapy.http import HtmlResponse, Request, TextResponse

from stocks_crawler.spiders.CboeVolatilityIndexDaily import CboeVolatilityIndexDailySpider
from stocks_crawler.spiders.SecCompanyGuidance import SecCompanyGuidanceSpider
from stocks_crawler.spiders.ShillerMarketValuation import ShillerMarketValuationSpider
from stocks_crawler.spiders.UsBankruptcyStatistics import UsBankruptcyStatisticsSpider


class RiskSpiderTests(unittest.TestCase):
    def test_cboe_mixed_csv_shapes(self):
        spider = CboeVolatilityIndexDailySpider(mode="full", start_date="2026-01-01", end_date="2026-12-31")
        response = TextResponse(url="https://example/VIX.csv", body=b"DATE,OPEN,HIGH,LOW,CLOSE\n01/02/2026,10,12,9,11\n", encoding="utf-8")
        items = list(spider.parse(response, "VIX"))
        self.assertEqual("11", str(items[0]["_business"]["payload"]["values"]["vix_close"]))
        response = TextResponse(url="https://example/VVIX.csv", body=b"DATE,VVIX\n01/02/2026,88.5\n", encoding="utf-8")
        items = list(spider.parse(response, "VVIX"))
        self.assertEqual("88.5", str(items[0]["_business"]["payload"]["values"]["vvix"]))

    def test_bankruptcy_total_row_mapping(self):
        workbook = openpyxl.Workbook()
        sheet = workbook.active
        sheet.append(["District"] + ["x"] * 14)
        sheet.append(["Total", 100, 60, 10, 29, 1, 20, 8, 10, 1, 1, 80, 52, 0, 28])
        content = io.BytesIO()
        workbook.save(content)
        spider = UsBankruptcyStatisticsSpider(mode="full")
        response = Request("https://example/f2.xlsx").replace(body=content.getvalue())
        response = HtmlResponse(url=response.url, body=content.getvalue(), request=response)
        items = list(spider.parse_workbook(response, "2026-09-30", response.url))
        payload = items[0]["_business"]["payload"]
        self.assertEqual(20, payload["business_total"])
        self.assertEqual(80, payload["nonbusiness_total"])
        self.assertEqual(0, payload["nonbusiness_other"])

    def test_shiller_month_parser(self):
        self.assertEqual("2026-09-01", ShillerMarketValuationSpider._month(2026.09))
        self.assertIsNone(ShillerMarketValuationSpider._month(2026.13))

    @patch("stocks_crawler.spiders.SecCompanyGuidance.require_user_agent", return_value="Research test@example.com")
    def test_sec_guidance_extract_and_direction(self, ignored):
        spider = SecCompanyGuidanceSpider(mode="incremental", start_date="2026-01-01", end_date="2026-12-31")
        html = b"<html><style>x</style><p>Capital expenditures support data centers.</p><p>We raised guidance due to strong demand for AI infrastructure.</p></html>"
        text = spider.html_to_text(html.decode("utf-8"))
        excerpts = list(spider.extract_excerpts(text))
        self.assertTrue(any(row[0] == "capital_expenditure" for row in excerpts))
        self.assertTrue(any(row[1] == "raised" for row in excerpts))
        self.assertNotIn("x", text.splitlines())


if __name__ == "__main__":
    unittest.main()
