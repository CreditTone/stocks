---
name: daily-allocation-synthesis
description: |
  当用户每日同步宏观、利率、股票、商品、行业经营、央行讲话和VIX数据，要求形成当前大周期判断及增配/减配清单时调用。它是汇总Skill，必须依赖前置分析；不在数据不足时给确定性满仓建议。
source_book: 《跨市场交易策略》约翰·墨菲
source_chapter: 全书综合
tags: [daily, allocation, synthesis]
related_skills:
  - slug: macro-cycle-regime
    relation: depends-on
  - slug: intermarket-confirmation
    relation: depends-on
  - slug: asset-top-bottom-sequence
    relation: depends-on
  - slug: relative-strength-allocation
    relation: depends-on
  - slug: sector-rotation-cycle
    relation: depends-on
  - slug: market-breadth-warning
    relation: depends-on
  - slug: dollar-commodity-regime
    relation: depends-on
  - slug: bond-stock-regime
    relation: depends-on
  - slug: vix-volatility-regime
    relation: depends-on
---

# 每日周期与资产配置综合

## R — 原文 (Reading)

> 重在掌握全局。
>
> — 约翰·墨菲，第1章“重在掌握全局”

## I — 方法论骨架 (Interpretation)

把每日数据分成状态、变化和异常三类，并交给各前置模块判断。日度数据更新证据，周度和月度决定主要配置，避免因噪声频繁轮动。最终报告必须同时包含周期环境、每类资产阶段、绝对/相对趋势、配置倾斜、置信度、反证条件和数据缺口。建议以增配/中性/减配表达，并受风险预算约束。

## A1 — 书中的应用 (Past Application)

### 案例 1: 2007综合判断
- **问题**: 房地产、零售、宽度、债券收益率和资产比率同时恶化。
- **方法论的使用**: 多个模块汇总后降低股票、提高防御和国债。
- **结论**: 该证据支持本方法论的阶段判断。
- **结果**: 避免单看指数新高。

### 案例 2: 2002—2003配置转换
- **问题**: 美元走弱、黄金商品转强，随后股票和早周期板块改善。
- **方法论的使用**: 分阶段从硬资产扩展到风险资产。
- **结论**: 该证据支持本方法论的阶段判断。
- **结果**: 捕捉资产配置转换而非一次性押注。

## A2 — 触发场景 (Future Trigger) ★

### 用户会在什么情境下需要这个 skill?

1. “这是今天的数据，判断周期和配置”
2. “哪些资产在见顶，哪些在见底”
3. “根据每天同步的数据更新仓位倾向”

### 语言信号

- “这是今天的数据，判断周期和配置”
- “哪些资产在见顶，哪些在见底”
- “根据每天同步的数据更新仓位倾向”

### 与相邻 skill 的区分

- 本Skill负责汇总前置模块，不替代各前置模块的证据分析；任何模块缺失都必须在报告中显式标记。
- 若只是查询价格或单个统计数据，不应激活；若要判断整体环境，应与 `macro-cycle-regime` 或 `intermarket-confirmation` 组合。

## E — 可执行步骤 (Execution)

1. **校验日期、单位、频率和缺失值**
   - 动作: 校验日期、单位、频率和缺失值，把输入映射到各前置Skill。
   - 完成标准: 形成可审计的结构化结果。

2. **汇总周期、跨市场确认、顶底顺序、相对强度、行业、宽度、股债、美元商品和VIX结果。**
   - 动作: 汇总周期、跨市场确认、顶底顺序、相对强度、行业、宽度、股债、美元商品和VIX结果。
   - 完成标准: 形成可审计的结构化结果。

3. **生成标准报告：环境、资产阶段、增配/中性/减配、置信度、反证、未来观察**
   - 动作: 生成标准报告：环境、资产阶段、增配/中性/减配、置信度、反证、未来观察，并记录版本。
   - 完成标准: 形成可审计的结构化结果。

## B — 边界 (Boundary) ★

### 不要在以下情况使用此 skill

- 数据不足或互相冲突时必须保持中性或低置信度。
- 输出是研究和配置倾斜，不承诺收益，也不替代个人风险承受能力。

### 作者在书中警告的失败模式

- 每天因一条讲话或一次价格波动大幅换仓；只给结论不保留证据和反证。

### 作者的盲点 / 时代局限

- 最终权重需结合用户期限、流动性、税务和最大回撤约束，原书没有完整覆盖。

### 容易混淆的邻近方法论

- 趋势确认不等于因果证明；相对强势不等于绝对收益；周期判断不等于精确择时。

## 相关 skills

- depends-on: [macro-cycle-regime, intermarket-confirmation, asset-top-bottom-sequence, relative-strength-allocation, sector-rotation-cycle, market-breadth-warning, dollar-commodity-regime, bond-stock-regime, vix-volatility-regime]
- contrasts-with: []
- composes-with: []

## 审计信息

- **验证通过**: V1 ✓ / V2 ✓ / V3 ✓
- **测试通过率**: 100%（静态结构与边界测试；行为测试集见 test-prompts.json）
- **蒸馏时间**: 2026-11-23
