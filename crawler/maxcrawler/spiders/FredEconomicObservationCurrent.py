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


class FredEconomicObservationCurrentSpider(scrapy.Spider):
    """Synchronize latest FRED values into economic_observation_current only."""

    name = "fred_economic_observation_current"
    page_size = 100000
    custom_settings = {
        "RETRY_ENABLED": True,
        "RETRY_TIMES": 5,
        "DOWNLOAD_TIMEOUT": 30,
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
                 lookback_days=90, observation_start=None, observation_end=None,
                 *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.api_key = require_api_key(api_key)
        self.mode = normalize_crawl_mode(mode)
        self.series_ids = parse_series_ids(series_ids)
        self.observation_start, self.observation_end = resolve_date_window(
            self.mode, observation_start, observation_end,
            full_start="1900-01-01", full_end=None,
            lookback_days=int(lookback_days),
        )

    def start_requests(self):
        self.logger.info(
            "FRED current crawl mode=%s observation_start=%s observation_end=%s",
            self.mode, self.observation_start, self.observation_end,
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
                sort_order="asc", limit=self.page_size, offset=offset,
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
                "_sql": {
                    "sql": """
                        INSERT INTO economic_observation_current (
                            series_id, observation_date, value, value_text, is_missing,
                            latest_realtime_start, latest_realtime_end, retrieved_at
                        ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
                        ON DUPLICATE KEY UPDATE
                            value = VALUES(value),
                            value_text = VALUES(value_text),
                            is_missing = VALUES(is_missing),
                            latest_realtime_start = VALUES(latest_realtime_start),
                            latest_realtime_end = VALUES(latest_realtime_end),
                            retrieved_at = VALUES(retrieved_at)
                    """,
                    "params": (
                        series_id, row["date"], decimal_value(raw_value), raw_value,
                        is_missing, row.get("realtime_start"), row.get("realtime_end"),
                        retrieved_at,
                    ),
                },
            }

        count = int(payload.get("count") or 0)
        next_offset = offset + len(observations)
        if observations and next_offset < count:
            yield self._request(series_id, next_offset)
