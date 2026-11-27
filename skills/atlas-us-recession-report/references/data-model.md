# 数据模型与解释

## 主要表

- `risk_indicator_observation_current`：FRED最新时间序列，字段`series_id, observation_date, value, retrieved_at`。
- `risk_indicator_observation_vintage`：ALFRED历史版本，用于历史回测，不能在当前报告中混入旧版本。
- `market_volatility_daily`：VIX、VIX9D、VIX3M、VIX6M、VVIX、OVX、GVZ及期限结构。
- `us_bankruptcy_statistics`：季度破产数据，检查最新报告期，不足时标记过期。
- `shiller_market_valuation`：月度估值，必须检查`source_updated_at`。
- `sec_company_guidance`：管理层公开文件的关键词上下文，只能作为产业前瞻辅助证据。

## 核心FRED系列

- 政策和利率：`DFEDTARU,DFF,DGS2,DGS10,DGS30,T10Y2Y,T10Y3M,DFII10,WALCL`
- 通胀：`CPIAUCSL,CPILFESL,PCEPI,PCEPILFE,PPIFIS,T5YIE,T10YIE,T5YIFR`
- 信用：`BAMLC0A0CM,BAMLH0A0HYM2,BAMLH0A3HYC,NFCI,ANFCI,STLFSI4,BUSLOANS,TOTBKCR,DRTSCILM,DRTSCIS`
- 就业：`ICSA,IC4WSA,CCSA,UNRATE,PAYEMS,JTSJOL,SAHMREALTIME,TEMPHELPS`
- 实体经济：`INDPRO,TCU,RRSFS,PCEC96,HOUST,PERMIT,GDPC1,CFNAI,UMCSENT`

## 初始观察阈值（不是可靠预测模型）

- HY利差：低于300bp低风险；300—400bp观察；400—500bp风险上升；500—800bp高风险；超过800bp严重风险。
- 即使HY低于400bp，30—90日扩大100bp左右也应提示变化速度风险。
- 初请四周均值较52周低点上升20%以上是就业前置预警之一。
- 萨姆规则达到0.5主要用于衰退确认。
- NFCI大于0通常表示金融条件较历史平均偏紧；负值不代表所有信用层级都宽松。
- PMI、盈利预期或市场宽度缺失时，降低报告可信度，不可按零风险处理。

## 概率表达

若没有校准模型，只允许输出宽区间，并明确为分析者经验判断。例如：

- 当前已衰退：10%—20%；
- 未来6—12个月：25%—35%。

区间应由当期证据重新判断，不能机械沿用历史报告。
