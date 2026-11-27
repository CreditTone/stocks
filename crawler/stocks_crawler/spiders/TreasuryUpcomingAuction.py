# -*- coding: utf-8 -*-
import scrapy

class TreasuryUpcomingAuctionSpider(scrapy.Spider):
    """Retired until a dedicated normalized future-supply business table is migrated."""
    name="treasury_upcoming_auction"
    custom_settings={"ITEM_PIPELINES":{}}
    def start_requests(self):
        self.logger.warning("retired spider: no raw upcoming-auction table in direct-business mode")
        return iter(())
