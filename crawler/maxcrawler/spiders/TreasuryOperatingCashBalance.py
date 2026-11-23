# -*- coding: utf-8 -*-
import json
import scrapy
from maxcrawler.common.treasury import api_url, date_filter, mysql_settings, normalize_mode, null_value, raw_json, utcnow_text

class TreasuryOperatingCashBalanceSpider(scrapy.Spider):
    name = "treasury_operating_cash_balance"
    endpoint = "v1/accounting/dts/operating_cash_balance"
    custom_settings = {"RETRY_ENABLED": True, "RETRY_TIMES": 5, "DOWNLOAD_TIMEOUT": 45, "DOWNLOAD_DELAY": 0.3, "CONCURRENT_REQUESTS": 1, "COOKIES_ENABLED": False, "ITEM_PIPELINES": {"maxcrawler.pipelines.MysqlTwistedPipline.MysqlTwistedPipline": 302}, **mysql_settings()}
    def __init__(self, mode="full", start_date=None, end_date=None, lookback_days=45, *args, **kwargs):
        super().__init__(*args, **kwargs); self.mode=normalize_mode(mode); self.filter=date_filter(self.mode,start_date,end_date,lookback_days)
    def start_requests(self):
        yield scrapy.Request(api_url(self.endpoint, filter_value=self.filter), callback=self.parse, cb_kwargs={"page":1})
    def parse(self,response,page):
        payload=json.loads(response.text); now=utcnow_text()
        for r in payload.get("data",[]):
            yield {"record_date":r["record_date"], "_sql":{"sql":"""INSERT INTO treasury_operating_cash_balance(record_date,account_type,src_line_nbr,close_today_bal,open_today_bal,open_month_bal,open_fiscal_year_bal,sub_table_name,raw_payload,crawled_at) VALUES(%s,%s,%s,%s,%s,%s,%s,%s,%s,%s) ON DUPLICATE KEY UPDATE close_today_bal=VALUES(close_today_bal),open_today_bal=VALUES(open_today_bal),open_month_bal=VALUES(open_month_bal),open_fiscal_year_bal=VALUES(open_fiscal_year_bal),sub_table_name=VALUES(sub_table_name),raw_payload=VALUES(raw_payload),crawled_at=VALUES(crawled_at)""","params":(r["record_date"],r.get("account_type"),r.get("src_line_nbr"),null_value(r.get("close_today_bal")),null_value(r.get("open_today_bal")),null_value(r.get("open_month_bal")),null_value(r.get("open_fiscal_year_bal")),r.get("sub_table_name"),raw_json(r),now)}}
        pages=int(payload.get("meta",{}).get("total-pages") or 1)
        if page<pages: yield scrapy.Request(api_url(self.endpoint,page+1,filter_value=self.filter),callback=self.parse,cb_kwargs={"page":page+1})
