# -*- coding: utf-8 -*-
"""Shared helpers for U.S. Treasury Fiscal Data API spiders."""
import hashlib
import json
import os
from datetime import date, datetime, timedelta
try:
    from urllib.parse import urlencode
except ImportError:
    from urllib import urlencode

API_BASE = "https://api.fiscaldata.treasury.gov/services/api/fiscal_service"
VALID_MODES = ("full", "incremental")


def mysql_settings():
    return {
        "MYSQL_HOST": os.getenv("FRED_MYSQL_HOST", "127.0.0.1"),
        "MYSQL_DBNAME": os.getenv("FRED_MYSQL_DBNAME", "macro_data"),
        "MYSQL_PORT": int(os.getenv("FRED_MYSQL_PORT", "3306")),
        "MYSQL_USER": os.getenv("FRED_MYSQL_USER", "root"),
        "MYSQL_PASSWORD": os.getenv("FRED_MYSQL_PASSWORD", "123456"),
    }


def normalize_mode(mode):
    value = (mode or "full").strip().lower()
    if value not in VALID_MODES:
        raise ValueError("mode must be full or incremental")
    return value


def date_filter(mode, start_date=None, end_date=None, lookback_days=45):
    if mode == "incremental" and not start_date:
        start_date = (date.today() - timedelta(days=int(lookback_days))).isoformat()
    parts = []
    if start_date:
        parts.append("record_date:gte:%s" % start_date)
    if end_date:
        parts.append("record_date:lte:%s" % end_date)
    return ",".join(parts) if parts else None


def api_url(endpoint, page=1, page_size=1000, filter_value=None, sort="record_date"):
    params = {"page[number]": page, "page[size]": page_size, "sort": sort}
    if filter_value:
        params["filter"] = filter_value
    return "%s/%s?%s" % (API_BASE, endpoint.lstrip("/"), urlencode(params))


def null_value(value):
    return None if value in (None, "", "null", "NULL") else value


def utcnow_text():
    return datetime.utcnow().strftime("%Y-%m-%d %H:%M:%S.%f")


def row_hash(value):
    payload = json.dumps(value, sort_keys=True, ensure_ascii=True, separators=(",", ":"))
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def raw_json(row):
    return json.dumps(row, sort_keys=True, ensure_ascii=False, separators=(",", ":"))
