# -*- coding: utf-8 -*-
import scrapy


class SecCompanySubmissionSpider(scrapy.Spider):
    """Retired: filing submission payloads were only raw archival data."""
    name = "sec_company_submission"
    custom_settings = {"ITEM_PIPELINES": {}}

    def start_requests(self):
        self.logger.warning("retired spider: use sec_company_fact for standardized financial metrics")
        return iter(())
