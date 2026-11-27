# -*- coding: utf-8 -*-
import scrapy
from stocks_crawler.common.treasury import api_url, date_filter, mysql_settings, null_value, utcnow_text

class TreasuryOperatingCashBalanceSpider(scrapy.Spider):
    name = "treasury_operating_cash_balance"
    endpoint = "v1/accounting/dts/operating_cash_balance"
    custom_settings = {"RETRY_ENABLED": True, "RETRY_TIMES": 5, "DOWNLOAD_TIMEOUT": 45,
        "DOWNLOAD_DELAY": 0.3, "CONCURRENT_REQUESTS": 1, "COOKIES_ENABLED": False,
        "ITEM_PIPELINES": {"stocks_crawler.pipelines.MysqlTwistedPipeline": 302}, **mysql_settings()}
    def __init__(self, filter=None, mode="full", start_date=None, end_date=None,
                 lookback_days=7, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.filter = filter or date_filter(mode, start_date, end_date, lookback_days)
    def start_requests(self): yield scrapy.Request(api_url(self.endpoint, filter_value=self.filter), callback=self.parse, cb_kwargs={"page":1})
    def parse(self,response,page):
        body=response.json(); now=utcnow_text()
        for r in body.get("data",[]):
            if "Treasury General Account" not in str(r.get("account_type") or ""): continue
            yield {"record_date":r["record_date"], "_business":{"processor":"treasury_cash","payload":{
                "record_date":r["record_date"],"close_today_bal":null_value(r.get("close_today_bal")),"crawled_at":now}}}
        pages=int((body.get("meta",{}).get("total-pages") or 1))
        if page<pages: yield scrapy.Request(api_url(self.endpoint,page+1,filter_value=self.filter),callback=self.parse,cb_kwargs={"page":page+1})
