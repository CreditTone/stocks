# CFTC持仓Spider

## Spider

- `cftc_tff_position`：金融期货交易者分类。
- `cftc_disaggregated_position`：商品期货交易者分类。

两者支持：

```bash
scrapy crawl cftc_tff_position -a mode=full
scrapy crawl cftc_tff_position -a mode=incremental -a lookback_days=28
```

## 直接业务写入

Spider只解析标准化字段，并调用Python处理器，不保存CFTC原始行、不生成`_sql`，也不在结束时执行SQL文件。

处理器幂等写入：

1. `cftc_positioning`：多空仓位、净仓位、周变化；
2. `cftc_positioning_extreme`：52周、3年、5年百分位和Z-score；
3. `cftc_position_signal`：拥挤和资金流信号；
4. `cftc_positioning_trend`：4周、13周、26周净仓变化、极端持续周数和转折；
5. `cftc_price_position_signal`：持仓与价格确认、背离、回补和清算信号。

合约通过`cftc_contract_reference`映射到统一`asset_code`。未配置映射的合约会跳过，不写入业务表。

## 价格确认

`market_price_daily`写入每根日K后，会查找对应资产最近的CFTC报告日并重新计算价格确认。报告日价格取报告日及之前7日内的最新收盘价，收益率按CFTC周序列计算1周、4周、12周变化。

所有写入均使用业务主键进行`ON DUPLICATE KEY UPDATE`，相同日期重复抓取不会累加或重复生成记录。

## 数据源与403处理

生产服务器不再调用Socrata的`publicreporting.cftc.gov/resource/*.json`接口。该接口会对服务器出口返回403。

Spider改用CFTC官网年度历史ZIP：

```text
https://www.cftc.gov/files/dea/history/fut_fin_txt_YYYY.zip
https://www.cftc.gov/files/dea/history/fut_disagg_txt_YYYY.zip
```

增量运行只下载日期窗口涉及的年度ZIP，并在解压CSV后按报告日期过滤。跨年窗口最多下载两个年度文件；同一主键仍为幂等更新。
