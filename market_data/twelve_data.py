# -*- coding: utf-8 -*-
"""Small dependency-free wrapper for the Twelve Data REST API.

Designed for on-demand daily/weekly/monthly OHLCV and server-calculated
technical indicators. Compatible with Python 3.6+.
"""
from __future__ import unicode_literals

import json
import os
import socket
import time
from collections import OrderedDict

from .universes import NASDAQ_100_TICKERS
try:
    from urllib.error import HTTPError, URLError
    from urllib.parse import urlencode
    from urllib.request import Request, urlopen
except ImportError:  # pragma: no cover - Python 2 compatibility is harmless
    from urllib2 import HTTPError, URLError, Request, urlopen
    from urllib import urlencode


BASE_URL = 'https://api.twelvedata.com'
SUPPORTED_INTERVALS = frozenset([
    '1min', '5min', '15min', '30min', '45min',
    '1h', '2h', '4h', '8h', '1day', '1week', '1month',
])
SUPPORTED_ADJUSTMENTS = frozenset(['all', 'splits', 'dividends', 'none'])
NUMERIC_FIELDS = frozenset([
    'open', 'high', 'low', 'close', 'previous_close',
    'macd', 'macd_signal', 'macd_hist', 'rsi', 'atr', 'natr', 'adx',
    'upper_band', 'middle_band', 'lower_band',
    'upper_line', 'middle_line', 'lower_line',
    'ma', 'sma', 'ema', 'wma', 'real',
])


class TwelveDataError(Exception):
    """Base exception for this module."""


class TwelveDataConfigError(TwelveDataError):
    """Invalid client or request configuration."""


class TwelveDataHTTPError(TwelveDataError):
    def __init__(self, status_code, message, body=None):
        super(TwelveDataHTTPError, self).__init__(message)
        self.status_code = status_code
        self.body = body


class TwelveDataAPIError(TwelveDataError):
    def __init__(self, code, message, status=None, payload=None):
        super(TwelveDataAPIError, self).__init__(message)
        self.code = code
        self.status = status
        self.payload = payload or {}


class _MemoryCache(object):
    def __init__(self):
        self._values = {}

    def get(self, key, now):
        item = self._values.get(key)
        if not item:
            return None
        expires_at, value = item
        if expires_at <= now:
            self._values.pop(key, None)
            return None
        return value

    def set(self, key, value, ttl, now):
        if ttl > 0:
            self._values[key] = (now + ttl, value)

    def clear(self):
        self._values.clear()


class TwelveDataClient(object):
    """Twelve Data REST client.

    API key resolution order:
      1. explicit ``api_key`` argument
      2. ``TWELVE_DATA_API_KEY`` environment variable

    ``transport`` is injectable for tests. It receives ``(url, timeout)`` and
    must return ``(http_status, response_text, response_headers)``.
    """

    def __init__(self, api_key=None, base_url=BASE_URL, timeout=20,
                 max_retries=3, backoff_seconds=1.0, cache_ttl=0,
                 transport=None, sleep_func=None):
        self.api_key = api_key or os.getenv('TWELVE_DATA_API_KEY')
        if not self.api_key:
            raise TwelveDataConfigError(
                'TWELVE_DATA_API_KEY is required; export it or pass api_key='
            )
        self.base_url = (base_url or BASE_URL).rstrip('/')
        self.timeout = int(timeout)
        self.max_retries = int(max_retries)
        self.backoff_seconds = float(backoff_seconds)
        self.cache_ttl = int(cache_ttl)
        self.transport = transport or self._urlopen_transport
        self.sleep = sleep_func or time.sleep
        self.cache = _MemoryCache()
        self.last_response_headers = {}

    def commodities(self, symbol=None, category=None, page=None,
                    outputsize=None, normalize=True, cache_ttl=None):
        """List commodity symbols available from ``/commodities``.

        The catalog is updated by Twelve Data and can be filtered by exact
        symbol or category, for example ``Precious Metal`` or
        ``Energy Resource``.
        """
        params = OrderedDict()
        self._optional(params, 'symbol', symbol)
        self._optional(params, 'category', category)
        self._optional(params, 'page', page)
        self._optional(params, 'outputsize', outputsize)
        payload = self._get('/commodities', params, cache_ttl)
        return self._normalize_response(payload) if normalize else payload

    def time_series(self, symbol, interval='1day', outputsize=200,
                    start_date=None, end_date=None, exchange=None,
                    mic_code=None, country=None, instrument_type=None,
                    order='asc', timezone=None, adjust='splits',
                    previous_close=False, dp=None, normalize=True,
                    cache_ttl=None):
        """Return OHLCV bars from ``/time_series``.

        Twelve Data permits outputsize 1..5000. Daily/weekly/monthly bars are
        returned in exchange-local time even when ``timezone`` is supplied.
        """
        self._validate_interval(interval)
        if not 1 <= int(outputsize) <= 5000:
            raise TwelveDataConfigError('outputsize must be between 1 and 5000')
        if adjust not in SUPPORTED_ADJUSTMENTS:
            raise TwelveDataConfigError(
                'adjust must be one of: %s' % ', '.join(sorted(SUPPORTED_ADJUSTMENTS))
            )
        params = OrderedDict([
            ('symbol', self._symbol_param(symbol)),
            ('interval', interval),
            ('outputsize', int(outputsize)),
            ('order', self._choice(order, ('asc', 'desc'), 'order')),
            ('adjust', adjust),
            ('previous_close', self._bool(previous_close)),
        ])
        self._optional(params, 'start_date', start_date)
        self._optional(params, 'end_date', end_date)
        self._optional(params, 'exchange', exchange)
        self._optional(params, 'mic_code', mic_code)
        self._optional(params, 'country', country)
        self._optional(params, 'type', instrument_type)
        self._optional(params, 'timezone', timezone)
        self._optional(params, 'dp', dp)
        payload = self._get('/time_series', params, cache_ttl)
        return self._normalize_response(payload) if normalize else payload

    def nasdaq_100_time_series(self, interval='1day', outputsize=200,
                               **kwargs):
        """Query all Nasdaq-100 securities in one Twelve Data batch request."""
        return self.time_series(
            NASDAQ_100_TICKERS, interval=interval, outputsize=outputsize,
            **kwargs
        )

    def nasdaq_100_indicator(self, name, interval='1day', outputsize=200,
                             **kwargs):
        """Query one indicator for all Nasdaq-100 securities as a batch."""
        return self.indicator(
            name, NASDAQ_100_TICKERS, interval=interval,
            outputsize=outputsize, **kwargs
        )

    def indicator(self, name, symbol, interval='1day', outputsize=200,
                  start_date=None, end_date=None, exchange=None,
                  mic_code=None, country=None, instrument_type=None,
                  order='asc', timezone=None, include_ohlc=True,
                  normalize=True, cache_ttl=None, **indicator_params):
        """Call any Twelve Data technical-indicator endpoint.

        Example: ``indicator('supertrend', 'QQQ', multiplier=3,
        time_period=10)``. Endpoint-specific arguments pass through unchanged.
        """
        self._validate_interval(interval)
        endpoint = self._indicator_name(name)
        if not 1 <= int(outputsize) <= 5000:
            raise TwelveDataConfigError('outputsize must be between 1 and 5000')
        params = OrderedDict([
            ('symbol', self._symbol_param(symbol)),
            ('interval', interval),
            ('outputsize', int(outputsize)),
            ('order', self._choice(order, ('asc', 'desc'), 'order')),
            ('include_ohlc', self._bool(include_ohlc)),
        ])
        self._optional(params, 'start_date', start_date)
        self._optional(params, 'end_date', end_date)
        self._optional(params, 'exchange', exchange)
        self._optional(params, 'mic_code', mic_code)
        self._optional(params, 'country', country)
        self._optional(params, 'type', instrument_type)
        self._optional(params, 'timezone', timezone)
        for key, value in sorted(indicator_params.items()):
            self._optional(params, key, value)
        payload = self._get('/' + endpoint, params, cache_ttl)
        return self._normalize_response(payload) if normalize else payload

    def macd(self, symbol, interval='1day', fast_period=12, slow_period=26,
             signal_period=9, series_type='close', **kwargs):
        return self.indicator(
            'macd', symbol, interval=interval, fast_period=fast_period,
            slow_period=slow_period, signal_period=signal_period,
            series_type=series_type, **kwargs
        )

    def rsi(self, symbol, interval='1day', time_period=14,
            series_type='close', **kwargs):
        return self.indicator(
            'rsi', symbol, interval=interval, time_period=time_period,
            series_type=series_type, **kwargs
        )

    def bbands(self, symbol, interval='1day', time_period=20, sd=2,
               ma_type='SMA', series_type='close', **kwargs):
        return self.indicator(
            'bbands', symbol, interval=interval, time_period=time_period,
            sd=sd, ma_type=ma_type, series_type=series_type, **kwargs
        )

    def atr(self, symbol, interval='1day', time_period=14, **kwargs):
        return self.indicator(
            'atr', symbol, interval=interval, time_period=time_period, **kwargs
        )

    def adx(self, symbol, interval='1day', time_period=14, **kwargs):
        return self.indicator(
            'adx', symbol, interval=interval, time_period=time_period, **kwargs
        )

    def ma(self, symbol, interval='1day', time_period=20, ma_type='SMA',
           series_type='close', **kwargs):
        return self.indicator(
            'ma', symbol, interval=interval, time_period=time_period,
            ma_type=ma_type, series_type=series_type, **kwargs
        )

    def analyze(self, symbol, interval='1day', outputsize=200,
                indicators=None, include_bars=True, common=None):
        """Fetch a compact on-demand analysis bundle.

        ``indicators`` may be a list of names or dictionaries, for example::

            ['macd', {'name': 'rsi', 'time_period': 14}, 'atr']
        """
        common = dict(common or {})
        bundle = OrderedDict([
            ('symbol', symbol), ('interval', interval), ('bars', None),
            ('indicators', OrderedDict()),
        ])
        if include_bars:
            bundle['bars'] = self.time_series(
                symbol, interval=interval, outputsize=outputsize, **common
            )
        for spec in indicators or ('macd', 'rsi'):
            if isinstance(spec, dict):
                params = dict(spec)
                name = params.pop('name', None)
                if not name:
                    raise TwelveDataConfigError('indicator dict requires name')
            else:
                name, params = spec, {}
            method = getattr(self, str(name).lower(), None)
            if method and callable(method) and str(name).lower() not in ('analyze', 'indicator'):
                result = method(
                    symbol, interval=interval, outputsize=outputsize,
                    **dict(common, **params)
                )
            else:
                result = self.indicator(
                    name, symbol, interval=interval, outputsize=outputsize,
                    **dict(common, **params)
                )
            bundle['indicators'][str(name).lower()] = result
        return bundle

    def latest(self, response):
        """Return the newest value from a normalized response."""
        values = (response or {}).get('values') or []
        if not values:
            return None
        return max(values, key=lambda row: row.get('datetime') or '')

    def clear_cache(self):
        self.cache.clear()

    def _get(self, path, params, cache_ttl=None):
        query = OrderedDict(params)
        query['apikey'] = self.api_key
        url = self.base_url + path + '?' + urlencode(query)
        safe_key = self.base_url + path + '?' + urlencode(params)
        ttl = self.cache_ttl if cache_ttl is None else int(cache_ttl)
        cached = self.cache.get(safe_key, time.time())
        if cached is not None:
            return cached

        last_error = None
        for attempt in range(self.max_retries + 1):
            try:
                status, text, headers = self.transport(url, self.timeout)
                self.last_response_headers = dict(headers or {})
                if status == 429 or status >= 500:
                    raise TwelveDataHTTPError(status, 'retryable HTTP status %s' % status, text)
                if status < 200 or status >= 300:
                    raise TwelveDataHTTPError(status, 'HTTP status %s' % status, text)
                payload = self._decode_json(text)
                self._raise_api_error(payload)
                self.cache.set(safe_key, payload, ttl, time.time())
                return payload
            except TwelveDataAPIError:
                raise
            except TwelveDataHTTPError as exc:
                last_error = exc
                if (exc.status_code is None or
                        (exc.status_code != 429 and exc.status_code < 500)):
                    raise
            except (URLError, socket.timeout, socket.error) as exc:
                last_error = TwelveDataHTTPError(None, 'network error: %s' % exc)
            if attempt < self.max_retries:
                self.sleep(self.backoff_seconds * (2 ** attempt))
        raise last_error or TwelveDataHTTPError(None, 'request failed')

    @staticmethod
    def _urlopen_transport(url, timeout):
        request = Request(url, headers={
            'Accept': 'application/json',
            'User-Agent': 'stocks-cycle-research/1.0',
        })
        try:
            response = urlopen(request, timeout=timeout)
            try:
                body = response.read().decode('utf-8')
                return response.getcode(), body, dict(response.headers.items())
            finally:
                response.close()
        except HTTPError as exc:
            body = exc.read().decode('utf-8', 'replace')
            return exc.code, body, dict(exc.headers.items()) if exc.headers else {}

    @staticmethod
    def _decode_json(text):
        try:
            return json.loads(text)
        except (TypeError, ValueError):
            raise TwelveDataHTTPError(None, 'response is not valid JSON', text)

    @staticmethod
    def _raise_api_error(payload):
        if not isinstance(payload, dict):
            raise TwelveDataHTTPError(None, 'unexpected response structure', payload)
        status = payload.get('status')
        if status == 'error' or ('code' in payload and 'message' in payload and status != 'ok'):
            raise TwelveDataAPIError(
                payload.get('code'), payload.get('message', 'Twelve Data API error'),
                status=status, payload=payload,
            )

    @classmethod
    def _normalize_response(cls, payload):
        if not isinstance(payload, dict):
            return payload
        result = OrderedDict()
        for key, value in payload.items():
            if key == 'values' and isinstance(value, list):
                result[key] = [cls._normalize_row(row) for row in value]
            elif isinstance(value, dict):
                result[key] = cls._normalize_response(value)
            else:
                result[key] = value
        return result

    @classmethod
    def _normalize_row(cls, row):
        normalized = OrderedDict()
        for key, value in row.items():
            if key == 'volume' and value not in (None, ''):
                try:
                    normalized[key] = int(float(value))
                except (TypeError, ValueError):
                    normalized[key] = value
            elif key in NUMERIC_FIELDS and value not in (None, ''):
                try:
                    normalized[key] = float(value)
                except (TypeError, ValueError):
                    normalized[key] = value
            else:
                normalized[key] = value
        return normalized

    @classmethod
    def _symbol_param(cls, value):
        if isinstance(value, (list, tuple, set)):
            symbols = []
            for symbol in value:
                normalized = cls._required(symbol, 'symbol')
                if normalized not in symbols:
                    symbols.append(normalized)
            if not symbols:
                raise TwelveDataConfigError('at least one symbol is required')
            if len(symbols) > 120:
                raise TwelveDataConfigError(
                    'Twelve Data batch requests support at most 120 symbols'
                )
            return ','.join(symbols)
        return cls._required(value, 'symbol')

    @staticmethod
    def _required(value, name):
        if value is None or not str(value).strip():
            raise TwelveDataConfigError('%s is required' % name)
        return str(value).strip()

    @staticmethod
    def _choice(value, choices, name):
        if value not in choices:
            raise TwelveDataConfigError('%s must be one of: %s' % (name, ', '.join(choices)))
        return value

    @staticmethod
    def _bool(value):
        return 'true' if bool(value) else 'false'

    @staticmethod
    def _optional(params, key, value):
        if value is not None and value != '':
            if isinstance(value, bool):
                value = 'true' if value else 'false'
            params[key] = value

    @staticmethod
    def _indicator_name(name):
        name = str(name or '').strip().lower()
        if not name or not all(ch.isalnum() or ch == '_' for ch in name):
            raise TwelveDataConfigError('invalid indicator endpoint: %r' % name)
        return name

    @staticmethod
    def _validate_interval(interval):
        if interval not in SUPPORTED_INTERVALS:
            raise TwelveDataConfigError(
                'unsupported interval %r; expected one of: %s' %
                (interval, ', '.join(sorted(SUPPORTED_INTERVALS)))
            )
