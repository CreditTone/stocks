# -*- coding: utf-8 -*-
from __future__ import unicode_literals
from datetime import date, datetime, timedelta
try:
    from urllib.parse import quote, urlencode
except ImportError:
    from urllib import quote, urlencode

# Alpaca is the primary source for US-listed stocks/ETFs and BTC. Twelve Data
# only supplies the markets Alpaca does not cover (FX and spot commodities).
ALPACA_STOCK_ASSETS = [
    ('UST_2Y','SHY'),('UST_5Y','IEI'),('UST_10Y','IEF'),('UST_BOND','TLT'),('UST_ULTRA_BOND','EDV'),
    ('SOFR_1M','BIL'),('SOFR_3M','SOFR'),
    ('DXY','UUP'),('SP500','SPY'),('NASDAQ100','QQQ'),('DOW','DIA'),('RUSSELL2000','IWM'),
    ('EURO_STOXX50','FEZ'),('DAX','EWG'),('FTSE100','EWU'),('NIKKEI225','EWJ'),('HANG_SENG','EWH'),
    ('CSI300','ASHR'),('NIFTY50','INDA'),('VIX','VIXY'),('NATURAL_GAS','UNG'),
    ('SILVER','SLV'),('COPPER','CPER'),('WTI','USO'),
    ('CORN','CORN'),('WHEAT','WEAT'),('SOYBEANS','SOYB')]

ALPACA_CRYPTO_ASSETS = [('BTC','BTC/USD')]

TWELVE_ASSET_SYMBOLS = [
    ('EUR','EUR/USD'),('JPY','USD/JPY'),('GBP','GBP/USD'),('CHF','USD/CHF'),('AUD','AUD/USD'),('CAD','USD/CAD'),
    ('GOLD','XAU/USD')]

ASSET_SOURCES = (
    [('alpaca_stock', code, symbol) for code, symbol in ALPACA_STOCK_ASSETS] +
    [('alpaca_crypto', code, symbol) for code, symbol in ALPACA_CRYPTO_ASSETS] +
    [('twelve_data', code, symbol) for code, symbol in TWELVE_ASSET_SYMBOLS]
)

# Backwards-compatible symbol list for code that only needs the universe.
ASSET_SYMBOLS = [(code, symbol) for provider, code, symbol in ASSET_SOURCES]

from .macro_mysql import mysql_settings

def window(mode,start_date,end_date,lookback_days):
    mode=(mode or 'full').lower()
    if mode not in ('full','incremental'): raise ValueError('mode must be full or incremental')
    if mode=='incremental' and not start_date: start_date=(date.today()-timedelta(days=int(lookback_days))).isoformat()
    return start_date or '2006-01-01', end_date or date.today().isoformat()


def date_windows(start_date, end_date, max_days=3650):
    """Split large provider ranges so APIs with row caps cannot truncate history."""
    start = datetime.strptime(start_date, '%Y-%m-%d').date()
    end = datetime.strptime(end_date, '%Y-%m-%d').date()
    while start <= end:
        chunk_end = min(start + timedelta(days=max_days - 1), end)
        yield start.isoformat(), chunk_end.isoformat()
        start = chunk_end + timedelta(days=1)

def alpaca_stock_url(symbols,start_date,end_date,page_token=None):
    params = {
        'symbols': ','.join(symbols),
        'timeframe': '1Day',
        'start': start_date + 'T00:00:00Z',
        'end': (datetime.strptime(end_date, '%Y-%m-%d') + timedelta(days=1)).strftime('%Y-%m-%dT00:00:00Z'),
        'limit': '10000',
        'adjustment': 'all',
        'feed': 'iex',
        'sort': 'asc',
    }
    if page_token:
        params['page_token'] = page_token
    return 'https://data.alpaca.markets/v2/stocks/bars?' + urlencode(params)

def alpaca_crypto_url(symbols,start_date,end_date,page_token=None):
    params = {
        'symbols': ','.join(symbols),
        'timeframe': '1Day',
        'start': start_date + 'T00:00:00Z',
        'end': (datetime.strptime(end_date, '%Y-%m-%d') + timedelta(days=1)).strftime('%Y-%m-%dT00:00:00Z'),
        'limit': '10000',
        'sort': 'asc',
    }
    if page_token:
        params['page_token'] = page_token
    return 'https://data.alpaca.markets/v1beta3/crypto/us/bars?' + urlencode(params)

def chart_url(symbol,start_date,end_date):
    params = 'symbol=%s&interval=1day&start_date=%s&end_date=%s&order=asc&timezone=Exchange' % (
        quote(symbol, safe=''), quote(start_date, safe=''), quote(end_date, safe=''))
    return 'https://api.twelvedata.com/time_series?' + params

def business_price_item(values):
    clean = dict(values)
    return {
        "price_date": clean.get("price_date"),
        "source_symbol": clean.get("source_symbol"),
        "_business": {"processor": "market_price", "payload": clean},
    }

def utcnow_text():
    return datetime.utcnow().strftime("%Y-%m-%d %H:%M:%S.%f")
