# -*- coding: utf-8 -*-
from __future__ import unicode_literals

import json
from collections import OrderedDict
from decimal import Decimal, InvalidOperation

import scrapy

from stocks_crawler.common.sec_edgar import (
    NASDAQ_100_TICKERS, company_tickers_url, companyfacts_url, in_date_window, mysql_settings,
    normalize_cik, request_headers, require_user_agent,
    resolve_date_window, select_companies, utcnow_text,
)


class SecCompanyFactSpider(scrapy.Spider):
    """Collect normalized XBRL observations from SEC companyfacts."""

    name = "sec_company_fact"
    custom_settings = {
        "RETRY_ENABLED": True,
        "RETRY_TIMES": 5,
        "DOWNLOAD_TIMEOUT": 90,
        "RANDOMIZE_DOWNLOAD_DELAY": "True",
        "DOWNLOAD_DELAY": 1,
        "CONCURRENT_REQUESTS": 1,
        "COOKIES_ENABLED": False,

        "ITEM_PIPELINES": {
            "stocks_crawler.pipelines.MysqlTwistedPipeline": 302,
        },
        **mysql_settings()
    }

    def __init__(self, user_agent=None, ciks=None, tickers=None, mode="full",
                 start_date=None, end_date=None, lookback_days=14,
                 forms="10-K,10-Q,8-K,20-F,40-F,6-K", taxonomies=None,
                 tags=None, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.user_agent = require_user_agent(user_agent)
        self.ciks = ciks
        self.tickers = tickers or ",".join(NASDAQ_100_TICKERS)
        self.mode, self.start_date, self.end_date = resolve_date_window(
            mode, start_date, end_date, lookback_days,
        )
        self.forms = self._set(forms, upper=True)
        self.taxonomies = self._set(taxonomies)
        self.tags = self._set(tags)

    @staticmethod
    def _set(value, upper=False):
        result = set(
            part.strip() for part in str(value or "").replace(";", ",").split(",")
            if part.strip()
        )
        return set(part.upper() for part in result) if upper else result

    @property
    def headers(self):
        return request_headers(self.user_agent)

    def start_requests(self):
        self.logger.info(
            "SEC companyfacts mode=%s start=%s end=%s ciks=%s tickers=%s",
            self.mode, self.start_date, self.end_date, self.ciks, self.tickers,
        )
        yield scrapy.Request(
            company_tickers_url(), headers=self.headers,
            callback=self.parse_company_list, dont_filter=True,
        )

    def parse_company_list(self, response):
        companies = select_companies(json.loads(response.text), self.ciks, self.tickers, dedupe_cik=True)
        self.logger.info("SEC companyfacts selected companies=%s", len(companies))
        for company in companies:
            yield scrapy.Request(
                companyfacts_url(company["cik"]), headers=self.headers,
                callback=self.parse_company, cb_kwargs={"company": company},
                dont_filter=True,
            )

    def parse_company(self, response, company):
        payload = json.loads(response.text)
        cik = normalize_cik(payload.get("cik") or company["cik"])
        entity_name = payload.get("entityName") or company["name"]
        now = utcnow_text()
        emitted = 0
        for taxonomy, facts in (payload.get("facts") or {}).items():
            if self.taxonomies and taxonomy not in self.taxonomies:
                continue
            for tag, definition in (facts or {}).items():
                if self.tags and tag not in self.tags:
                    continue
                for unit, observations in (definition.get("units") or {}).items():
                    for observation in observations or []:
                        item = self._item(cik, company.get("ticker"), entity_name, taxonomy, tag, definition,
                                          unit, observation, now)
                        if item:
                            emitted += 1
                            yield item
        self.logger.info("SEC companyfacts cik=%s emitted=%s", cik, emitted)

    def _item(self, cik, ticker, entity_name, taxonomy, tag, definition, unit, row, now):
        filed = row.get("filed")
        accession = row.get("accn")
        form = (row.get("form") or "").upper()
        if not filed or not accession:
            return None
        if not in_date_window(filed, self.start_date, self.end_date):
            return None
        if self.forms and form not in self.forms:
            return None
        value_decimal, value_text = self._value(row.get("val"))
        return {
            "cik": cik, "tag": tag, "end_date": row.get("end"),
            "_business": {"processor": "sec_fact", "payload": {
                "cik": cik, "ticker": ticker, "company_name": entity_name,
                "taxonomy": taxonomy, "tag": tag, "unit": unit,
                "value_decimal": value_decimal, "start_date": row.get("start"),
                "end_date": row.get("end"), "accession_number": accession,
                "fiscal_year": row.get("fy"), "fiscal_period": row.get("fp"),
                "form": form or None, "filed_date": filed, "crawled_at": now,
            }},
        }

    @staticmethod
    def _value(value):
        if value is None:
            return None, None
        try:
            decimal_value = Decimal(str(value))
            integer_digits = len(str(abs(decimal_value)).split(".")[0].replace("-", ""))
            if integer_digits <= 30:
                return str(decimal_value), None
        except (InvalidOperation, ValueError):
            pass
        return None, str(value)
