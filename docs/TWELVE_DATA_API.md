# Twelve Data 按需行情与技术指标封装

本模块用于实时/按需查询股票、ETF、黄金、外汇和数字货币的 K 线及技术指标，**不将 K 线写入 MySQL**。

## 文件

- `market_data/twelve_data.py`：无第三方依赖的 Python 3.6+ 客户端。
- `tools/twelve_data_query.py`：命令行查询工具。
- `tests/test_twelve_data.py`：请求参数、重试、缓存、错误处理测试。

## 配置 API Key

在 Twelve Data 控制台申请 API Key 后，只放在环境变量中，不要提交到 Git：

```bash
export TWELVE_DATA_API_KEY='你的 API Key'
```

也可以在代码中显式传入，但不建议硬编码：

```python
from market_data import TwelveDataClient

client = TwelveDataClient(api_key='...')
```

## Python 用法

### 查询可用品种

```python
all_commodities = client.commodities(outputsize=100)
precious_metals = client.commodities(category='Precious Metal')
energy = client.commodities(category='Energy Resource')
gold = client.commodities(symbol='XAU/USD')
```

返回的 `data` 中包含可用于 `time_series()` 和技术指标接口的 `symbol`。

### 日、周、月 K 线

```python
from market_data import TwelveDataClient

client = TwelveDataClient(cache_ttl=300)

qqq_week = client.time_series('QQQ', interval='1week', outputsize=200)
gold_month = client.time_series('XAU/USD', interval='1month', outputsize=120)
btc_day = client.time_series('BTC/USD', interval='1day', outputsize=365)
```

支持的周期：

```text
1min, 5min, 15min, 30min, 45min,
1h, 2h, 4h, 8h,
1day, 1week, 1month
```

也可以指定日期范围：

```python
bars = client.time_series(
    'QQQ',
    interval='1day',
    start_date='2025-01-01',
    end_date='2026-11-24',
    outputsize=5000,
)
```

### MACD、RSI 等服务端指标

```python
macd = client.macd('QQQ', interval='1week', outputsize=200)
rsi = client.rsi('QQQ', interval='1week', time_period=14)
bbands = client.bbands('XAU/USD', interval='1month', time_period=20, sd=2)
atr = client.atr('BTC/USD', interval='1day', time_period=14)
adx = client.adx('QQQ', interval='1week', time_period=14)
ma = client.ma('QQQ', interval='1week', time_period=40, ma_type='SMA')
```

未封装成快捷方法的 Twelve Data 指标，可以通过通用入口直接查询：

```python
supertrend = client.indicator(
    'supertrend', 'QQQ', interval='1day', time_period=10, multiplier=3
)
```

### 一次生成分析数据包

```python
result = client.analyze(
    'QQQ',
    interval='1week',
    outputsize=200,
    indicators=[
        'macd',
        {'name': 'rsi', 'time_period': 14},
        {'name': 'bbands', 'time_period': 20, 'sd': 2},
        {'name': 'adx', 'time_period': 14},
    ],
)

latest_bar = client.latest(result['bars'])
latest_rsi = client.latest(result['indicators']['rsi'])
```

`analyze()` 会分别请求 K 线及各指标。例如 K 线 + MACD + RSI 共发出 3 个 API 请求，并分别消耗 credits。

## 命令行用法

```bash
python tools/twelve_data_query.py QQQ \
  --interval 1week \
  --indicator macd \
  --indicator rsi:time_period=14
```

黄金月线，只输出最新一条：

```bash
python tools/twelve_data_query.py XAU/USD \
  --interval 1month \
  --indicator bbands:time_period=20,sd=2 \
  --latest-only
```

BTC 日线：

```bash
python tools/twelve_data_query.py BTC/USD \
  --interval 1day \
  --indicator macd \
  --indicator rsi \
  --indicator atr
```

只查指标、不重复返回 K 线：

```bash
python tools/twelve_data_query.py QQQ --no-bars --indicator rsi
```

## 行为说明

- API 返回的价格和指标字符串会转换为 `float`，成交量转换为 `int`。
- HTTP 429、5xx 和网络错误会指数退避重试。
- Twelve Data 的 JSON 错误会抛出 `TwelveDataAPIError`。
- `cache_ttl` 是进程内缓存，适合短期重复查询；进程退出即失效。
- `last_response_headers` 保存最近一次真实 HTTP 响应头，可用于查看平台返回的额度相关字段。
- 日、周、月数据使用交易所本地时间；这些周期下 `timezone` 参数会被 API 忽略。
- 最新一根日/周/月 K 线可能尚未收盘。周期判断时应区分“进行中的 K 线”和“已完成 K 线”。
- 默认 `adjust='splits'`，股票价格按拆股调整。若要原始价格可传 `adjust='none'`。

## 测试

```bash
python3 -m unittest discover -s tests -v
python3 -m py_compile market_data/*.py tools/twelve_data_query.py
```

## 纳斯达克100成分股批量查询

项目内置了当前跟踪的纳斯达克100成分股列表。指数包含100家公司、101只证券，原因是 Alphabet 的 `GOOG` 和 `GOOGL` 两种股份类别均为指数成分。

```python
from market_data import NASDAQ_100_TICKERS, TwelveDataClient

client = TwelveDataClient(cache_ttl=300)

# 全部成分股日K；Twelve Data批量接口一次最多支持120个代码。
bars = client.nasdaq_100_time_series(
    interval='1day',
    outputsize=260,
)

# 全部成分股RSI
rsi = client.nasdaq_100_indicator(
    'rsi',
    interval='1week',
    outputsize=100,
    time_period=14,
)

# 任意股票子集也支持批量查询
subset = client.time_series(
    ['NVDA', 'AAPL', 'MSFT', 'AMZN', 'META'],
    interval='1week',
    outputsize=200,
)
```

命令行批量查询：

```bash
python tools/twelve_data_query.py NASDAQ100 \
  --interval 1week \
  --outputsize 100 \
  --indicator macd \
  --indicator rsi \
  --latest-only
```

注意：批量HTTP请求不等于只消耗1个credit。Twelve Data通常按请求中的品种数及接口权重计算用量；纳指100全量K线加多个指标可能很快消耗免费套餐额度。
