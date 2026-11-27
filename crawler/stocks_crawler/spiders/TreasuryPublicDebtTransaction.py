# -*- coding: utf-8 -*-
from collections import OrderedDict
from decimal import Decimal

import scrapy

from stocks_crawler.common.treasury import api_url, date_filter, mysql_settings, null_value, utcnow_text


class TreasuryPublicDebtTransactionSpider(scrapy.Spider):
    name = "treasury_public_debt_transaction"
    endpoint = "v1/accounting/dts/public_debt_transactions"
    custom_settings = {
        "RETRY_ENABLED": True, "RETRY_TIMES": 5, "DOWNLOAD_TIMEOUT": 45,
        "DOWNLOAD_DELAY": 0.3, "CONCURRENT_REQUESTS": 1, "COOKIES_ENABLED": False,
        "ITEM_PIPELINES": {"stocks_crawler.pipelines.MysqlTwistedPipeline": 302},
        **mysql_settings()
    }

    def __init__(self, filter=None, mode="full", start_date=None, end_date=None,
                 lookback_days=7, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.filter = filter or date_filter(mode, start_date, end_date, lookback_days)
        self.daily = OrderedDict()

    def start_requests(self):
        yield scrapy.Request(api_url(self.endpoint, filter_value=self.filter), callback=self.parse, cb_kwargs={"page": 1})

    @staticmethod
    def _amount(value):
        value = null_value(value)
        return Decimal(str(value)) if value is not None else Decimal("0")

    def _collect(self, row):
        if str(row.get("security_market") or "").strip().lower() != "marketable":
            return
        record_date = row.get("record_date")
        if not record_date:
            return
        values = self.daily.setdefault(record_date, {
            "marketable_debt_issuance": Decimal("0"),
            "marketable_debt_redemption": Decimal("0"),
            "bill_issuance": Decimal("0"), "bill_redemption": Decimal("0"),
            "note_issuance": Decimal("0"), "note_redemption": Decimal("0"),
            "bond_issuance": Decimal("0"), "bond_redemption": Decimal("0"),
        })
        transaction = str(row.get("transaction_type") or "").strip().lower()
        security = str(row.get("security_type") or "").strip().lower()
        amount = self._amount(row.get("transaction_today_amt"))
        side = "issuance" if "issue" in transaction else "redemption" if "redemption" in transaction else None
        if side is None:
            return
        values["marketable_debt_" + side] += amount
        bucket = "bill" if "bill" in security else "note" if "note" in security else "bond" if "bond" in security else None
        if bucket:
            values[bucket + "_" + side] += amount

    def parse(self, response, page):
        body = response.json()
        for row in body.get("data", []):
            self._collect(row)
        pages = int((body.get("meta", {}).get("total-pages") or 1))
        if page < pages:
            yield scrapy.Request(api_url(self.endpoint, page + 1, filter_value=self.filter), callback=self.parse, cb_kwargs={"page": page + 1})
            return
        now = utcnow_text()
        for record_date, values in self.daily.items():
            payload = dict(values)
            payload.update({"record_date": record_date, "crawled_at": now})
            yield {"record_date": record_date, "_business": {"processor": "treasury_debt", "payload": payload}}
