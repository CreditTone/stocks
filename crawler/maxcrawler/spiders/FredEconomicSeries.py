# -*- coding: utf-8 -*-
import json

import scrapy

from maxcrawler.common.fred import (
    CATEGORY_BY_SERIES,
    TITLE_ZH_BY_SERIES,
    UPDATE_FREQUENCY,
    api_url,
    mysql_settings,
    normalize_crawl_mode,
    parse_fred_datetime,
    parse_series_ids,
    require_api_key,
)


class FredEconomicSeriesSpider(scrapy.Spider):
    """Synchronize FRED series metadata into economic_series only."""

    name = "fred_economic_series"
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

    def __init__(self, api_key=None, series_ids=None, mode="full", *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.api_key = require_api_key(api_key)
        self.mode = normalize_crawl_mode(mode)
        self.series_ids = parse_series_ids(series_ids)

    def start_requests(self):
        self.logger.info("FRED series crawl mode=%s series_count=%s",
                         self.mode, len(self.series_ids))
        for series_id in self.series_ids:
            yield scrapy.Request(
                api_url("series", self.api_key, series_id=series_id),
                callback=self.parse,
                cb_kwargs={"expected_series_id": series_id},
                dont_filter=True,
            )

    def parse(self, response, expected_series_id):
        payload = json.loads(response.text)
        rows = payload.get("seriess") or []
        if not rows:
            self.logger.error("FRED series metadata missing: %s", expected_series_id)
            return

        row = rows[0]
        series_id = row["id"]
        frequency_short = row.get("frequency_short") or "IRREG"
        yield {
            "series_id": series_id,
            "_sql": {
                "sql": """
                    INSERT INTO economic_series (
                        series_id, source_id, category_id, title, title_zh,
                        frequency_code, frequency_name, units, units_short,
                        seasonal_adjustment, seasonal_adjustment_short,
                        observation_start, observation_end, fred_last_updated_at,
                        notes, is_active, expected_update_frequency
                    )
                    SELECT %s, ds.source_id, ec.category_id, %s, %s,
                           %s, %s, %s, %s, %s, %s, %s, %s, %s, %s,
                           TRUE, %s
                    FROM data_source ds
                    LEFT JOIN economic_category ec ON ec.category_code = %s
                    WHERE ds.source_code = 'FRED'
                    ON DUPLICATE KEY UPDATE
                        category_id = VALUES(category_id),
                        title = VALUES(title),
                        title_zh = VALUES(title_zh),
                        frequency_code = VALUES(frequency_code),
                        frequency_name = VALUES(frequency_name),
                        units = VALUES(units),
                        units_short = VALUES(units_short),
                        seasonal_adjustment = VALUES(seasonal_adjustment),
                        seasonal_adjustment_short = VALUES(seasonal_adjustment_short),
                        observation_start = VALUES(observation_start),
                        observation_end = VALUES(observation_end),
                        fred_last_updated_at = VALUES(fred_last_updated_at),
                        notes = VALUES(notes),
                        is_active = TRUE,
                        expected_update_frequency = VALUES(expected_update_frequency)
                """,
                "params": (
                    series_id, row.get("title") or series_id,
                    TITLE_ZH_BY_SERIES.get(series_id), frequency_short,
                    row.get("frequency"), row.get("units") or "Unknown",
                    row.get("units_short"), row.get("seasonal_adjustment"),
                    row.get("seasonal_adjustment_short"), row.get("observation_start"),
                    row.get("observation_end"), parse_fred_datetime(row.get("last_updated")),
                    row.get("notes"), UPDATE_FREQUENCY.get(frequency_short, "irregular"),
                    CATEGORY_BY_SERIES.get(series_id),
                ),
            },
        }
