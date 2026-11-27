# -*- coding: utf-8 -*-
from __future__ import unicode_literals

import io
import re
from datetime import date, datetime, timedelta, timezone
from urllib.parse import urljoin

import openpyxl
import scrapy

from stocks_crawler.common.macro_mysql import mysql_settings


class UsBankruptcyStatisticsSpider(scrapy.Spider):
    """U.S. Courts national Table F-2, 12-month business/nonbusiness totals."""

    name = "us_bankruptcy_statistics"
    index_url = "https://www.uscourts.gov/data-news/reports/statistical-reports/bankruptcy-filings-statistics"
    custom_settings = {
        "RETRY_ENABLED": True, "RETRY_TIMES": 5, "DOWNLOAD_TIMEOUT": 90,
        "DOWNLOAD_DELAY": 0.75, "CONCURRENT_REQUESTS": 2, "COOKIES_ENABLED": False,
        "ITEM_PIPELINES": {"stocks_crawler.pipelines.MysqlTwistedPipeline": 302},
        **mysql_settings()
    }

    def __init__(self, mode="full", lookback_days=180, start_date=None, end_date=None, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.mode = (mode or "full").lower()
        if self.mode not in ("full", "incremental"):
            raise ValueError("mode must be full or incremental")
        today = date.today()
        self.start_date = start_date or ((today - timedelta(days=int(lookback_days))).isoformat() if self.mode == "incremental" else "2007-01-01")
        self.end_date = end_date or today.isoformat()

    def start_requests(self):
        yield scrapy.Request(self.index_url, callback=self.parse_index, dont_filter=True)

    @staticmethod
    def _quarter_date_from_url(url):
        match = re.search(r"/(march|june|september|december)-(\d{4})-quarterly", url, re.I)
        if not match:
            return None
        month = {"march": 3, "june": 6, "september": 9, "december": 12}[match.group(1).lower()]
        day = 31 if month in (3, 12) else 30
        return date(int(match.group(2)), month, day).isoformat()

    def parse_index(self, response):
        count = 0
        for href in response.css('a[href*="quarterly-bankruptcy-filings"]::attr(href)').getall():
            url = urljoin(response.url, href)
            period_end = self._quarter_date_from_url(url)
            if not period_end or period_end < self.start_date or period_end > self.end_date:
                continue
            count += 1
            yield scrapy.Request(url, callback=self.parse_quarter_page,
                                 cb_kwargs={"period_end": period_end}, dont_filter=True)
        self.logger.info("US Courts selected quarter pages=%s dates=%s..%s", count, self.start_date, self.end_date)

    def parse_quarter_page(self, response, period_end):
        links = response.css('a[href*="/bankruptcy-filings/f-2"]::attr(href)').getall()
        links = [x for x in links if not x.rstrip('/').endswith(('f-2-one-month', 'f-2-three-months'))]
        if not links:
            self.logger.warning("No F-2 table page found period=%s url=%s", period_end, response.url)
            return
        yield scrapy.Request(urljoin(response.url, links[0]), callback=self.parse_table_page,
                             cb_kwargs={"period_end": period_end}, dont_filter=True)

    def parse_table_page(self, response, period_end):
        hrefs = response.css('a[href$=".xlsx"]::attr(href)').getall()
        if not hrefs:
            self.logger.warning("No XLSX found period=%s url=%s", period_end, response.url)
            return
        xlsx_url = urljoin(response.url, hrefs[0])
        yield scrapy.Request(xlsx_url, callback=self.parse_workbook,
                             cb_kwargs={"period_end": period_end, "source_url": xlsx_url}, dont_filter=True)

    @staticmethod
    def _integer(value):
        if value in (None, "", "-"):
            return None
        return int(float(value))

    def parse_workbook(self, response, period_end, source_url):
        workbook = openpyxl.load_workbook(io.BytesIO(response.body), read_only=True, data_only=True)
        sheet = workbook.worksheets[0]
        total = None
        for row in sheet.iter_rows(values_only=True):
            if str(row[0] or "").strip().lower() == "total":
                total = row
                break
        if total is None or len(total) < 15:
            raise ValueError("US Courts F-2 total row not found: %s" % source_url)
        values = [self._integer(x) for x in total[1:15]]
        business_other = values[9]
        nonbusiness_other = None
        if values[4] is not None and business_other is not None:
            nonbusiness_other = values[4] - business_other
        payload = {
            "period_end_date": period_end, "period_months": 12,
            "total_cases": values[0], "chapter_7_cases": values[1],
            "chapter_11_cases": values[2], "chapter_13_cases": values[3],
            "other_chapter_cases": values[4], "business_total": values[5],
            "business_chapter_7": values[6], "business_chapter_11": values[7],
            "business_chapter_13": values[8], "business_other": business_other,
            "nonbusiness_total": values[10], "nonbusiness_chapter_7": values[11],
            "nonbusiness_chapter_11": values[12], "nonbusiness_chapter_13": values[13],
            "nonbusiness_other": nonbusiness_other, "source_url": source_url,
            "source_updated_at": datetime.now(timezone.utc).replace(tzinfo=None),
        }
        yield {"period_end_date": period_end,
               "_business": {"processor": "us_bankruptcy", "payload": payload}}
