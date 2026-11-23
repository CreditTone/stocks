# -*- coding: utf-8 -*-
import json
from datetime import datetime, timezone

import scrapy

from maxcrawler.common.fred import (
    api_url,
    decimal_value,
    mysql_settings,
    normalize_crawl_mode,
    parse_series_ids,
    require_api_key,
    resolve_date_window,
)


# These high-frequency market series have more than 2,000 ALFRED vintage
# dates over their full history. FRED rejects one-shot JSON requests for them,
# and their daily observations are already preserved in the current-value table.
NON_VINTAGE_DAILY_SERIES_IDS = frozenset((
    "DFF",
    "DGS2", "DGS5", "DGS10", "DGS30",
    "DFII5", "DFII10", "DFII30",
    "T10Y2Y", "T10Y3M",
    "T5YIE", "T10YIE", "T5YIFR",
))


class FredEconomicObservationVintageSpider(scrapy.Spider):
    """Synchronize ALFRED revision intervals into economic_observation_vintage only."""

    name = "fred_economic_observation_vintage"
    page_size = 100000
    custom_settings = {
        "RETRY_ENABLED": True,
        "RETRY_TIMES": 5,
        "DOWNLOAD_TIMEOUT": 60,
        "RANDOMIZE_DOWNLOAD_DELAY": "True",
        "DOWNLOAD_DELAY": 1,
        "CONCURRENT_REQUESTS": 1,
        "ITEM_PIPELINES": {
            "maxcrawler.pipelines.MysqlTwistedPipline.MysqlTwistedPipline": 302,
        },
        "COOKIES_ENABLED": False,
        **mysql_settings(),
    }

    def __init__(self, api_key=None, series_ids=None, mode="full",
                 lookback_days=30, observation_start=None, observation_end=None,
                 realtime_start=None, realtime_end=None, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.api_key = require_api_key(api_key)
        self.mode = normalize_crawl_mode(mode)
        requested_series_ids = tuple(parse_series_ids(series_ids))
        self.skipped_series_ids = tuple(
            series_id for series_id in requested_series_ids
            if series_id in NON_VINTAGE_DAILY_SERIES_IDS
        )
        self.series_ids = tuple(
            series_id for series_id in requested_series_ids
            if series_id not in NON_VINTAGE_DAILY_SERIES_IDS
        )
        self.has_explicit_series_ids = bool(series_ids)
        self.observation_start = observation_start or "1900-01-01"
        self.observation_end = observation_end
        self.realtime_start, self.realtime_end = resolve_date_window(
            self.mode, realtime_start, realtime_end,
            full_start="1776-07-04", full_end="9999-12-31",
            lookback_days=int(lookback_days),
        )

    def start_requests(self):
        if self.skipped_series_ids:
            message = (
                "Skipping non-vintage daily market series: %s. "
                "FRED JSON allows at most 2000 vintage dates per request; "
                "use economic_observation_current for these series."
                % ",".join(self.skipped_series_ids)
            )
            if self.has_explicit_series_ids:
                self.logger.warning("Explicit series_ids contained unsupported IDs. %s", message)
            else:
                self.logger.info(message)

        if not self.series_ids:
            self.logger.warning(
                "No supported vintage series remain after filtering; no requests will be sent."
            )
            return

        self.logger.info(
            "FRED vintage crawl mode=%s observation=%s..%s realtime=%s..%s",
            self.mode, self.observation_start, self.observation_end,
            self.realtime_start, self.realtime_end,
        )
        for series_id in self.series_ids:
            yield self._request(series_id, 0)

    def _request(self, series_id, offset):
        return scrapy.Request(
            api_url(
                "series/observations", self.api_key,
                series_id=series_id,
                observation_start=self.observation_start,
                observation_end=self.observation_end,
                realtime_start=self.realtime_start,
                realtime_end=self.realtime_end,
                output_type=1, sort_order="asc", limit=self.page_size, offset=offset,
            ),
            callback=self.parse,
            cb_kwargs={"series_id": series_id, "offset": offset},
            dont_filter=True,
        )

    def parse(self, response, series_id, offset):
        payload = json.loads(response.text)
        observations = payload.get("observations") or []
        retrieved_at = datetime.now(timezone.utc).replace(tzinfo=None)

        for row in observations:
            raw_value = row.get("value")
            is_missing = raw_value in (None, "", ".")
            yield {
                "series_id": series_id,
                "observation_date": row["date"],
                "realtime_start": row["realtime_start"],
                "_sql": {
                    "sql": """
                        INSERT INTO economic_observation_vintage (
                            series_id, observation_date, realtime_start, realtime_end,
                            value, value_text, is_missing, retrieved_at
                        ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
                        ON DUPLICATE KEY UPDATE
                            realtime_end = VALUES(realtime_end),
                            value = VALUES(value),
                            value_text = VALUES(value_text),
                            is_missing = VALUES(is_missing),
                            retrieved_at = VALUES(retrieved_at)
                    """,
                    "params": (
                        series_id, row["date"], row["realtime_start"],
                        row["realtime_end"], decimal_value(raw_value), raw_value,
                        is_missing, retrieved_at,
                    ),
                },
            }

        count = int(payload.get("count") or 0)
        next_offset = offset + len(observations)
        if observations and next_offset < count:
            yield self._request(series_id, next_offset)
