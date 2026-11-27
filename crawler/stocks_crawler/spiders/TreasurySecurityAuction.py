# -*- coding: utf-8 -*-
import hashlib
import scrapy
from stocks_crawler.common.treasury import api_url,date_filter,mysql_settings,null_value,utcnow_text

class TreasurySecurityAuctionSpider(scrapy.Spider):
    name="treasury_security_auction"; endpoint="v1/accounting/od/treasury_securities_auctions_v2"
    custom_settings={"RETRY_ENABLED":True,"RETRY_TIMES":5,"DOWNLOAD_TIMEOUT":60,"DOWNLOAD_DELAY":0.3,"CONCURRENT_REQUESTS":1,"COOKIES_ENABLED":False,"ITEM_PIPELINES":{"stocks_crawler.pipelines.MysqlTwistedPipeline":302},**mysql_settings()}
    def __init__(self,filter=None,mode="full",start_date=None,end_date=None,
                 lookback_days=14,*args,**kwargs):
        super().__init__(*args,**kwargs)
        self.filter=filter or date_filter(mode,start_date,end_date,lookback_days,date_field="record_date")
    def start_requests(self): yield scrapy.Request(api_url(self.endpoint,filter_value=self.filter,sort="-record_date"),callback=self.parse,cb_kwargs={"page":1})
    def parse(self,response,page):
        body=response.json(); now=utcnow_text()
        for r in body.get("data",[]):
            auction_date = r.get("comp_auction_close_date") or r.get("record_date")
            aid=hashlib.sha256("|".join(str(x or "") for x in (auction_date,r.get("cusip"),r.get("security_type"),r.get("security_term"),r.get("reopening"))).encode()).hexdigest()
            fields={
                "offering_amt": null_value(r.get("offering_amt")),
                "bid_to_cover_ratio": null_value(r.get("bid_to_cover_ratio")),
                "total_awarded": null_value(r.get("grand_total_par_awarded")),
                "direct_awarded": null_value(r.get("dir_bid_comp_par_awarded")),
                "indirect_awarded": null_value(r.get("indir_bid_comp_par_awarded")),
                "primary_dealer_awarded": null_value(r.get("prim_deal_comp_par_awarded")),
            }
            fields.update({"auction_id":aid,"auction_date":auction_date,"cusip":r.get("cusip"),"security_type":r.get("security_type"),"security_term":r.get("security_term"),"crawled_at":now})
            yield {"auction_id":aid,"_business":{"processor":"treasury_auction","payload":fields}}
        pages=int((body.get("meta",{}).get("total-pages") or 1))
        if page<pages: yield scrapy.Request(api_url(self.endpoint,page+1,filter_value=self.filter,sort="-record_date"),callback=self.parse,cb_kwargs={"page":page+1})
