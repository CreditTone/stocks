# -*- coding: utf-8 -*-
import json
import scrapy
from maxcrawler.common.treasury import api_url,date_filter,mysql_settings,normalize_mode,null_value,raw_json,utcnow_text
class TreasuryPublicDebtTransactionSpider(scrapy.Spider):
    name="treasury_public_debt_transaction"; endpoint="v1/accounting/dts/public_debt_transactions"
    custom_settings={"RETRY_ENABLED":True,"RETRY_TIMES":5,"DOWNLOAD_TIMEOUT":45,"DOWNLOAD_DELAY":0.3,"CONCURRENT_REQUESTS":1,"COOKIES_ENABLED":False,"ITEM_PIPELINES":{"maxcrawler.pipelines.MysqlTwistedPipline.MysqlTwistedPipline":302},**mysql_settings()}
    def __init__(self,mode="full",start_date=None,end_date=None,lookback_days=45,*args,**kwargs): super().__init__(*args,**kwargs); self.mode=normalize_mode(mode); self.filter=date_filter(self.mode,start_date,end_date,lookback_days)
    def start_requests(self): yield scrapy.Request(api_url(self.endpoint,filter_value=self.filter),callback=self.parse,cb_kwargs={"page":1})
    def parse(self,response,page):
        p=json.loads(response.text); now=utcnow_text()
        for r in p.get("data",[]):
            yield {"record_date":r["record_date"],"_sql":{"sql":"""INSERT INTO treasury_public_debt_transaction(record_date,src_line_nbr,transaction_type,security_market,security_type,security_type_desc,transaction_today_amt,transaction_mtd_amt,transaction_fytd_amt,raw_payload,crawled_at) VALUES(%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s) ON DUPLICATE KEY UPDATE transaction_today_amt=VALUES(transaction_today_amt),transaction_mtd_amt=VALUES(transaction_mtd_amt),transaction_fytd_amt=VALUES(transaction_fytd_amt),raw_payload=VALUES(raw_payload),crawled_at=VALUES(crawled_at)""","params":(r["record_date"],r.get("src_line_nbr"),r.get("transaction_type"),r.get("security_market"),r.get("security_type"),r.get("security_type_desc"),null_value(r.get("transaction_today_amt")),null_value(r.get("transaction_mtd_amt")),null_value(r.get("transaction_fytd_amt")),raw_json(r),now)}}
        pages=int(p.get("meta",{}).get("total-pages") or 1)
        if page<pages: yield scrapy.Request(api_url(self.endpoint,page+1,filter_value=self.filter),callback=self.parse,cb_kwargs={"page":page+1})
