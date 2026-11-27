# -*- coding: utf-8 -*-
"""Small dependency-free Alpaca Paper Trading REST adapter."""
from __future__ import unicode_literals

import json
import os
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode, quote
from urllib.request import Request, urlopen


class AlpacaError(RuntimeError):
    def __init__(self, message, status=None, payload=None):
        super(AlpacaError, self).__init__(message)
        self.status = status
        self.payload = payload


class AlpacaPaperClient(object):
    def __init__(self, api_key=None, secret_key=None, base_url=None, data_url=None, timeout=20):
        self.api_key = api_key or os.getenv('ALPACA_API_KEY') or os.getenv('APCA_API_KEY_ID')
        self.secret_key = secret_key or os.getenv('ALPACA_SECRET_KEY') or os.getenv('APCA_API_SECRET_KEY')
        self.base_url = (base_url or os.getenv('ALPACA_API_BASE_URL') or 'https://paper-api.alpaca.markets').rstrip('/')
        self.data_url = (data_url or os.getenv('ALPACA_DATA_BASE_URL') or 'https://data.alpaca.markets').rstrip('/')
        self.timeout = timeout
        if not self.api_key or not self.secret_key:
            raise AlpacaError('缺少ALPACA_API_KEY或ALPACA_SECRET_KEY')
        if 'paper-api.alpaca.markets' not in self.base_url and os.getenv('ALPACA_ALLOW_LIVE', '0') != '1':
            raise AlpacaError('拒绝连接非Paper端点；如确需实盘必须显式设置ALPACA_ALLOW_LIVE=1')

    def _request(self, method, path, payload=None, query=None, data_api=False):
        root = self.data_url if data_api else self.base_url
        url = root + path
        if query:
            url += '?' + urlencode(query, doseq=True)
        body = None if payload is None else json.dumps(payload).encode('utf-8')
        headers = {
            'APCA-API-KEY-ID': self.api_key,
            'APCA-API-SECRET-KEY': self.secret_key,
            'Accept': 'application/json',
        }
        if body is not None:
            headers['Content-Type'] = 'application/json'
        request = Request(url, data=body, headers=headers, method=method)
        try:
            response = urlopen(request, timeout=self.timeout)
            raw = response.read().decode('utf-8')
            return json.loads(raw) if raw else None
        except HTTPError as exc:
            raw = exc.read().decode('utf-8', 'replace')
            try:
                detail = json.loads(raw)
                message = detail.get('message') or raw
            except ValueError:
                detail, message = raw, raw
            raise AlpacaError('Alpaca HTTP %s: %s' % (exc.code, message), exc.code, detail)
        except URLError as exc:
            raise AlpacaError('Alpaca连接失败：%s' % exc)

    def account(self):
        return self._request('GET', '/v2/account')

    def clock(self):
        return self._request('GET', '/v2/clock')

    def asset(self, symbol):
        return self._request('GET', '/v2/assets/%s' % quote(symbol, safe=''))

    def orders(self, status='all', limit=100, nested=True, direction='desc'):
        return self._request('GET', '/v2/orders', query={
            'status': status, 'limit': limit, 'nested': str(bool(nested)).lower(), 'direction': direction,
        }) or []

    def order(self, order_id):
        return self._request('GET', '/v2/orders/%s' % quote(str(order_id), safe=''))

    def submit_order(self, payload):
        return self._request('POST', '/v2/orders', payload=payload)

    def cancel_order(self, order_id):
        return self._request('DELETE', '/v2/orders/%s' % quote(str(order_id), safe=''))

    def positions(self):
        return self._request('GET', '/v2/positions') or []

    def activities(self, activity_type='FILL', page_size=100):
        return self._request('GET', '/v2/account/activities/%s' % activity_type,
                             query={'page_size': page_size, 'direction': 'desc'}) or []

    def portfolio_history(self, period='1A', timeframe='1D'):
        return self._request('GET', '/v2/account/portfolio/history',
                             query={'period': period, 'timeframe': timeframe}) or {}

    def stock_snapshot(self, symbol, feed=None):
        query = {'feed': feed or os.getenv('ALPACA_DATA_FEED', 'iex')}
        return self._request('GET', '/v2/stocks/%s/snapshot' % quote(symbol, safe=''),
                             query=query, data_api=True)

    def latest_stock_price(self, symbol):
        snap = self.stock_snapshot(symbol)
        for key, field in (('latestTrade', 'p'), ('minuteBar', 'c'), ('dailyBar', 'c'), ('prevDailyBar', 'c')):
            value = (snap.get(key) or {}).get(field)
            if value is not None:
                return value
        raise AlpacaError('Alpaca没有返回%s的最新价格' % symbol)
