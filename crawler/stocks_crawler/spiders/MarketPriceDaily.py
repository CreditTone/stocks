# -*- coding: utf-8 -*-
from __future__ import unicode_literals
import json
import os
from collections import OrderedDict
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
import scrapy
from stocks_crawler.common.market_price import (ASSET_SOURCES, alpaca_crypto_url, alpaca_stock_url,
    chart_url, date_windows, business_price_item, mysql_settings, utcnow_text, window)


class MarketPriceDailySpider(scrapy.Spider):
    name = 'market_price_daily'
    custom_settings = {
        # Twelve Data Basic permits 8 credits/minute. Alpaca symbols are batched,
        # while the remaining Twelve Data requests stay sequential and throttled.
        'RETRY_ENABLED': True,
        'RETRY_TIMES': 5,
        'RETRY_HTTP_CODES': [408, 429, 500, 502, 503, 504, 522, 524],
        'DOWNLOAD_TIMEOUT': 60,
        'DOWNLOAD_DELAY': 12,
        'RANDOMIZE_DOWNLOAD_DELAY': False,
        'CONCURRENT_REQUESTS': 1,
        'CONCURRENT_REQUESTS_PER_DOMAIN': 1,
        'COOKIES_ENABLED': False,
        'USER_AGENT': 'atlas-cycle-market-data/1.0',

        'ITEM_PIPELINES': {'stocks_crawler.pipelines.MysqlTwistedPipeline': 302},
        **mysql_settings()
    }

    def __init__(self, mode='full', start_date=None, end_date=None,
                 lookback_days=60, asset_codes=None, api_key=None,
                 alpaca_api_key=None, alpaca_secret_key=None, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.mode = mode
        self.start_date, self.end_date = window(mode, start_date, end_date, lookback_days)
        self.twelve_api_key = api_key or os.getenv('TWELVE_DATA_API_KEY')
        self.alpaca_api_key = alpaca_api_key or os.getenv('ALPACA_API_KEY') or os.getenv('APCA_API_KEY_ID')
        self.alpaca_secret_key = alpaca_secret_key or os.getenv('ALPACA_SECRET_KEY') or os.getenv('APCA_API_SECRET_KEY')
        wanted = set(x.strip().upper() for x in asset_codes.split(',')) if asset_codes else None
        self.assets = [x for x in ASSET_SOURCES if wanted is None or x[1] in wanted]
        if wanted and len(self.assets) != len(wanted):
            missing = sorted(wanted - set(x[1] for x in self.assets))
            raise ValueError('unknown asset_codes: %s' % ','.join(missing))
        self.alpaca_stocks = [(code, symbol) for provider, code, symbol in self.assets if provider == 'alpaca_stock']
        self.alpaca_crypto = [(code, symbol) for provider, code, symbol in self.assets if provider == 'alpaca_crypto']
        self.twelve_assets = [(code, symbol) for provider, code, symbol in self.assets if provider == 'twelve_data']
        if (self.alpaca_stocks or self.alpaca_crypto) and not (self.alpaca_api_key and self.alpaca_secret_key):
            raise ValueError('ALPACA_API_KEY and ALPACA_SECRET_KEY are required for Alpaca assets')
        if self.twelve_assets and not self.twelve_api_key:
            raise ValueError('TWELVE_DATA_API_KEY is required for FX and commodity assets')

    def start_requests(self):
        self.logger.info('Hybrid market prices mode=%s dates=%s..%s alpaca_stocks=%s alpaca_crypto=%s twelve_data=%s',
                         self.mode, self.start_date, self.end_date, len(self.alpaca_stocks),
                         len(self.alpaca_crypto), len(self.twelve_assets))
        alpaca_headers = {
            'APCA-API-KEY-ID': self.alpaca_api_key,
            'APCA-API-SECRET-KEY': self.alpaca_secret_key,
            'Accept': 'application/json',
        }
        if self.alpaca_stocks:
            symbols = [symbol for code, symbol in self.alpaca_stocks]
            yield scrapy.Request(
                alpaca_stock_url(symbols, self.start_date, self.end_date), headers=alpaca_headers,
                callback=self.parse_alpaca, errback=self.request_failed,
                cb_kwargs={'kind': 'stock', 'assets': self.alpaca_stocks}, dont_filter=True)
        if self.alpaca_crypto:
            symbols = [symbol for code, symbol in self.alpaca_crypto]
            yield scrapy.Request(
                alpaca_crypto_url(symbols, self.start_date, self.end_date), headers=alpaca_headers,
                callback=self.parse_alpaca, errback=self.request_failed,
                cb_kwargs={'kind': 'crypto', 'assets': self.alpaca_crypto}, dont_filter=True)
        twelve_headers = {'Authorization': 'apikey %s' % self.twelve_api_key, 'Accept': 'application/json'}
        for asset_code, symbol in self.twelve_assets:
            # Twelve Data caps time_series responses at 5,000 rows. Ten-year
            # chunks keep daily history below that cap while incremental mode
            # still produces a single request per asset.
            for chunk_start, chunk_end in date_windows(self.start_date, self.end_date):
                yield scrapy.Request(
                    chart_url(symbol, chunk_start, chunk_end), headers=twelve_headers,
                    callback=self.parse_twelve, errback=self.request_failed,
                    cb_kwargs={'asset_code': asset_code, 'symbol': symbol,
                               'chunk_start': chunk_start, 'chunk_end': chunk_end},
                    dont_filter=True)

    def request_failed(self, failure):
        request = failure.request
        self.logger.error('Market data request failed url=%s error=%s', request.url, failure.value)

    def parse_alpaca(self, response, kind, assets):
        try:
            body = json.loads(response.text)
        except ValueError:
            self.logger.error('Invalid Alpaca JSON kind=%s status=%s', kind, response.status)
            return
        if body.get('code') or body.get('message') and not body.get('bars'):
            self.logger.error('Alpaca API error kind=%s code=%s message=%s', kind, body.get('code'), body.get('message'))
            return
        bars_by_symbol = body.get('bars') or {}
        asset_by_symbol = dict((symbol, code) for code, symbol in assets)
        now = utcnow_text()
        total = 0
        for symbol, bars in bars_by_symbol.items():
            asset_code = asset_by_symbol.get(symbol)
            if not asset_code:
                continue
            count = 0
            for bar in bars or []:
                timestamp = bar.get('t') or ''
                price_date = timestamp[:10]
                close = self._number(bar.get('c'))
                if not price_date or close is None:
                    continue
                row = OrderedDict([
                    ('source_code', 'alpaca'), ('source_symbol', symbol), ('price_date', price_date),
                    ('open_price', self._number(bar.get('o'))), ('high_price', self._number(bar.get('h'))),
                    ('low_price', self._number(bar.get('l'))), ('close_price', close), ('adjusted_close', close),
                    ('volume', self._integer(bar.get('v'))), ('currency', 'USD'),
                    ('exchange_timezone', 'America/New_York' if kind == 'stock' else 'UTC'),
                    ('crawled_at', now),
                ])
                count += 1
                total += 1
                yield business_price_item(row)
            self.logger.info('Alpaca market price asset=%s symbol=%s rows=%s', asset_code, symbol, count)
        page_token = body.get('next_page_token')
        if page_token:
            symbols = [symbol for code, symbol in assets]
            url = (alpaca_stock_url if kind == 'stock' else alpaca_crypto_url)(
                symbols, self.start_date, self.end_date, page_token)
            yield response.follow(url, headers=response.request.headers, callback=self.parse_alpaca,
                                  errback=self.request_failed, cb_kwargs={'kind': kind, 'assets': assets},
                                  dont_filter=True)
        self.logger.info('Alpaca page kind=%s rows=%s next_page=%s', kind, total, bool(page_token))

    def parse_twelve(self, response, asset_code, symbol, chunk_start, chunk_end):
        try:
            body = json.loads(response.text)
        except ValueError:
            self.logger.error('Invalid Twelve Data JSON asset=%s symbol=%s status=%s', asset_code, symbol, response.status)
            return
        if body.get('status') == 'error' or body.get('code'):
            self.logger.error('Twelve Data API error asset=%s symbol=%s code=%s message=%s',
                              asset_code, symbol, body.get('code'), body.get('message'))
            return
        values = body.get('values') or []
        meta = body.get('meta') or {}
        now = utcnow_text()
        count = 0
        for value in values:
            price_date = (value.get('datetime') or '')[:10]
            close = self._number(value.get('close'))
            if not price_date or close is None:
                continue
            row = OrderedDict([
                ('source_code', 'twelve_data'), ('source_symbol', symbol), ('price_date', price_date),
                ('open_price', self._number(value.get('open'))), ('high_price', self._number(value.get('high'))),
                ('low_price', self._number(value.get('low'))), ('close_price', close), ('adjusted_close', close),
                ('volume', self._integer(value.get('volume'))), ('currency', meta.get('currency')),
                ('exchange_timezone', meta.get('exchange_timezone') or meta.get('timezone')),
                ('crawled_at', now),
            ])
            count += 1
            yield business_price_item(row)
        self.logger.info('Twelve Data market price asset=%s symbol=%s dates=%s..%s rows=%s',
                         asset_code, symbol, chunk_start, chunk_end, count)

    @staticmethod
    def _number(value):
        if value in (None, ''):
            return None
        try:
            # market_price_daily uses DECIMAL(24,8); quantize before sending to
            # MySQL to avoid a warning for every adjusted fractional price.
            return Decimal(str(value)).quantize(Decimal('0.00000001'), rounding=ROUND_HALF_UP)
        except (InvalidOperation, TypeError, ValueError):
            return None

    @staticmethod
    def _integer(value):
        if value in (None, ''): return None
        try: return int(float(value))
        except (TypeError, ValueError): return None
