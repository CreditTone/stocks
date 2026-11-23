# -*- coding: utf-8 -*-
import json
import scrapy
from maxcrawler.common.treasury import api_url,mysql_settings,normalize_mode,null_value,raw_json,row_hash,utcnow_text
class TreasuryUpcomingAuctionSpider(scrapy.Spider):
    name="treasury_upcoming_auction"; endpoint="v1/accounting/od/upcoming_auctions_v2"
    custom_settings={"RETRY_ENABLED":True,"RETRY_TIMES":5,"DOWNLOAD_TIMEOUT":45,"DOWNLOAD_DELAY":0.3,"CONCURRENT_REQUESTS":1,"COOKIES_ENABLED":False,"ITEM_PIPELINES":{"maxcrawler.pipelines.MysqlTwistedPipline.MysqlTwistedPipline":302},**mysql_settings()}
    def __init__(self,mode="full",*args,**kwargs): super().__init__(*args,**kwargs); self.mode=normalize_mode(mode)
    def start_requests(self): yield scrapy.Request(api_url(self.endpoint,sort="comp_auction_close_date"),callback=self.parse,cb_kwargs={"page":1})
    def parse(self,response,page):
        p=json.loads(response.text); now=utcnow_text()
        for r in p.get("data",[]):
            uid=row_hash([r.get("cusip"),r.get("comp_auction_close_date"),r.get("issue_date")])
            yield {"upcoming_auction_id":uid,"_sql":{"sql":"""INSERT INTO treasury_upcoming_auction(upcoming_auction_id,record_date,cusip,security_type,security_term,reopening,offering_amt,announcement_date,auction_date,issue_date,raw_payload,crawled_at) VALUES(%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s) ON DUPLICATE KEY UPDATE offering_amt=VALUES(offering_amt),reopening=VALUES(reopening),raw_payload=VALUES(raw_payload),crawled_at=VALUES(crawled_at)""","params":(uid,r.get("record_date"),r.get("cusip"),r.get("security_type"),r.get("security_term"),r.get("reopening"),null_value(r.get("offering_amt")),r.get("announcemt_date"),r.get("comp_auction_close_date"),r.get("issue_date"),raw_json(r),now)}}
        pages=int(p.get("meta",{}).get("total-pages") or 1)
        if page<pages: yield scrapy.Request(api_url(self.endpoint,page+1,sort="comp_auction_close_date"),callback=self.parse,cb_kwargs={"page":page+1})
