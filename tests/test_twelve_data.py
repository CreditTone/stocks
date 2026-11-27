# -*- coding: utf-8 -*-
from __future__ import unicode_literals

import json
import unittest
try:
    from urllib.parse import parse_qs, urlparse
except ImportError:  # pragma: no cover
    from urlparse import parse_qs, urlparse

from market_data import (
    TwelveDataAPIError,
    TwelveDataClient,
    TwelveDataConfigError,
    TwelveDataHTTPError,
)


class FakeTransport(object):
    def __init__(self, responses):
        self.responses = list(responses)
        self.calls = []

    def __call__(self, url, timeout):
        self.calls.append((url, timeout))
        return self.responses.pop(0)


class TwelveDataClientTest(unittest.TestCase):
    def test_time_series_builds_request_and_normalizes_values(self):
        body = json.dumps({
            'meta': {'symbol': 'QQQ', 'interval': '1week'},
            'values': [{
                'datetime': '2026-11-20', 'open': '600.10', 'high': '610.20',
                'low': '590.30', 'close': '605.40', 'volume': '123456.0',
            }],
            'status': 'ok',
        })
        transport = FakeTransport([(200, body, {'api-credits-left': '799'})])
        client = TwelveDataClient(api_key='secret', transport=transport)

        result = client.time_series('QQQ', interval='1week', outputsize=20,
                                    order='desc', previous_close=True)
        query = parse_qs(urlparse(transport.calls[0][0]).query)

        self.assertEqual(query['symbol'], ['QQQ'])
        self.assertEqual(query['interval'], ['1week'])
        self.assertEqual(query['outputsize'], ['20'])
        self.assertEqual(query['previous_close'], ['true'])
        self.assertEqual(query['apikey'], ['secret'])
        self.assertEqual(result['values'][0]['close'], 605.4)
        self.assertEqual(result['values'][0]['volume'], 123456)
        self.assertEqual(client.last_response_headers['api-credits-left'], '799')

    def test_nasdaq_100_batch_request(self):
        body = json.dumps({
            'AAPL': {'values': [{'datetime': '2026-11-20', 'close': '275.5'}]},
            'MSFT': {'values': [{'datetime': '2026-11-20', 'close': '510.2'}]},
        })
        transport = FakeTransport([(200, body, {})])
        client = TwelveDataClient(api_key='secret', transport=transport)
        result = client.time_series(['AAPL', 'MSFT'], interval='1week')
        query = parse_qs(urlparse(transport.calls[0][0]).query)
        self.assertEqual(query['symbol'], ['AAPL,MSFT'])
        self.assertEqual(result['AAPL']['values'][0]['close'], 275.5)
        self.assertEqual(result['MSFT']['values'][0]['close'], 510.2)

    def test_commodities_catalog_filters(self):
        body = json.dumps({'count': 1, 'data': [{
            'symbol': 'XAU/USD', 'name': 'Gold Spot',
            'category': 'Precious Metal',
        }], 'status': 'ok'})
        transport = FakeTransport([(200, body, {})])
        client = TwelveDataClient(api_key='secret', transport=transport)

        result = client.commodities(category='Precious Metal', outputsize=100)
        parsed = urlparse(transport.calls[0][0])
        query = parse_qs(parsed.query)
        self.assertEqual(parsed.path, '/commodities')
        self.assertEqual(query['category'], ['Precious Metal'])
        self.assertEqual(query['outputsize'], ['100'])
        self.assertEqual(result['data'][0]['symbol'], 'XAU/USD')

    def test_macd_parameters(self):
        body = json.dumps({'values': [{
            'datetime': '2026-11-20', 'macd': '1.2',
            'macd_signal': '1.0', 'macd_hist': '0.2',
        }], 'status': 'ok'})
        transport = FakeTransport([(200, body, {})])
        client = TwelveDataClient(api_key='secret', transport=transport)

        result = client.macd('BTC/USD', interval='1day', fast_period=8,
                             slow_period=21, signal_period=5)
        query = parse_qs(urlparse(transport.calls[0][0]).query)

        self.assertEqual(urlparse(transport.calls[0][0]).path, '/macd')
        self.assertEqual(query['fast_period'], ['8'])
        self.assertEqual(query['slow_period'], ['21'])
        self.assertEqual(query['signal_period'], ['5'])
        self.assertEqual(result['values'][0]['macd_hist'], 0.2)

    def test_api_error(self):
        body = json.dumps({'code': 400, 'message': 'bad symbol', 'status': 'error'})
        client = TwelveDataClient(
            api_key='secret', transport=FakeTransport([(200, body, {})]))
        with self.assertRaises(TwelveDataAPIError) as caught:
            client.rsi('NOT_A_SYMBOL')
        self.assertEqual(caught.exception.code, 400)

    def test_retries_429(self):
        error = json.dumps({'code': 429, 'message': 'limit', 'status': 'error'})
        success = json.dumps({'values': [{'datetime': '2026-11-20', 'rsi': '51.2'}]})
        transport = FakeTransport([(429, error, {}), (200, success, {})])
        sleeps = []
        client = TwelveDataClient(api_key='secret', transport=transport,
                                  max_retries=1, sleep_func=sleeps.append)
        result = client.rsi('QQQ')
        self.assertEqual(len(transport.calls), 2)
        self.assertEqual(sleeps, [1.0])
        self.assertEqual(result['values'][0]['rsi'], 51.2)

    def test_retries_non_json_500(self):
        success = json.dumps({'values': [{'datetime': '2026-11-20', 'rsi': '49'}]})
        transport = FakeTransport([(500, '<html>down</html>', {}), (200, success, {})])
        client = TwelveDataClient(api_key='secret', transport=transport,
                                  max_retries=1, sleep_func=lambda seconds: None)
        self.assertEqual(client.rsi('QQQ')['values'][0]['rsi'], 49.0)

    def test_cache_avoids_second_request(self):
        body = json.dumps({'values': [{'datetime': '2026-11-20', 'rsi': '55'}]})
        transport = FakeTransport([(200, body, {})])
        client = TwelveDataClient(api_key='secret', transport=transport, cache_ttl=60)
        client.rsi('QQQ')
        client.rsi('QQQ')
        self.assertEqual(len(transport.calls), 1)

    def test_validation(self):
        client = TwelveDataClient(api_key='secret', transport=FakeTransport([]))
        with self.assertRaises(TwelveDataConfigError):
            client.time_series('QQQ', interval='3day')
        with self.assertRaises(TwelveDataConfigError):
            client.time_series('QQQ', outputsize=5001)
        with self.assertRaises(TwelveDataConfigError):
            client.indicator('../bad', 'QQQ')

    def test_analyze_bundle(self):
        bar = json.dumps({'values': [{'datetime': '2026-11-20', 'close': '600'}]})
        rsi = json.dumps({'values': [{'datetime': '2026-11-20', 'rsi': '60'}]})
        transport = FakeTransport([(200, bar, {}), (200, rsi, {})])
        client = TwelveDataClient(api_key='secret', transport=transport)
        result = client.analyze('QQQ', indicators=[{'name': 'rsi', 'time_period': 7}])
        self.assertEqual(result['bars']['values'][0]['close'], 600.0)
        self.assertEqual(result['indicators']['rsi']['values'][0]['rsi'], 60.0)


if __name__ == '__main__':
    unittest.main()
