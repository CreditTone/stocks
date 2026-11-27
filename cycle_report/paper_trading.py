# -*- coding: utf-8 -*-
from __future__ import unicode_literals

import json
import os
from datetime import date, datetime, timedelta
from decimal import Decimal, ROUND_DOWN, ROUND_HALF_UP

from . import db
from .alpaca import AlpacaError, AlpacaPaperClient
from .price_confirmation import ASSETS


D = Decimal
PENDING_STATUSES = set(('new', 'accepted', 'pending_new', 'accepted_for_bidding', 'partially_filled',
                        'held', 'calculated', 'stopped', 'suspended'))
TERMINAL_STATUS = {
    'filled': 'filled', 'canceled': 'cancelled', 'cancelled': 'cancelled',
    'expired': 'expired', 'rejected': 'rejected', 'replaced': 'cancelled',
}
EXECUTION_SYMBOLS = {
    'gold': 'GLD',
    'broad_commodity': 'DBC',
    'btc': 'BTC/USD',
}
EXECUTION_DISABLED = {
    'high_yield': 'analysis_proxy_is_sp500_not_hyg',
    'broad_commodity': 'analysis_proxy_is_copper_not_broad_commodity',
}
ASSET_NAMES = dict((code, name) for code, name, symbol in ASSETS)
SYMBOL_CODES = dict((EXECUTION_SYMBOLS.get(code, symbol), code) for code, name, symbol in ASSETS)


class PaperTradingService(object):
    """Cycle signal executor backed by Alpaca Paper Trading.

    Atlas still selects and sizes trades. Alpaca owns order matching, bracket exits,
    positions, account balances and P&L. The local paper_order table is audit-only.
    """
    def __init__(self, repository, price_service, client=None):
        self.repo = repository
        self.price_service = price_service
        self.client = client
        self.risk_pct = D(os.getenv('PAPER_RISK_PCT', '0.01'))
        self.max_position_pct = D(os.getenv('PAPER_MAX_POSITION_PCT', '0.35'))
        self.max_gross_pct = D(os.getenv('PAPER_MAX_GROSS_PCT', '0.70'))
        self.daily_candidates = int(os.getenv('PAPER_DAILY_CANDIDATES', '2'))

    def _client(self):
        if self.client is None:
            self.client = AlpacaPaperClient()
        return self.client

    def account(self):
        remote = self._client().account()
        account_name = 'Alpaca Paper %s' % remote.get('account_number', remote.get('id', 'Account'))
        initial = D(os.getenv('ALPACA_INITIAL_CASH', '100000'))
        cash = D(str(remote.get('cash') or 0))
        status = 'active' if remote.get('status') == 'ACTIVE' and not remote.get('account_blocked') else 'paused'
        db.execute(
            'INSERT INTO paper_account (account_name,initial_cash,cash_balance,status) VALUES (%s,%s,%s,%s) '
            'ON DUPLICATE KEY UPDATE cash_balance=VALUES(cash_balance),status=VALUES(status)',
            (account_name, initial, cash, status))
        local = db.fetch_one('SELECT * FROM paper_account WHERE account_name=%s', (account_name,))
        local['_alpaca'] = remote
        return local

    def place_daily_orders(self, report):
        account = self.account()
        remote_account = account['_alpaca']
        if account['status'] != 'active' or remote_account.get('trading_blocked'):
            return {'created': 0, 'reason': 'alpaca_account_not_tradable'}

        client = self._client()
        today_token = date.today().strftime('%Y%m%d')
        open_orders = client.orders(status='open', limit=500, nested=True)
        cancelled = []
        for order in open_orders:
            cid = order.get('client_order_id') or ''
            if cid.startswith('atlas-') and not cid.startswith('atlas-%s-' % today_token):
                client.cancel_order(order['id'])
                cancelled.append(order['id'])
        if cancelled:
            db.execute("UPDATE paper_order SET status='cancelled',broker_status='canceled',cancelled_reason='新交易日信号已替换' "
                       "WHERE broker='alpaca' AND broker_order_id IN (%s)" % ','.join(['%s'] * len(cancelled)), tuple(cancelled))

        existing = db.fetch_all(
            "SELECT asset_code,symbol FROM paper_order WHERE account_id=%s AND signal_date=%s "
            "AND broker='alpaca' AND status IN ('pending','filled')", (account['account_id'], date.today()))
        if len(existing) >= self.daily_candidates:
            return {'created': 0, 'assets': [], 'skipped': [], 'broker': 'alpaca',
                    'reason': 'today_orders_already_exist'}

        confirmation = self.price_service.build(report=report)
        candidates = self._rank_candidates(confirmation)
        equity = D(str(remote_account.get('equity') or remote_account.get('portfolio_value') or 0))
        gross = self._remote_gross(client.positions())
        selected_symbols = set(x['symbol'] for x in existing)
        created, skipped = [], []

        for rank_score, item in candidates:
            if len(existing) + len(created) >= self.daily_candidates:
                break
            code = item['code']
            if code in EXECUTION_DISABLED:
                skipped.append({'asset': code, 'reason': EXECUTION_DISABLED[code]})
                continue
            symbol = EXECUTION_SYMBOLS.get(code, item.get('symbol'))
            if not symbol or '/' in symbol:
                skipped.append({'asset': code, 'reason': 'crypto_bracket_not_enabled'})
                continue
            if symbol in selected_symbols:
                skipped.append({'asset': code, 'reason': 'duplicate_execution_symbol'})
                continue
            try:
                asset = client.asset(symbol)
                if not asset.get('tradable'):
                    skipped.append({'asset': code, 'reason': 'not_tradable', 'symbol': symbol})
                    continue
                direction = item['setup']['direction']
                if direction == 'short' and not asset.get('shortable'):
                    skipped.append({'asset': code, 'reason': 'not_shortable', 'symbol': symbol})
                    continue
                latest = D(str(client.latest_stock_price(symbol)))
                levels = self._execution_levels(item, latest)
                qty = self._quantity(equity, gross, levels['planned'], levels['stop'])
                if qty <= 0:
                    skipped.append({'asset': code, 'reason': 'risk_or_gross_limit', 'symbol': symbol})
                    continue
                payload = self._order_payload(item, symbol, qty, levels, today_token)
                broker_order = client.submit_order(payload)
                self._save_order(account['account_id'], item, symbol, qty, levels, broker_order)
                gross += qty * levels['planned']
                selected_symbols.add(symbol)
                created.append({'asset': code, 'symbol': symbol, 'broker_order_id': broker_order.get('id'),
                                'client_order_id': broker_order.get('client_order_id'),
                                'limit_price': float(levels['planned']), 'quantity': float(qty),
                                'rank_score': round(rank_score, 2)})
            except AlpacaError as exc:
                skipped.append({'asset': code, 'symbol': symbol, 'reason': 'alpaca_rejected', 'message': str(exc)})

        return {'created': len(created), 'assets': created, 'skipped': skipped, 'cancelled_stale': len(cancelled),
                'broker': 'alpaca', 'source': confirmation.get('source')}

    def poll_once(self):
        """Reconcile local audit rows; Alpaca, not Atlas, performs all matching."""
        account = self.account()
        orders = self._client().orders(status='all', limit=500, nested=True)
        synced = 0
        for order in orders:
            if not (order.get('client_order_id') or '').startswith('atlas-'):
                continue
            local_status = TERMINAL_STATUS.get(order.get('status'), 'pending')
            filled_at = order.get('filled_at')
            synced += db.execute(
                'UPDATE paper_order SET status=%s,broker_status=%s,filled_at=%s,broker_payload=%s '
                "WHERE broker='alpaca' AND broker_order_id=%s",
                (local_status, order.get('status'), self._parse_time(filled_at), json.dumps(order), order.get('id')))
        snapshot = self._snapshot(account)
        return {'checked_at': datetime.now().isoformat(timespec='seconds'), 'broker': 'alpaca',
                'synced_orders': synced, 'events': [], 'equity': snapshot,
                'message': '订单撮合、止损止盈、持仓和盈亏均由Alpaca Paper处理。'}

    def dashboard(self):
        account = self.account()
        client = self._client()
        remote = account['_alpaca']
        orders_raw = client.orders(status='all', limit=100, nested=True)
        positions_raw = client.positions()
        fills_raw = client.activities('FILL', page_size=100)
        history = client.portfolio_history(period='1A', timeframe='1D')
        orders = [self._display_order(x) for x in orders_raw if (x.get('client_order_id') or '').startswith('atlas-')]
        positions = [self._display_position(x, orders) for x in positions_raw]
        fills = [self._display_fill(x) for x in fills_raw]
        equity = self._remote_equity(remote, positions_raw, D(str(account['initial_cash'])))
        initial = D(str(account['initial_cash']))
        total = D(str(equity['total_equity']))
        curve = []
        for ts, value in zip(history.get('timestamp') or [], history.get('equity') or []):
            curve.append({'snapshot_at': datetime.fromtimestamp(ts).isoformat(timespec='seconds'), 'total_equity': value})
        return {
            'broker': 'alpaca', 'account': self._safe_account(account, remote), 'equity': equity,
            'return_pct': float((total / initial - 1) * 100) if initial else 0,
            'orders': orders, 'positions': positions, 'fills': fills, 'equity_curve': curve,
            'rules': {'initial_cash': float(initial), 'daily_candidates': self.daily_candidates,
                      'risk_per_trade_pct': float(self.risk_pct * 100),
                      'max_position_pct': float(self.max_position_pct * 100),
                      'max_gross_pct': float(self.max_gross_pct * 100),
                      'take_profit': 'Alpaca bracket：2R止盈，1R止损',
                      'poll_interval': 'Alpaca持续撮合；网站每60秒同步'},
        }

    def _rank_candidates(self, confirmation):
        rows = []
        for side in ('long', 'short'):
            for item in confirmation.get('setups', {}).get(side, []):
                setup = item.get('setup') or {}
                if setup.get('entry_low') is None or setup.get('entry_high') is None or item.get('close') in (None, 0):
                    continue
                score = float(setup.get('quality_score') or 0) - min(30, float(setup.get('distance_pct') or 0) * 1.5)
                rows.append((score, item))
        return sorted(rows, key=lambda x: x[0], reverse=True)

    def _execution_levels(self, item, latest):
        setup = item['setup']
        analysis_close = D(str(item['close']))
        scale = latest / analysis_close
        low = D(str(setup['entry_low'])) * scale
        high = D(str(setup['entry_high'])) * scale
        planned = high if setup['direction'] == 'long' else low
        stop = D(str(setup['stop'])) * scale
        risk = abs(planned - stop)
        sign = D('1') if setup['direction'] == 'long' else D('-1')
        tick = D('0.01') if latest >= 1 else D('0.0001')
        q = lambda x: x.quantize(tick, rounding=ROUND_HALF_UP)
        return {'entry_low': q(low), 'entry_high': q(high), 'planned': q(planned), 'stop': q(stop),
                'take_profit_1': q(planned + sign * risk),
                'take_profit_2': q(planned + sign * risk * 2),
                'take_profit_3': q(planned + sign * risk * 3)}

    def _quantity(self, equity, gross, planned, stop):
        risk_per_share = abs(planned - stop)
        if equity <= 0 or planned <= 0 or risk_per_share <= 0:
            return D('0')
        qty = min(equity * self.risk_pct / risk_per_share,
                  equity * self.max_position_pct / planned,
                  max(D('0'), equity * self.max_gross_pct - gross) / planned)
        return qty.quantize(D('1'), rounding=ROUND_DOWN)

    def _order_payload(self, item, symbol, qty, levels, today_token):
        direction = item['setup']['direction']
        client_order_id = ('atlas-%s-%s-%s' % (today_token, item['code'], direction[0])).lower()[:48]
        return {
            'symbol': symbol, 'qty': str(qty), 'side': 'buy' if direction == 'long' else 'sell',
            'type': 'limit', 'time_in_force': 'gtc', 'limit_price': str(levels['planned']),
            'order_class': 'bracket',
            'take_profit': {'limit_price': str(levels['take_profit_2'])},
            'stop_loss': {'stop_price': str(levels['stop'])},
            'client_order_id': client_order_id,
        }

    def _save_order(self, account_id, item, symbol, qty, levels, broker_order):
        setup = item['setup']
        expires = datetime.now().replace(hour=23, minute=59, second=59, microsecond=0) + timedelta(days=2)
        db.execute(
            'INSERT INTO paper_order (broker,broker_order_id,client_order_id,broker_status,submitted_at,broker_payload,'
            'account_id,signal_date,asset_code,asset_name,symbol,direction,entry_low,entry_high,planned_entry,stop_price,'
            'take_profit_1,take_profit_2,take_profit_3,quantity,risk_amount,quality_score,setup_basis,expires_at,status) '
            'VALUES (%s,%s,%s,%s,NOW(),%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)',
            ('alpaca', broker_order.get('id'), broker_order.get('client_order_id'), broker_order.get('status'),
             json.dumps(broker_order), account_id, date.today(), item['code'], item['name'], symbol, setup['direction'],
             levels['entry_low'], levels['entry_high'], levels['planned'], levels['stop'], levels['take_profit_1'],
             levels['take_profit_2'], levels['take_profit_3'], qty, abs(levels['planned'] - levels['stop']) * qty,
             setup.get('quality_score'), setup.get('entry_basis'), expires, 'pending'))

    def _display_order(self, order):
        status = 'pending' if order.get('status') in PENDING_STATUSES else TERMINAL_STATUS.get(order.get('status'), order.get('status'))
        code = SYMBOL_CODES.get(order.get('symbol'), order.get('symbol', '').lower())
        legs = order.get('legs') or []
        stop = next((x.get('stop_price') for x in legs if x.get('type') in ('stop', 'stop_limit')), None)
        return {'broker_order_id': order.get('id'), 'client_order_id': order.get('client_order_id'),
                'asset_code': code, 'asset_name': ASSET_NAMES.get(code, order.get('symbol')), 'symbol': order.get('symbol'),
                'direction': 'long' if order.get('side') == 'buy' else 'short', 'status': status,
                'entry_low': order.get('limit_price'), 'entry_high': order.get('limit_price'),
                'planned_entry': order.get('limit_price'), 'stop_price': stop, 'quantity': order.get('qty'),
                'filled_quantity': order.get('filled_qty'), 'setup_basis': 'Alpaca bracket',
                'created_at': order.get('created_at'), 'filled_at': order.get('filled_at')}

    def _display_position(self, position, orders):
        symbol = position.get('symbol')
        code = SYMBOL_CODES.get(symbol, symbol.lower())
        related = next((x for x in orders if x.get('symbol') == symbol and x.get('status') in ('pending', 'filled')), {})
        return {'asset_code': code, 'asset_name': ASSET_NAMES.get(code, symbol), 'symbol': symbol,
                'direction': 'long' if position.get('side') == 'long' else 'short', 'status': 'open',
                'entry_price': position.get('avg_entry_price'), 'last_price': position.get('current_price'),
                'initial_quantity': position.get('qty'), 'open_quantity': position.get('qty'),
                'stop_price': related.get('stop_price'), 'unrealized_pnl': position.get('unrealized_pl'),
                'market_value': position.get('market_value')}

    def _display_fill(self, fill):
        symbol = fill.get('symbol')
        code = SYMBOL_CODES.get(symbol, (symbol or '').lower())
        side = fill.get('side')
        return {'asset_code': code, 'asset_name': ASSET_NAMES.get(code, symbol), 'symbol': symbol,
                'direction': 'long' if side == 'buy' else 'short', 'fill_type': side or 'fill',
                'price': fill.get('price'), 'quantity': fill.get('qty'), 'realized_pnl': None,
                'filled_at': fill.get('transaction_time')}

    def _remote_gross(self, positions):
        return sum((abs(D(str(x.get('market_value') or 0))) for x in positions), D('0'))

    def _remote_equity(self, account, positions, initial=None):
        unrealized = sum((D(str(x.get('unrealized_pl') or 0)) for x in positions), D('0'))
        gross = self._remote_gross(positions)
        return {'cash_balance': D(str(account.get('cash') or 0)),
                'realized_pnl': D(str(account.get('equity') or 0)) - (initial if initial is not None else D(str(account.get('last_equity') or account.get('equity') or 0))) - unrealized,
                'unrealized_pnl': unrealized, 'market_value': gross, 'gross_exposure': gross,
                'total_equity': D(str(account.get('equity') or account.get('portfolio_value') or 0))}

    def _snapshot(self, account):
        remote = account['_alpaca']
        positions = self._client().positions()
        x = self._remote_equity(remote, positions, D(str(account['initial_cash'])))
        now = datetime.now().replace(second=0, microsecond=0)
        db.execute('INSERT INTO paper_equity_snapshot (account_id,snapshot_at,cash_balance,market_value,unrealized_pnl,'
                   'realized_pnl,total_equity,gross_exposure) VALUES (%s,%s,%s,%s,%s,%s,%s,%s) '
                   'ON DUPLICATE KEY UPDATE cash_balance=VALUES(cash_balance),market_value=VALUES(market_value),'
                   'unrealized_pnl=VALUES(unrealized_pnl),realized_pnl=VALUES(realized_pnl),'
                   'total_equity=VALUES(total_equity),gross_exposure=VALUES(gross_exposure)',
                   (account['account_id'], now, x['cash_balance'], x['market_value'], x['unrealized_pnl'],
                    x['realized_pnl'], x['total_equity'], x['gross_exposure']))
        return x

    def _safe_account(self, local, remote):
        return {'account_id': local['account_id'], 'account_name': local['account_name'],
                'account_number': remote.get('account_number'), 'status': remote.get('status'),
                'currency': remote.get('currency'), 'buying_power': remote.get('buying_power'),
                'trading_blocked': remote.get('trading_blocked'), 'account_blocked': remote.get('account_blocked')}

    @staticmethod
    def _parse_time(value):
        if not value:
            return None
        return value.replace('Z', '+00:00')[:26]
