# -*- coding: utf-8 -*-
"""Shared helpers for SEC EDGAR data.sec.gov spiders."""
from __future__ import unicode_literals

import hashlib
import os
from datetime import date, datetime, timedelta

DATA_BASE = "https://data.sec.gov"
FILES_BASE = "https://www.sec.gov/files"
VALID_MODES = ("full", "incremental")

# Nasdaq-100 constituents published by Nasdaq, data as of 2026-11-02.
# The index can contain multiple share classes for one company; requests are
# always deduplicated by SEC CIK before Companyfacts/Submission crawling.
NASDAQ_100_TICKERS = (
    "ADBE", "AMD", "ABNB", "ALNY", "GOOGL", "GOOG", "AMZN", "AEP", "AMGN",
    "ADI", "AAPL", "AMAT", "APP", "ARM", "ASML", "ALAB", "ADSK", "ADP", "AXON",
    "BKR", "BKNG", "AVGO", "CDNS", "CTAS", "CSCO", "CCEP", "CMCSA", "CEG",
    "CPRT", "CRWV", "COST", "CRWD", "CSX", "DDOG", "DXCM", "FANG", "DASH",
    "EXC", "FAST", "FER", "FTNT", "GEHC", "GILD", "HONA", "HON", "IDXX",
    "INTC", "INTU", "ISRG", "KDP", "KLAC", "LRCX", "LIN", "LITE", "MAR",
    "MRVL", "MELI", "META", "MCHP", "MU", "MSFT", "MRNA", "MDLZ", "MPWR",
    "MNST", "NBIS", "NFLX", "NVDA", "NXPI", "ORLY", "ODFL", "PCAR", "PLTR",
    "PANW", "PAYX", "PYPL", "PDD", "PEP", "QCOM", "REGN", "RKLB", "ROP",
    "ROST", "SNDK", "STX", "SHOP", "SPCX", "SBUX", "MSTR", "SNPS", "TMUS",
    "TTWO", "TER", "TSLA", "TXN", "TRI", "VRTX", "WMT", "WDC", "WDAY", "XEL",
    # Explicit AI-capex monitoring addition; ORCL is required even when it is
    # outside the current Nasdaq-100 constituent snapshot.
    "ORCL",
)


from .macro_mysql import mysql_settings

def require_user_agent(value=None):
    value = (value or os.getenv("SEC_USER_AGENT") or "").strip()
    if not value or "@" not in value:
        raise ValueError(
            "SEC_USER_AGENT is required and must identify the requester, for example "
            "'Stephen Research stephen@example.com'"
        )
    return value


def request_headers(user_agent):
    return {
        "User-Agent": user_agent,
        "Accept-Encoding": "gzip, deflate",
        "Accept": "application/json,text/plain,*/*",
    }


def normalize_mode(mode):
    value = (mode or "full").strip().lower()
    if value not in VALID_MODES:
        raise ValueError("mode must be full or incremental")
    return value


def parse_date(value, name):
    if not value:
        return None
    try:
        datetime.strptime(value, "%Y-%m-%d")
    except ValueError:
        raise ValueError("%s must use YYYY-MM-DD" % name)
    return value


def resolve_date_window(mode, start_date=None, end_date=None, lookback_days=14):
    mode = normalize_mode(mode)
    start_date = parse_date(start_date, "start_date")
    end_date = parse_date(end_date, "end_date")
    if mode == "incremental" and not start_date:
        start_date = (date.today() - timedelta(days=int(lookback_days))).isoformat()
    if mode == "full" and not start_date:
        start_date = "1900-01-01"
    if not end_date:
        end_date = date.today().isoformat()
    if start_date and end_date and start_date > end_date:
        raise ValueError("start_date must not be after end_date")
    return mode, start_date, end_date


def normalize_cik(value):
    text = str(value or "").strip()
    if not text or not text.isdigit():
        raise ValueError("invalid SEC CIK: %r" % value)
    return text.zfill(10)


def parse_values(value):
    if not value:
        return []
    if isinstance(value, (list, tuple)):
        parts = value
    else:
        parts = str(value).replace(";", ",").split(",")
    return [str(part).strip() for part in parts if str(part).strip()]


def select_companies(payload, ciks=None, tickers=None, dedupe_cik=False):
    cik_filter = set(normalize_cik(value) for value in parse_values(ciks))
    ticker_filter = set(value.upper() for value in parse_values(tickers))
    rows = payload.get("data") if isinstance(payload, dict) else None
    if rows is None and isinstance(payload, dict):
        rows = list(payload.values())
    companies = []
    for row in rows or []:
        if isinstance(row, dict):
            cik = normalize_cik(row.get("cik") or row.get("cik_str"))
            name = row.get("name") or row.get("title")
            ticker = row.get("ticker")
            exchange = row.get("exchange")
        else:
            # company_tickers_exchange.json: [cik, name, ticker, exchange]
            cik, name, ticker, exchange = normalize_cik(row[0]), row[1], row[2], row[3]
        ticker = (ticker or "").upper()
        if cik_filter and cik not in cik_filter:
            continue
        if ticker_filter and ticker not in ticker_filter:
            continue
        companies.append({"cik": cik, "name": name, "ticker": ticker, "exchange": exchange})
    if dedupe_cik:
        unique = {}
        for company in companies:
            unique.setdefault(company["cik"], company)
        companies = list(unique.values())
    if (cik_filter or ticker_filter) and not companies:
        raise ValueError("no SEC companies matched ciks/tickers")
    return companies


def company_tickers_url():
    return "%s/company_tickers_exchange.json" % FILES_BASE


def submissions_url(cik):
    return "%s/submissions/CIK%s.json" % (DATA_BASE, normalize_cik(cik))


def submission_file_url(filename):
    return "%s/submissions/%s" % (DATA_BASE, filename)


def companyfacts_url(cik):
    return "%s/api/xbrl/companyfacts/CIK%s.json" % (DATA_BASE, normalize_cik(cik))


def parse_sec_datetime(value):
    if not value:
        return None
    text = str(value).strip()
    if "T" in text:
        return text.replace("T", " ").replace("Z", "")[:19]
    digits = "".join(char for char in text if char.isdigit())
    if len(digits) >= 14:
        return "%s-%s-%s %s:%s:%s" % (
            digits[0:4], digits[4:6], digits[6:8],
            digits[8:10], digits[10:12], digits[12:14],
        )
    return None


def in_date_window(value, start_date=None, end_date=None):
    if not value:
        return not (start_date or end_date)
    text = str(value)[:10]
    return (not start_date or text >= start_date) and (not end_date or text <= end_date)


def sha256(parts):
    text = "|".join("" if part is None else str(part) for part in parts)
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def utcnow_text():
    return datetime.utcnow().strftime("%Y-%m-%d %H:%M:%S.%f")
