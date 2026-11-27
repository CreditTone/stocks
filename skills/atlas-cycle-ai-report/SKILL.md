---
name: atlas-cycle-ai-report
description: 为Atlas Cycle网站直接读取爬虫原始数据，运用FX110书中经验生成并写入“AI宏观分析”和“AI操作方向”。当用户说“跑AI周期分析”“更新AI宏观分析”或要求AI脱离系统评分研判周期时使用。
---

# Atlas Cycle AI Report

目标是让AI像宏观研究员一样阅读原始证据，再运用书中的跨市场经验形成判断。量化报告只负责网页和独立对照，不能成为AI结论的输入或锚点。

## 数据原则

只允许读取爬虫原始层：

- FRED `economic_observation_current`及系列元数据；
- 美联储会议、SEP、讲话和日历原文；
- 财政部现金余额和拍卖原始记录；
- CFTC TFF/Disaggregated原始多空持仓；
- SEC Company Facts原始财务事实；
- 市场日线OHLCV原始价格。

不得读取或引用以下派生结果：

- `global_cycle_report.report_json`中的周期名称、维度评分、资产评分和总结；
- `macro_*`业务表的派生同比、环比或规则标签；
- `fed_policy_*`、`cftc_position_signal`、`cftc_positioning_extreme`、`sec_*_signal`；
- 系统生成的MACD、RSI、setup、做多/做空排名和回测象限。

AI可以从原始时间序列自行计算同比、环比、收益率、均线、变化率、净持仓及历史位置，但必须说明计算窗口。禁止先看系统结论再寻找证据。

## 工作流

1. 确保当日报告行存在；若不存在，调用`POST /api/report/refresh`，但不要读取其结论。
2. 导出原始证据：

```bash
./.venv/bin/python tools/run_ai_cycle_analysis.py --date YYYY-MM-DD --output /tmp/atlas_cycle_raw_input.json
```

3. 阅读原始数据和以下经验Skill：
   - `fx110_book/skills/macro-cycle-regime/SKILL.md`
   - `fx110_book/skills/asset-top-bottom-sequence/SKILL.md`
   - `fx110_book/skills/intermarket-confirmation/SKILL.md`
   - 需要时补充`bond-stock-regime`、`dollar-commodity-regime`、`sector-rotation-cycle`、`vix-volatility-regime`。
4. 独立形成假设并尝试证伪：先写增长、通胀、政策、信用、财政流动性和市场价格各自表达了什么，再判断它们共同对应的周期环境。
5. 生成：
   - `/tmp/atlas_macro_analysis.md`
   - `/tmp/atlas_operation_direction.md`
6. 写回数据库并验证：

```bash
./.venv/bin/python tools/run_ai_cycle_analysis.py \
  --date YYYY-MM-DD --save \
  --macro-file /tmp/atlas_macro_analysis.md \
  --direction-file /tmp/atlas_operation_direction.md \
  --model codex-raw-evidence
```

## 输出要求

### AI宏观分析

依次写：独立结论、原始证据链、跨市场矛盾、周期阶段、未来验证条件、失效条件和数据缺口。引用具体日期与原始值，区分事实、计算和推断。不得出现“系统评分”“模型给分”“量化报告认为”等表述。

### AI操作方向

依次写：价格与资金顺序、跨市场确认/背离、适合的操作节奏、偏多/偏空/等待品类、观察条件和失效条件。方向来自书中经验与原始价格/持仓关系，不复制网页候选排名和规则入场区。若需要技术位置，AI从OHLCV独立计算并注明方法。

## 边界

- 不自动下单，不修改模拟账户和规则引擎。
- 不把书中历史案例当作当前事实。
- 原始数据不足、代理符号异常或不同市场价格尺度不一致时必须明确写“无法确认”。
- 若AI结论与网页量化结论冲突，保持AI独立结论；可在完成后另行对照，但不得反向改写AI判断。
