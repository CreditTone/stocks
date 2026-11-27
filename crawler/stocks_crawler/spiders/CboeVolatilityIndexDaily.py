# -*- coding: utf-8 -*-
from __future__ import unicode_literals

import csv
import io
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal, InvalidOperation

import scrapy

from stocks_crawler.common.macro_mysql import mysql_settings


class CboeVolatilityIndexDailySpider(scrapy.Spider):
    """Cboe-authorized historical volatility index files, one business row/day."""

    name = "cboe_volatility_index_daily"
    base_url = "https://cdn-api.cboe.com/api/global/us_indices/daily_prices/%s_History.csv"
    series = ("VIX", "VIX9D", "VIX3M", "VIX6M", "VVIX", "OVX", "GVZ")
    custom_settings = {
        "RETRY_ENABLED": True, "RETRY_TIMES": 5, "DOWNLOAD_TIMEOUT": 60,
        "DOWNLOAD_DELAY": 0.5, "CONCURRENT_REQUESTS": 2, "COOKIES_ENABLED": False,
        "ITEM_PIPELINES": {"stocks_crawler.pipelines.MysqlTwistedPipeline": 302},
        **mysql_settings()
    }

    def __init__(self, mode="full", lookback_days=14, start_date=None, end_date=None,
                 series_ids=None, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.mode = (mode or "full").lower()
        if self.mode not in ("full", "incremental"):
            raise ValueError("mode must be full or incremental")
        today = date.today()
        if self.mode == "incremental" and not start_date:
            self.start_date = (today - timedelta(days=int(lookback_days))).isoformat()
        else:
            self.start_date = start_date
        self.end_date = end_date or today.isoformat()
        requested = tuple(x.strip().upper() for x in (series_ids or ",".join(self.series)).split(",") if x.strip())
        unknown = set(requested) - set(self.series)
        if unknown:
            raise ValueError("unsupported Cboe series: %s" % ",".join(sorted(unknown)))
        self.requested = requested

    def start_requests(self):
        self.logger.info("Cboe volatility mode=%s dates=%s..%s series=%s", self.mode, self.start_date, self.end_date, ",".join(self.requested))
        for series_id in self.requested:
            yield scrapy.Request(self.base_url % series_id, callback=self.parse,
                                 cb_kwargs={"series_id": series_id}, dont_filter=True)

    @staticmethod
    def _decimal(value):
        try:
            return Decimal(str(value).strip())
        except (InvalidOperation, ValueError):
            return None

    def parse(self, response, series_id):
        text = response.text.lstrip("\ufeff")
        rows = csv.DictReader(io.StringIO(text))
        now = datetime.now(timezone.utc).replace(tzinfo=None)
        emitted = 0
        for row in rows:
            raw_date = row.get("DATE") or row.get("Date")
            if not raw_date:
                continue
            trade_date = datetime.strptime(raw_date.strip(), "%m/%d/%Y").date().isoformat()
            if self.start_date and trade_date < self.start_date:
                continue
            if self.end_date and trade_date > self.end_date:
                continue
            if series_id == "VIX":
                values = {
                    "vix_open": self._decimal(row.get("OPEN")),
                    "vix_high": self._decimal(row.get("HIGH")),
                    "vix_low": self._decimal(row.get("LOW")),
                    "vix_close": self._decimal(row.get("CLOSE")),
                }
            else:
                raw = row.get(series_id) or row.get("CLOSE") or row.get("Close")
                values = {series_id.lower(): self._decimal(raw)}
            if not any(value is not None for value in values.values()):
                continue
            emitted += 1
            yield {"trade_date": trade_date, "series_id": series_id,
                   "_business": {"processor": "cboe_volatility", "payload": {
                       "trade_date": trade_date, "values": values, "source_updated_at": now,
                   }}}
        self.logger.info("Cboe series=%s emitted=%s", series_id, emitted)
