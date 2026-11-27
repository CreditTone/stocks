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


from .macro_mysql import mysql_settings

def normalize_mode(mode):
    value = (mode or "full").strip().lower()
    if value not in VALID_MODES:
        raise ValueError("mode must be full or incremental")
    return value


def resolve_date_window(mode, start_date=None, end_date=None, lookback_days=45):
    mode = normalize_mode(mode)
    if mode == "incremental" and not start_date:
        start_date = (date.today() - timedelta(days=int(lookback_days))).isoformat()
    if mode == "full" and not start_date:
        start_date = "1900-01-01"
    return start_date, end_date or date.today().isoformat()


def date_filter(mode, start_date=None, end_date=None, lookback_days=45,
                date_field="record_date"):
    start_date, end_date = resolve_date_window(
        mode, start_date, end_date, lookback_days
    )
    parts = []
    if start_date:
        parts.append("%s:gte:%s" % (date_field, start_date))
    if end_date:
        parts.append("%s:lte:%s" % (date_field, end_date))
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
