# -*- coding: utf-8 -*-
import json
from datetime import datetime, timezone

import scrapy

from stocks_crawler.common.fred import (
    api_url,
    mysql_settings,
    normalize_crawl_mode,
    parse_series_ids,
    require_api_key,
    resolve_date_window,
)


class FredEconomicReleaseEventSpider(scrapy.Spider):
    """Synchronize FRED release dates into economic_release_event only."""

    name = "fred_economic_release_event"
    page_size = 1000
    custom_settings = {
        "RETRY_ENABLED": True,
        "RETRY_TIMES": 5,
        "DOWNLOAD_TIMEOUT": 30,
        "RANDOMIZE_DOWNLOAD_DELAY": "True",
        "DOWNLOAD_DELAY": 1,
        "CONCURRENT_REQUESTS": 1,
        "ITEM_PIPELINES": {
            "stocks_crawler.pipelines.MysqlTwistedPipeline": 302,
        },
        "COOKIES_ENABLED": False,
        **mysql_settings(),
    }

    def __init__(self, api_key=None, series_ids=None, mode="full",
                 lookback_days=30, realtime_start=None, realtime_end=None,
                 *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.api_key = require_api_key(api_key)
        self.mode = normalize_crawl_mode(mode)
        self.series_ids = parse_series_ids(series_ids)
        self.realtime_start, self.realtime_end = resolve_date_window(
            self.mode, realtime_start, realtime_end,
            full_start="1776-07-04", full_end="9999-12-31",
            lookback_days=int(lookback_days),
        )
        self.requested_release_ids = set()

    def start_requests(self):
        self.logger.info(
            "FRED release crawl mode=%s realtime_start=%s realtime_end=%s",
            self.mode, self.realtime_start, self.realtime_end,
        )
        for series_id in self.series_ids:
            yield scrapy.Request(
                api_url("series/release", self.api_key, series_id=series_id),
                callback=self.parse_series_release,
                cb_kwargs={"series_id": series_id},
                dont_filter=True,
            )

    def parse_series_release(self, response, series_id):
        payload = json.loads(response.text)
        releases = payload.get("releases") or []
        if not releases:
            self.logger.warning("No FRED release found for series %s", series_id)
            return
        release = releases[0]
        release_id = int(release["id"])
        if release_id in self.requested_release_ids:
            return
        self.requested_release_ids.add(release_id)
        yield self._release_dates_request(release_id, release.get("name") or str(release_id), 0)

    def _release_dates_request(self, release_id, release_name, offset):
        return scrapy.Request(
            api_url(
                "release/dates", self.api_key,
                release_id=release_id,
                realtime_start=self.realtime_start,
                realtime_end=self.realtime_end,
                include_release_dates_with_no_data="true",
                sort_order="asc", limit=self.page_size, offset=offset,
            ),
            callback=self.parse_release_dates,
            cb_kwargs={
                "release_id": release_id,
                "release_name": release_name,
                "offset": offset,
            },
            dont_filter=True,
        )

    def parse_release_dates(self, response, release_id, release_name, offset):
        payload = json.loads(response.text)
        rows = payload.get("release_dates") or []
        retrieved_at = datetime.now(timezone.utc).replace(tzinfo=None)

        for row in rows:
            event_id = __import__("hashlib").sha256((str(release_id) + "|" + row["date"]).encode("utf-8")).hexdigest()
            yield {
                "event_id": event_id,
                "_business": {"processor": "fed_event", "payload": {
                    "event_id": event_id, "event_date": row["date"],
                    "event_time_text": None, "event_type": "data release",
                    "title": release_name, "speaker_name": None,
                    "crawled_at": retrieved_at,
                }},
            }

        count = int(payload.get("count") or 0)
        next_offset = offset + len(rows)
        if rows and next_offset < count:
            yield self._release_dates_request(release_id, release_name, next_offset)
