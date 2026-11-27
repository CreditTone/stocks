# SEC Company Facts Spider

`sec_company_fact`只抓纳斯达克100公司，通过SEC Company Facts API读取XBRL事实。

数据经`sec_metric_mapping`标准化后直接写入：

- `sec_company_financial_metric`
- `sec_company_inventory_signal`
- `sec_company_demand_signal`
- `sec_capex_cycle_signal`
- `sec_industry_cycle_signal`

Python处理器负责标签优先级、周期分类、同比、库存/需求/资本开支信号和行业汇总。较低优先级XBRL标签不会覆盖较高优先级指标。

Spider不保存Company Facts原始JSON，不调用外部清洗SQL。重复抓取按公司、指标、报告期幂等更新。
