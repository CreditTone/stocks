# -*- coding: utf-8 -*-
import scrapy


class FredEconomicSeriesSpider(scrapy.Spider):
    """Retired: series metadata was only a raw landing table."""
    name = "fred_economic_series"
    custom_settings = {"ITEM_PIPELINES": {}}

    def start_requests(self):
        self.logger.warning("retired spider: FRED metadata is no longer stored; run fred_economic_observation_current")
        return iter(())
