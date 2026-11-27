# -*- coding: utf-8 -*-
from __future__ import unicode_literals

import io
import math
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal, InvalidOperation
from email.utils import parsedate_to_datetime

import scrapy
import xlrd

from stocks_crawler.common.macro_mysql import mysql_settings


class ShillerMarketValuationSpider(scrapy.Spider):
    """Robert Shiller/Yale monthly long-run U.S. valuation spreadsheet."""

    name = "shiller_market_valuation"
    default_url = "http://www.econ.yale.edu/~shiller/data/ie_data.xls"
    custom_settings = {
        "RETRY_ENABLED": True, "RETRY_TIMES": 5, "DOWNLOAD_TIMEOUT": 120,
        "DOWNLOAD_DELAY": 1, "CONCURRENT_REQUESTS": 1, "COOKIES_ENABLED": False,
        "ITEM_PIPELINES": {"stocks_crawler.pipelines.MysqlTwistedPipeline": 302},
        **mysql_settings()
    }

    def __init__(self, mode="full", lookback_days=550, start_date=None, end_date=None,
                 source_url=None, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.mode = (mode or "full").lower()
        if self.mode not in ("full", "incremental"):
            raise ValueError("mode must be full or incremental")
        today = date.today()
        self.start_date = start_date or ((today - timedelta(days=int(lookback_days))).isoformat() if self.mode == "incremental" else "1871-01-01")
        self.end_date = end_date or today.isoformat()
        self.source_url = source_url or self.default_url

    def start_requests(self):
        yield scrapy.Request(self.source_url, callback=self.parse, dont_filter=True)

    @staticmethod
    def _decimal(value):
        if value in (None, "", "NA", "N/A"):
            return None
        try:
            result = Decimal(str(value))
            return result if result.is_finite() else None
        except (InvalidOperation, ValueError):
            return None

    @staticmethod
    def _month(value):
        try:
            number = float(value)
            year = int(math.floor(number))
            month = int(round((number - year) * 100))
            if month < 1 or month > 12:
                return None
            return "%04d-%02d-01" % (year, month)
        except (TypeError, ValueError):
            return None

    def parse(self, response):
        book = xlrd.open_workbook(file_contents=response.body)
        sheet = book.sheet_by_name("Data")
        header = response.headers.get(b"Last-Modified")
        try:
            source_updated = parsedate_to_datetime(header.decode("ascii")).astimezone(timezone.utc).replace(tzinfo=None) if header else datetime.now(timezone.utc).replace(tzinfo=None)
        except Exception:
            source_updated = datetime.now(timezone.utc).replace(tzinfo=None)
        emitted = 0
        for index in range(8, sheet.nrows):
            row = sheet.row_values(index)
            observation_month = self._month(row[0] if row else None)
            if not observation_month or observation_month < self.start_date or observation_month > self.end_date:
                continue
            payload = {
                "observation_month": observation_month,
                "sp500_price": self._decimal(row[1]), "dividend": self._decimal(row[2]),
                "earnings": self._decimal(row[3]), "cpi": self._decimal(row[4]),
                "long_interest_rate": self._decimal(row[6]), "real_price": self._decimal(row[7]),
                "real_dividend": self._decimal(row[8]), "real_total_return_price": self._decimal(row[9]),
                "real_earnings": self._decimal(row[10]), "cape": self._decimal(row[12]),
                "total_return_cape": self._decimal(row[14]), "excess_cape_yield": self._decimal(row[16]),
                "source_url": self.source_url, "source_updated_at": source_updated,
            }
            if payload["sp500_price"] is None:
                continue
            emitted += 1
            yield {"observation_month": observation_month,
                   "_business": {"processor": "shiller_valuation", "payload": payload}}
        self.logger.info("Shiller valuation emitted=%s dates=%s..%s source_last_modified=%s",
                         emitted, self.start_date, self.end_date, source_updated)
