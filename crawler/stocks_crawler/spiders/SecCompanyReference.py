# -*- coding: utf-8 -*-
import scrapy


class SecCompanyReferenceSpider(scrapy.Spider):
    """Retired: company/industry reference is maintained as a curated business seed."""
    name = "sec_company_reference"
    custom_settings = {"ITEM_PIPELINES": {}}

    def start_requests(self):
        self.logger.warning("retired spider: use database/seeds/005_sec_company_industry_reference.sql")
        return iter(())
