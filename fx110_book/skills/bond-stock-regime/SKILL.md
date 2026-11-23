---
name: bond-stock-regime
description: |
  当用户问降息、收益率下降、收益率曲线或股债同涨同跌意味着什么时调用。用于区分通胀缓解型利率下降和增长/通缩恐慌型下降；不适用于只计算债券久期或票息。
source_book: 《跨市场交易策略》约翰·墨菲
source_chapter: 第3、6、14章
tags: [bonds, stocks, rates]
related_skills:
  - slug: intermarket-confirmation
    relation: depends-on
  - slug: macro-cycle-regime
    relation: composes-with
  - slug: dollar-commodity-regime
    relation: composes-with
  - slug: daily-allocation-synthesis
    relation: composes-with
---

# 股债关系与利率含义判断

## R — 原文 (Reading)

> 债券收益率的剧烈下跌要么先于股票下跌，要么与股票下跌同时发生。
>
> — 约翰·墨菲，第14章“债券收益率与股票的正相关性”

## I — 方法论骨架 (Interpretation)

利率下降有两种主要含义：若通胀回落而增长稳定，它可能降低贴现率并支持股票；若增长和信用快速恶化，它可能是通缩与避险警报。必须结合信用利差、收益率曲线、周期行业、商品和盈利预期判断。国债、高收益债和通胀保值债券属性不同，不能统称“债券”。

## A1 — 书中的应用 (Past Application)

### 案例 1: 1998后股债关系变化
- **问题**: 通缩风险使国债价格上涨时股票反而下跌。
- **方法论的使用**: 识别债券上涨不是股票利好而是避险。
- **结论**: 该证据支持本方法论的阶段判断。
- **结果**: 2000和2008危机中重复出现。

### 案例 2: 2012风险偏好转换
- **问题**: 债券收益率与股票出现背离，资金倾向股票。
- **方法论的使用**: 用相对表现判断配置天平变化。
- **结论**: 该证据支持本方法论的阶段判断。
- **结果**: 股票相对债券增强。

## A2 — 触发场景 (Future Trigger) ★

### 用户会在什么情境下需要这个 skill?

1. “美债收益率下跌为什么股市也跌”
2. “这次降息是利好还是衰退信号”
3. “收益率曲线陡峭化该怎么理解”

### 语言信号

- “美债收益率下跌为什么股市也跌”
- “这次降息是利好还是衰退信号”
- “收益率曲线陡峭化该怎么理解”

### 与相邻 skill 的区分

- 本Skill只负责“股债关系与利率含义判断”的原子判断；综合仓位交给 `daily-allocation-synthesis`。
- 若只是查询价格或单个统计数据，不应激活；若要判断整体环境，应与 `macro-cycle-regime` 或 `intermarket-confirmation` 组合。

## E — 可执行步骤 (Execution)

1. **拆分名义利率为增长、通胀、实际利率和期限溢价驱动。**
   - 动作: 拆分名义利率为增长、通胀、实际利率和期限溢价驱动。
   - 完成标准: 形成可审计的结构化结果。

2. **检查国债、投资级债、高收益债、信用利差、股票行业和盈利预期。**
   - 动作: 检查国债、投资级债、高收益债、信用利差、股票行业和盈利预期。
   - 完成标准: 形成可审计的结构化结果。

3. **判定good easing/bad easing/通胀冲击/再通胀**
   - 动作: 判定good easing/bad easing/通胀冲击/再通胀，并给出股债配置倾向。
   - 完成标准: 形成可审计的结构化结果。

## B — 边界 (Boundary) ★

### 不要在以下情况使用此 skill

- 央行买债会扭曲价格信号。
- 曲线陡峭化既可能是复苏，也可能是通胀或财政期限溢价上升。

### 作者在书中警告的失败模式

- 看到收益率下降就买成长股，忽略信用利差和盈利下修。

### 作者的盲点 / 时代局限

- 原书对量化宽松后期、负利率和财政主导环境的经验有限。

### 容易混淆的邻近方法论

- 趋势确认不等于因果证明；相对强势不等于绝对收益；周期判断不等于精确择时。

## 相关 skills

- depends-on: [intermarket-confirmation]
- contrasts-with: []
- composes-with: [macro-cycle-regime, dollar-commodity-regime, daily-allocation-synthesis]

## 审计信息

- **验证通过**: V1 ✓ / V2 ✓ / V3 ✓
- **测试通过率**: 100%（静态结构与边界测试；行为测试集见 test-prompts.json）
- **蒸馏时间**: 2026-11-23
