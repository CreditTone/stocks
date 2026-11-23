# -*- coding: utf-8 -*-
import json
import scrapy
from maxcrawler.common.treasury import api_url,date_filter,mysql_settings,normalize_mode,null_value,raw_json,row_hash,utcnow_text
class TreasurySecurityAuctionSpider(scrapy.Spider):
    name="treasury_security_auction"; endpoint="v1/accounting/od/treasury_securities_auctions_v2"
    custom_settings={"RETRY_ENABLED":True,"RETRY_TIMES":5,"DOWNLOAD_TIMEOUT":60,"DOWNLOAD_DELAY":0.3,"CONCURRENT_REQUESTS":1,"COOKIES_ENABLED":False,"ITEM_PIPELINES":{"maxcrawler.pipelines.MysqlTwistedPipline.MysqlTwistedPipline":302},**mysql_settings()}
    def __init__(self,mode="full",start_date=None,end_date=None,lookback_days=120,*args,**kwargs): super().__init__(*args,**kwargs); self.mode=normalize_mode(mode); self.filter=date_filter(self.mode,start_date,end_date,lookback_days)
    def start_requests(self): yield scrapy.Request(api_url(self.endpoint,filter_value=self.filter),callback=self.parse,cb_kwargs={"page":1})
    def parse(self,response,page):
        p=json.loads(response.text); now=utcnow_text()
        for r in p.get("data",[]):
            aid=row_hash([r.get("cusip"),r.get("record_date"),r.get("comp_auction_close_date")])
            params=(aid,r.get("record_date"),r.get("cusip"),r.get("security_type"),r.get("security_desc"),r.get("security_term"),r.get("reopening"),r.get("announcemt_date"),r.get("comp_auction_close_date"),r.get("issue_date"),r.get("maturity_date"),null_value(r.get("offering_amt")),null_value(r.get("bid_to_cover_ratio")),null_value(r.get("high_rate")),null_value(r.get("high_yield")),null_value(r.get("investment_rate")),null_value(r.get("int_rate")),null_value(r.get("grand_total_par_awarded")),null_value(r.get("grand_total_par_recog")),null_value(r.get("dir_bid_comp_par_awarded")),null_value(r.get("indir_bid_comp_par_awarded")),null_value(r.get("prim_deal_comp_par_awarded")),null_value(r.get("soma_noncomp_par_awarded")),raw_json(r),now)
            yield {"auction_id":aid,"_sql":{"sql":"""INSERT INTO treasury_security_auction(auction_id,record_date,cusip,security_type,security_desc,security_term,reopening,announcement_date,auction_date,issue_date,maturity_date,offering_amt,bid_to_cover_ratio,high_rate,high_yield,investment_rate,int_rate,total_awarded,total_tendered,direct_awarded,indirect_awarded,primary_dealer_awarded,soma_awarded,raw_payload,crawled_at) VALUES(%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s) ON DUPLICATE KEY UPDATE bid_to_cover_ratio=VALUES(bid_to_cover_ratio),high_rate=VALUES(high_rate),high_yield=VALUES(high_yield),investment_rate=VALUES(investment_rate),int_rate=VALUES(int_rate),total_awarded=VALUES(total_awarded),total_tendered=VALUES(total_tendered),direct_awarded=VALUES(direct_awarded),indirect_awarded=VALUES(indirect_awarded),primary_dealer_awarded=VALUES(primary_dealer_awarded),soma_awarded=VALUES(soma_awarded),raw_payload=VALUES(raw_payload),crawled_at=VALUES(crawled_at)""","params":params}}
        pages=int(p.get("meta",{}).get("total-pages") or 1)
        if page<pages: yield scrapy.Request(api_url(self.endpoint,page+1,filter_value=self.filter),callback=self.parse,cb_kwargs={"page":page+1})
