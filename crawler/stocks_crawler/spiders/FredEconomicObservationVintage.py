# -*- coding: utf-8 -*-
"""ALFRED vintage observations required for leakage-free macro backtests."""
from __future__ import unicode_literals

import json
from datetime import datetime, timezone

import scrapy

from stocks_crawler.common.fred import (
    api_url, decimal_value, mysql_settings, normalize_crawl_mode,
    parse_series_ids, require_api_key, resolve_date_window,
    NON_VINTAGE_DAILY_SERIES_IDS,
)


class FredEconomicObservationVintageSpider(scrapy.Spider):
    name = "fred_economic_observation_vintage"
    page_size = 100000
    custom_settings = {
        "RETRY_ENABLED": True, "RETRY_TIMES": 5, "DOWNLOAD_TIMEOUT": 90,
        "RANDOMIZE_DOWNLOAD_DELAY": "True", "DOWNLOAD_DELAY": 1,
        "CONCURRENT_REQUESTS": 1, "COOKIES_ENABLED": False,
        "ITEM_PIPELINES": {"stocks_crawler.pipelines.MysqlTwistedPipeline": 302},
        **mysql_settings()
    }

    def __init__(self, api_key=None, series_ids=None, mode="full", lookback_days=45,
                 observation_start=None, observation_end=None,
                 realtime_start=None, realtime_end=None, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.api_key = require_api_key(api_key)
        self.mode = normalize_crawl_mode(mode)
        requested = tuple(parse_series_ids(series_ids))
        self.skipped_series_ids = tuple(x for x in requested if x in NON_VINTAGE_DAILY_SERIES_IDS)
        self.series_ids = tuple(x for x in requested if x not in NON_VINTAGE_DAILY_SERIES_IDS)
        self.explicit = bool(series_ids)
        self.observation_start = observation_start or "1900-01-01"
        self.observation_end = observation_end
        self.realtime_start, self.realtime_end = resolve_date_window(
            self.mode, realtime_start, realtime_end,
            full_start="1776-07-04", full_end="9999-12-31",
            lookback_days=int(lookback_days),
        )

    def start_requests(self):
        if self.skipped_series_ids:
            level = self.logger.warning if self.explicit else self.logger.info
            level("Skipping daily/non-revision ALFRED series: %s", ",".join(self.skipped_series_ids))
        if not self.series_ids:
            self.logger.warning("No revision-bearing series remain; no requests sent")
            return
        self.logger.info("ALFRED vintage mode=%s observation=%s..%s realtime=%s..%s series=%s",
                         self.mode, self.observation_start, self.observation_end,
                         self.realtime_start, self.realtime_end, len(self.series_ids))
        for series_id in self.series_ids:
            yield self._request(series_id, 0)

    def _request(self, series_id, offset):
        return scrapy.Request(api_url(
            "series/observations", self.api_key, series_id=series_id,
            observation_start=self.observation_start, observation_end=self.observation_end,
            realtime_start=self.realtime_start, realtime_end=self.realtime_end,
            output_type=1, sort_order="asc", limit=self.page_size, offset=offset,
        ), callback=self.parse, cb_kwargs={"series_id": series_id, "offset": offset},
            dont_filter=True)

    def parse(self, response, series_id, offset):
        payload = json.loads(response.text)
        rows = payload.get("observations") or []
        retrieved_at = datetime.now(timezone.utc).replace(tzinfo=None)
        for row in rows:
            raw = row.get("value")
            missing = raw in (None, "", ".")
            yield {
                "series_id": series_id, "observation_date": row["date"],
                "realtime_start": row["realtime_start"],
                "_business": {"processor": "fred_vintage_observation", "payload": {
                    "series_id": series_id, "observation_date": row["date"],
                    "realtime_start": row["realtime_start"], "realtime_end": row["realtime_end"],
                    "value": None if missing else decimal_value(raw), "is_missing": missing,
                    "retrieved_at": retrieved_at,
                }},
            }
        count = int(payload.get("count") or 0)
        next_offset = offset + len(rows)
        if rows and next_offset < count:
            yield self._request(series_id, next_offset)
