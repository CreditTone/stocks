# 每日数据输入模板

```yaml
date: YYYY-MM-DD
market_close_timezone: Asia/Shanghai

rates:
  policy_rates: []
  sovereign_yields:
    US_3M: null
    US_2Y: null
    US_10Y: null
    US_30Y: null
    CN_2Y: null
    CN_10Y: null
  real_yields: []
  breakeven_inflation: []
  credit_spreads: []

central_banks:
  fed_dot_plot: null
  meeting_changes: []
  speeches:
    - speaker: null
      stance: hawkish|neutral|dovish
      growth_view: null
      inflation_view: null
      notable_change: null

macro:
  growth: []
  inflation: []
  employment: []
  liquidity_credit: []

markets:
  equities: []
  equity_sectors: []
  bonds: []
  fx: []
  commodities: []
  gold_silver: []

breadth:
  advance_decline: null
  pct_above_200dma: null
  new_highs_lows: null
  equal_weight_vs_cap_weight: null

volatility:
  VIX_spot: null
  VIX_futures_1_6m: []
  VVIX: null
  realized_volatility: null
  MOVE: null

industry_fundamentals:
  - industry: null
    company: null
    orders: null
    demand: null
    inventory: null
    utilization: null
    pricing: null
    capex: null
    guidance_change: null

notes:
  data_gaps: []
  one_off_events: []
```

## 输入纪律

- 所有数据带日期、单位、频率和来源。
- 区分存量、增量、同比、环比和年化。
- 官员讲话保留“相对上次是否改变”，避免只摘取一句话。
- 公司订单应区分已签订单、意向订单、积压订单和实际交付。
