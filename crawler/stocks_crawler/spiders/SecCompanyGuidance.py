# -*- coding: utf-8 -*-
"""Extract auditable guidance excerpts from selected SEC company filings."""
from __future__ import unicode_literals

import re
from html.parser import HTMLParser

import scrapy

from stocks_crawler.common.macro_mysql import mysql_settings
from stocks_crawler.common.sec_edgar import (
    company_tickers_url, in_date_window, request_headers, require_user_agent,
    resolve_date_window, select_companies, sha256, submissions_url, utcnow_text,
)


DEFAULT_TICKERS = ("MSFT", "GOOGL", "AMZN", "META", "NVDA", "AVGO", "ORCL", "AMD")
ALLOWED_FORMS = ("8-K", "10-Q", "10-K")

TOPICS = {
    "capital_expenditure": (
        "capital expenditure", "capital expenditures", "capital spending", "capex",
    ),
    "data_center": (
        "data center", "data centers", "datacenter", "cloud infrastructure",
    ),
    "ai_demand": (
        "artificial intelligence", "generative ai", "ai demand", "ai infrastructure",
    ),
    "revenue_guidance": (
        "revenue outlook", "revenue guidance", "expect revenue", "expected revenue",
        "revenue growth", "financial outlook",
    ),
    "margin_guidance": (
        "gross margin", "operating margin", "margin outlook",
    ),
    "free_cash_flow": (
        "free cash flow", "operating cash flow", "cash from operations",
    ),
    "inventory": (
        "inventory", "inventories", "supply constraint", "lead time",
    ),
    "orders_backlog": (
        "backlog", "bookings", "remaining performance obligation", "remaining performance obligations",
    ),
}

RAISED = ("raise guidance", "raised guidance", "raising guidance", "increased outlook", "above prior guidance")
LOWERED = ("lower guidance", "lowered guidance", "lowering guidance", "reduced outlook", "cut guidance", "below prior outlook")
POSITIVE = ("strong demand", "robust demand", "accelerating", "accelerate", "higher demand", "growth")
NEGATIVE = ("weak demand", "soft demand", "slowing", "slowdown", "decline", "pressure", "deterioration")


class _TextExtractor(HTMLParser):
    BLOCK_TAGS = frozenset((
        "p", "div", "br", "li", "tr", "td", "th", "h1", "h2", "h3", "h4", "h5", "h6",
    ))
    SKIP_TAGS = frozenset(("script", "style", "noscript", "svg"))

    def __init__(self):
        HTMLParser.__init__(self)
        self.parts = []
        self.skip_depth = 0

    def handle_starttag(self, tag, attrs):
        tag = tag.lower()
        if tag in self.SKIP_TAGS:
            self.skip_depth += 1
        elif not self.skip_depth and tag in self.BLOCK_TAGS:
            self.parts.append("\n")

    def handle_endtag(self, tag):
        tag = tag.lower()
        if tag in self.SKIP_TAGS and self.skip_depth:
            self.skip_depth -= 1
        elif not self.skip_depth and tag in self.BLOCK_TAGS:
            self.parts.append("\n")

    def handle_data(self, data):
        if not self.skip_depth:
            self.parts.append(data)

    def text(self):
        value = "".join(self.parts).replace("\xa0", " ")
        lines = [re.sub(r"\s+", " ", line).strip() for line in value.splitlines()]
        return "\n".join(line for line in lines if line)


class SecCompanyGuidanceSpider(scrapy.Spider):
    """SEC filing excerpts relevant to AI capex, demand, margins and guidance."""

    name = "sec_company_guidance"
    custom_settings = {
        "RETRY_ENABLED": True, "RETRY_TIMES": 5, "DOWNLOAD_TIMEOUT": 90,
        "DOWNLOAD_DELAY": 0.35, "CONCURRENT_REQUESTS": 1, "CONCURRENT_REQUESTS_PER_DOMAIN": 1,
        "COOKIES_ENABLED": False,
        "ITEM_PIPELINES": {"stocks_crawler.pipelines.MysqlTwistedPipeline": 302},
        **mysql_settings()
    }

    def __init__(self, mode="incremental", lookback_days=45, start_date=None, end_date=None,
                 tickers=None, ciks=None, forms=None, max_excerpts_per_topic=3,
                 user_agent=None, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.mode, self.start_date, self.end_date = resolve_date_window(
            mode, start_date, end_date, lookback_days
        )
        self.tickers = tickers or ",".join(DEFAULT_TICKERS)
        self.ciks = ciks
        self.forms = set(x.strip().upper() for x in (forms or ",".join(ALLOWED_FORMS)).split(",") if x.strip())
        unknown = self.forms - set(ALLOWED_FORMS)
        if unknown:
            raise ValueError("unsupported SEC forms: %s" % ",".join(sorted(unknown)))
        self.max_excerpts_per_topic = max(1, int(max_excerpts_per_topic))
        self.user_agent = require_user_agent(user_agent)
        self.headers = request_headers(self.user_agent)

    def start_requests(self):
        self.logger.info(
            "SEC guidance mode=%s dates=%s..%s tickers=%s forms=%s",
            self.mode, self.start_date, self.end_date, self.tickers, ",".join(sorted(self.forms)),
        )
        yield scrapy.Request(company_tickers_url(), headers=self.headers, callback=self.parse_companies)

    def parse_companies(self, response):
        companies = select_companies(response.json(), ciks=self.ciks, tickers=self.tickers, dedupe_cik=True)
        for company in companies:
            yield scrapy.Request(
                submissions_url(company["cik"]), headers=self.headers,
                callback=self.parse_submissions, cb_kwargs={"company": company},
            )

    def parse_submissions(self, response, company):
        payload = response.json()
        recent = (payload.get("filings") or {}).get("recent") or {}
        for request in self._filing_requests(recent, company):
            yield request
        # Full mode follows SEC's split historical submission files. Incremental
        # mode intentionally avoids them because its date window is recent.
        if self.mode == "full":
            for row in (payload.get("filings") or {}).get("files") or []:
                filename = row.get("name")
                if filename:
                    url = "https://data.sec.gov/submissions/%s" % filename
                    yield scrapy.Request(url, headers=self.headers, callback=self.parse_submission_file,
                                         cb_kwargs={"company": company})

    def parse_submission_file(self, response, company):
        for request in self._filing_requests(response.json(), company):
            yield request

    def _filing_requests(self, recent, company):
        keys = ("accessionNumber", "filingDate", "form", "primaryDocument")
        values = [recent.get(key) or [] for key in keys]
        count = min([len(value) for value in values] or [0])
        for index in range(count):
            accession, filing_date, form, document = [value[index] for value in values]
            form = str(form or "").upper()
            if form not in self.forms or not document or not in_date_window(filing_date, self.start_date, self.end_date):
                continue
            accession_path = str(accession).replace("-", "")
            cik_path = str(int(company["cik"]))
            url = "https://www.sec.gov/Archives/edgar/data/%s/%s/%s" % (
                cik_path, accession_path, document,
            )
            meta = {
                "company": company, "filing_date": filing_date, "form": form,
                "accession_number": accession, "document_name": document,
            }
            yield scrapy.Request(url, headers=self.headers, callback=self.parse_filing,
                                 cb_kwargs=meta, dont_filter=True)

    @staticmethod
    def html_to_text(html):
        parser = _TextExtractor()
        parser.feed(html)
        parser.close()
        return parser.text()

    @staticmethod
    def classify_direction(excerpt):
        text = excerpt.lower()
        if any(term in text for term in RAISED):
            return "raised", 0.85
        if any(term in text for term in LOWERED):
            return "lowered", 0.85
        positive = any(term in text for term in POSITIVE)
        negative = any(term in text for term in NEGATIVE)
        if positive and negative:
            return "mixed", 0.60
        if positive:
            return "positive", 0.65
        if negative:
            return "negative", 0.65
        return "neutral", 0.45

    def extract_excerpts(self, text):
        paragraphs = [p.strip() for p in text.split("\n") if len(p.strip()) >= 30]
        emitted = set()
        for topic, terms in TOPICS.items():
            topic_count = 0
            for index, paragraph in enumerate(paragraphs):
                lowered = paragraph.lower()
                if not any(term in lowered for term in terms):
                    continue
                context = " ".join(paragraphs[max(0, index - 1):min(len(paragraphs), index + 2)])
                context = re.sub(r"\s+", " ", context).strip()
                if len(context) > 1800:
                    context = context[:1800].rsplit(" ", 1)[0] + "…"
                fingerprint = (topic, context.lower())
                if fingerprint in emitted:
                    continue
                emitted.add(fingerprint)
                direction, confidence = self.classify_direction(context)
                yield topic, direction, confidence, context
                topic_count += 1
                if topic_count >= self.max_excerpts_per_topic:
                    break

    def parse_filing(self, response, company, filing_date, form, accession_number, document_name):
        text = self.html_to_text(response.text)
        now = utcnow_text()
        count = 0
        for topic, direction, confidence, excerpt in self.extract_excerpts(text):
            count += 1
            payload = {
                "guidance_id": sha256((company["cik"], accession_number, topic, excerpt.lower())),
                "cik": company["cik"], "ticker": company["ticker"],
                "company_name": company["name"], "filing_date": filing_date,
                "form": form, "accession_number": accession_number,
                "document_name": document_name, "topic": topic, "direction": direction,
                "excerpt": excerpt, "source_url": response.url,
                "extraction_method": "keyword_context_v1", "confidence": confidence,
                "source_updated_at": now,
            }
            yield {"guidance_id": payload["guidance_id"], "ticker": company["ticker"],
                   "_business": {"processor": "sec_guidance", "payload": payload}}
        self.logger.info("SEC guidance ticker=%s accession=%s excerpts=%s", company["ticker"], accession_number, count)
