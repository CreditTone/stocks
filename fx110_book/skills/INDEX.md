# 《跨市场交易策略》— Skill Index

> 共产出 **10** 个可执行 Skills。处理时间：2026-11-23。

## 关于这本书

- **作者**：约翰·墨菲（John J. Murphy）
- **原著出版期**：2010年代初，案例资料主要截至2012年前后
- **一句话主旨**：通过股票、债券、商品、外汇、行业与市场宽度的相互确认，识别周期和资金配置转换。
- **整书理解**：[BOOK_OVERVIEW.md](../BOOK_OVERVIEW.md)

## Skill 列表

### 周期与跨市场
- [macro-cycle-regime](./macro-cycle-regime/SKILL.md) — 多维宏观周期环境。
- [intermarket-confirmation](./intermarket-confirmation/SKILL.md) — 跨资产确认与背离。
- [asset-top-bottom-sequence](./asset-top-bottom-sequence/SKILL.md) — 顶底证据链完成度。
- [bond-stock-regime](./bond-stock-regime/SKILL.md) — 股债与利率含义。
- [dollar-commodity-regime](./dollar-commodity-regime/SKILL.md) — 美元、商品和黄金。

### 市场结构与配置
- [relative-strength-allocation](./relative-strength-allocation/SKILL.md) — 绝对与相对趋势配置。
- [sector-rotation-cycle](./sector-rotation-cycle/SKILL.md) — 行业轮动和资本周期。
- [market-breadth-warning](./market-breadth-warning/SKILL.md) — 市场参与度和背离。
- [vix-volatility-regime](./vix-volatility-regime/SKILL.md) — 波动率积累、扩张、恐慌和回落。
- [daily-allocation-synthesis](./daily-allocation-synthesis/SKILL.md) — 每日综合报告。

## 引用图

```mermaid
graph LR
  IC[intermarket-confirmation] --> AT[asset-top-bottom-sequence]
  IC --> RS[relative-strength-allocation]
  IC --> BS[bond-stock-regime]
  IC --> DC[dollar-commodity-regime]
  MC[macro-cycle-regime] --> SR[sector-rotation-cycle]
  RS --> SR
  MB[market-breadth-warning] --> VX[vix-volatility-regime]
  IC --> VX
  AT --> DA[daily-allocation-synthesis]
  SR --> DA
  BS --> DA
  DC --> DA
  VX --> DA
  MC --> DA
  RS --> DA
  MB --> DA
```

## 推荐学习顺序

1. `intermarket-confirmation`
2. `macro-cycle-regime`
3. `market-breadth-warning`
4. `relative-strength-allocation`
5. `asset-top-bottom-sequence`
6. `bond-stock-regime` 与 `dollar-commodity-regime`
7. `sector-rotation-cycle`
8. `vix-volatility-regime`
9. `daily-allocation-synthesis`

## 审计轨迹

- [候选单元池](../candidates/)
- [三重验证](../verified.md)
- [淘汰候选](../rejected/)
- [整书理解](../BOOK_OVERVIEW.md)
