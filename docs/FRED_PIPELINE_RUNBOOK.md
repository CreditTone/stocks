# FRED / ALFRED 抓取、清洗与运维手册

> 最后验证日期：2026-11-23（Asia/Shanghai）  
> 数据库：MySQL `macro_data`  
> 抓取项目：`/Users/stephen/maxcrawler`  
> 数据建模项目：`/Users/stephen/stocks`

## 1. 目标与分层

整个数据链路分为三层，禁止把职责混在一起：

```text
FRED / ALFRED API
        ↓ Scrapy Spider
原始标准化层 economic_*
        ↓ SQL ETL / Stored Procedure
业务宽表层 macro_*
        ↓ 周期模型（后续）
周期状态、拐点、资产配置和风险信号
```

### 1.1 原始标准化层

- `economic_series`：FRED Series 元数据。
- `economic_observation_current`：每个 Series/观察日期的最新修订值。
- `economic_observation_vintage`：ALFRED 历史版本和修订有效期。
- `economic_release_event`：官方 Release 发布日历。
- `data_source`、`economic_category`：配置和字典。
- `ingestion_run`：预留抓取审计层，目前尚未由 Spider 自动维护。
- `economic_release_measure`：预留实际值、前值、预期值和惊喜值；FRED 本身通常不提供市场一致预期。

原始层必须保留，不能因为业务表已生成就删除。原始层用于追溯、重算、修订分析和避免回测数据穿越。

### 1.2 业务宽表层

当前已经建立：

1. `macro_interest_rate`
2. `macro_inflation`
3. `macro_labor_market`
4. `macro_economic_activity`
5. `macro_financial_condition`
6. `macro_money_credit`

业务表来源为 `economic_observation_current`，因此代表“当前最新修订口径”，适用于当前周期判断，不应直接用于严格的历史时点回测。

## 2. 本地运行环境

### 2.1 MySQL

```text
Host: 127.0.0.1
Port: 3306
Database: macro_data
User: root
```

本地开发密码不要提交到 Git。命令示例中应优先使用 MySQL 配置文件或环境变量。

健康检查：

```bash
brew services list | rg mysql
mysqladmin -h 127.0.0.1 -P 3306 -u root -p ping
mysql -h 127.0.0.1 -P 3306 -u root -p -e "SELECT VERSION();"
```

### 2.2 FRED API Key

Spider 按以下顺序读取：

1. `-a api_key=...`
2. 环境变量 `FRED_API_KEY`
3. 都没有则启动失败

推荐：

```bash
export FRED_API_KEY='新申请的密钥'
```

不要把 Key 写入代码、SQL、日志、Git 或运维文档。曾经在聊天或日志中暴露过的 Key 应立即在 FRED 后台轮换。

## 3. 数据库文件

```text
database/migrations/001_create_fred_schema.sql
database/migrations/002_create_macro_business_tables.sql
database/seeds/001_fred_core_series.sql

database/transforms/001_refresh_macro_interest_rate.sql
database/transforms/002_refresh_macro_inflation.sql
database/transforms/003_refresh_macro_labor_market.sql
database/transforms/004_refresh_macro_economic_activity.sql
database/transforms/005_refresh_macro_financial_condition.sql
database/transforms/006_refresh_macro_money_credit.sql
database/transforms/007_refresh_all_macro_business_tables.sql
```

初始化顺序：

```bash
mysql -u root -p < database/migrations/001_create_fred_schema.sql
mysql -u root -p < database/seeds/001_fred_core_series.sql
mysql -u root -p < database/migrations/002_create_macro_business_tables.sql
for f in database/transforms/*.sql; do mysql -u root -p < "$f"; done
```

注意：前6个 transform 文件在创建存储过程后会执行一次全量刷新；第7个文件只创建统一入口。

## 4. 四个 Spider

| 顺序 | Spider | 目标表 | 职责 |
|---|---|---|---|
| 1 | `fred_economic_series` | `economic_series` | Series 元数据 |
| 2 | `fred_economic_observation_current` | `economic_observation_current` | 当前最新观测值 |
| 3 | `fred_economic_observation_vintage` | `economic_observation_vintage` | ALFRED 历史版本 |
| 4 | `fred_economic_release_event` | `economic_release_event` | Release 发布日期 |

共同特性：

- 默认 `mode=full`。
- 支持 `mode=incremental`。
- 单并发、1秒下载间隔、政府API默认不走代理。
- 写入使用现有 `MysqlTwistedPipline`。
- SQL采用唯一键 + `ON DUPLICATE KEY UPDATE`，重复运行幂等。
- Maxcrawler 仍运行 Python 3.6，禁止使用仅新版本Python支持的语法。

## 5. Spider 运行方式

进入：

```bash
cd /Users/stephen/maxcrawler
```

### 5.1 Series 元数据

首次全量：

```bash
scrapy crawl fred_economic_series
```

指定Series刷新：

```bash
scrapy crawl fred_economic_series \
  -a mode=incremental \
  -a series_ids=PPIFIS
```

FRED元数据接口没有可靠的 changed-since 过滤。增量模式不传 `series_ids` 时，仍会幂等刷新全部配置Series。

### 5.2 当前观测值

首次全量：

```bash
scrapy crawl fred_economic_observation_current
```

每日增量（默认回看90天）：

```bash
scrapy crawl fred_economic_observation_current -a mode=incremental
```

显式窗口：

```bash
scrapy crawl fred_economic_observation_current \
  -a mode=incremental \
  -a observation_start=2026-08-01 \
  -a observation_end=2026-11-23
```

### 5.3 Vintage 历史版本

首次/全量：

```bash
scrapy crawl fred_economic_observation_vintage
```

每日增量（默认Realtime回看30天，Observation仍从历史起点开始）：

```bash
scrapy crawl fred_economic_observation_vintage -a mode=incremental
```

之所以不能把 `observation_start` 也限制为30天，是因为最近发生的修订可能修改多年以前的观察期。

### 5.4 Release 日历

首次全量：

```bash
scrapy crawl fred_economic_release_event
```

每日增量：

```bash
scrapy crawl fred_economic_release_event -a mode=incremental
```

同一个Release可对应多个Series，Spider先请求33个Series的Release，再按 `fred_release_id` 去重抓Release Dates。因此33个Series最终只有15个Release属于正常现象。

## 6. 已确认的重要坑和处理办法

### 6.1 最终需求PPI的Series ID

错误ID：

```text
PPIFD1
```

正确ID：

```text
PPIFIS
```

错误ID会产生HTTP 400。配置、种子SQL和数据库均应使用 `PPIFIS`。

### 6.2 FRED Vintage JSON最多2,000个Vintage日期

以下13个日度市场Series的全历史Vintage日期超过2,000，FRED会直接返回HTTP 400：

```text
DFF
DGS2,DGS5,DGS10,DGS30
DFII5,DFII10,DFII30
T10Y2Y,T10Y3M
T5YIE,T10YIE,T5YIFR
```

典型错误：

```text
There are 5155 vintage dates ... This exceeds the maximum number
of vintage dates allowed for this file type (2000).
```

处理原则：

- 这13个Series保留在 `economic_observation_current`。
- Vintage Spider默认主动跳过，不再发出必然失败的请求。
- 显式传入时输出WARNING并跳过。
- 如果显式参数全部属于排除列表，Spider零请求正常结束。
- 不要简单按Realtime日期分块抓 `output_type=1`，FRED可能裁剪 `realtime_start/realtime_end`，制造假的版本边界。

### 6.3 Vintage数据量非常大

2026-11-23首次全量结果：

```text
成功Series：20
记录数：2,672,970
```

其中NFCI、ANFCI、STLFSI4等Series会产生大量版本区间。全量前要确认磁盘、MySQL表空间和日志空间。

### 6.4 FRED缺失值

FRED原始缺失值是：

```text
.
```

写库规则：

```text
value       = NULL
value_text  = '.'
is_missing  = 1
```

绝不能把缺失值写为0；0是真实经济含义，NULL才表示无观测。

### 6.5 日频、周频、月频不能随意填充

业务表以 `observation_date` 为主键，保留原始发布日期/观察日期：

- 日频利率只在对应交易日有值。
- 周频NFCI只在周度日期有值。
- 月频CPI/PCE只在月度观察期有值。

当前业务ETL不做前向填充和线性插值。需要“截至某日最近值”时，应在模型查询层明确使用As-Of Join，而不是污染业务事实表。

### 6.6 周频同比不能用12个月日期直接连接

`TOTBKCR`为周频。若使用：

```sql
DATE_SUB(observation_date, INTERVAL 12 MONTH)
```

可能因为星期错位找不到上年同期。当前使用：

```sql
DATE_SUB(observation_date, INTERVAL 364 DAY)
```

即52周同比。

### 6.7 PAYEMS不是“新增非农”

`PAYEMS`原值是非农就业总人数。新增非农必须计算：

```text
本月PAYEMS - 上月PAYEMS
```

结果写入 `macro_labor_market.nonfarm_payrolls_change`。

### 6.8 日志量过大

当前Pipeline/项目日志配置会为大量Item产生DEBUG/INFO日志。首次全量曾出现约267万条Item同时对应约267万条DEBUG和INFO日志。数据正确，但会造成：

- 磁盘占用增大；
- 控制台噪声；
- 全量任务变慢。

后续应将逐Item成功日志降为关闭或采样，只保留Series级进度、错误和最终Stats。

## 7. 业务表字段与计算口径

### 7.1 利率

映射：

```text
DFF/FEDFUNDS → 联邦基金利率
DGS2/5/10/30 → 国债收益率
T10Y2Y/T10Y3M → 期限利差
DFII5/10/30 → TIPS实际利率
T5YIE/T10YIE/T5YIFR → 通胀预期
```

倒挂标记：利差小于0时为1。

### 7.2 通胀

```text
环比% = (本期指数 / 上月指数 - 1) × 100
同比% = (本期指数 / 去年同期指数 - 1) × 100
```

数据库百分比统一存“百分数”：`3.25`表示3.25%，不是0.0325。

### 7.3 就业

- 新增非农：PAYEMS月差。
- 非农年度变化：PAYEMS与12个月前之差。
- JOLTS月度/年度变化：人数差，不是百分比。

### 7.4 经济活动

- INDPRO计算环比、同比百分比。
- TCU计算月度/年度百分点变化。

### 7.5 金融条件

```text
high_yield_ig_spread = BAMLH0A0HYM2 - BAMLC0A0CM
```

### 7.6 货币和信贷

- M2：月环比、12个月同比。
- 银行信贷：7天周环比、364天（52周）同比。

## 8. ETL调用

全量：

```sql
CALL refresh_all_macro_business_tables('1900-01-01');
```

默认增量（NULL等价于最近90天）：

```sql
CALL refresh_all_macro_business_tables(NULL);
```

显式90天：

```sql
CALL refresh_all_macro_business_tables(DATE_SUB(CURDATE(), INTERVAL 90 DAY));
```

单表：

```sql
CALL refresh_macro_interest_rate(DATE_SUB(CURDATE(), INTERVAL 90 DAY));
```

ETL使用 `INSERT ... SELECT ... ON DUPLICATE KEY UPDATE`；重复执行不会增加重复主键记录。

## 9. 推荐每日调度顺序

```text
1. fred_economic_series（可低频，例如每周；或显式Series）
2. fred_economic_observation_current -a mode=incremental
3. fred_economic_observation_vintage -a mode=incremental
4. fred_economic_release_event -a mode=incremental
5. CALL refresh_all_macro_business_tables(NULL)
6. 数据质量检查
7. 周期和资产配置信号计算
```

只有前置Spider成功后才执行ETL。建议调度器记录每步退出码，并在HTTP错误、MySQL错误、Series覆盖率下降时告警。

## 10. 验收SQL

### 10.1 Series元数据

```sql
SELECT COUNT(*) total,
       SUM(fred_last_updated_at IS NOT NULL) fetched,
       SUM(fred_last_updated_at IS NULL) unfetched
FROM economic_series;
```

期望：`33 / 33 / 0`。

### 10.2 当前值覆盖率

```sql
SELECT COUNT(*) total_rows,
       COUNT(DISTINCT series_id) series_count,
       MIN(observation_date), MAX(observation_date),
       SUM(value IS NULL) null_values
FROM economic_observation_current;
```

首次验证快照：174,760条、33个Series。

### 10.3 Vintage覆盖率

```sql
SELECT COUNT(*) total_rows,
       COUNT(DISTINCT series_id) series_count,
       MIN(realtime_start), MAX(realtime_start)
FROM economic_observation_vintage;
```

默认预期20个支持Vintage的Series。

### 10.4 Release日历

```sql
SELECT COUNT(*) total_rows,
       COUNT(DISTINCT fred_release_id) release_count,
       MIN(release_date), MAX(release_date)
FROM economic_release_event;
```

首次验证快照：20,387条、15个Release。

### 10.5 重复检查

```sql
SELECT series_id, observation_date, COUNT(*) c
FROM economic_observation_current
GROUP BY series_id, observation_date
HAVING COUNT(*) > 1;

SELECT series_id, observation_date, realtime_start, COUNT(*) c
FROM economic_observation_vintage
GROUP BY series_id, observation_date, realtime_start
HAVING COUNT(*) > 1;
```

都应返回空集。

### 10.6 业务表行数

```sql
SELECT 'macro_interest_rate', COUNT(*) FROM macro_interest_rate
UNION ALL SELECT 'macro_inflation', COUNT(*) FROM macro_inflation
UNION ALL SELECT 'macro_labor_market', COUNT(*) FROM macro_labor_market
UNION ALL SELECT 'macro_economic_activity', COUNT(*) FROM macro_economic_activity
UNION ALL SELECT 'macro_financial_condition', COUNT(*) FROM macro_financial_condition
UNION ALL SELECT 'macro_money_credit', COUNT(*) FROM macro_money_credit;
```

## 11. 当前已验证快照（2026-11-23）

```text
economic_series:                 33 Series完整元数据
economic_observation_current:    174,760行 / 33 Series
economic_observation_vintage:  2,672,970行 / 20 Series
economic_release_event:           20,387行 / 15 Releases

macro_interest_rate:              26,441行
macro_inflation:                     958行
macro_labor_market:                1,054行
macro_economic_activity:           1,294行
macro_financial_condition:         3,553行
macro_money_credit:                3,532行
```

这些数字是验收快照，不应在未来增量运行后被当成固定断言；真正固定的质量规则是Series覆盖、唯一键无重复、日期持续推进、Item数量与成功写入数量一致。

## 12. 后续建设

1. 为Spider接入 `ingestion_run`，记录请求、状态、行数、错误和响应哈希。
2. 降低逐Item日志量。
3. 建立Point-in-Time业务查询层，使用Vintage数据进行无未来函数回测。
4. 补充官方发布时间（BLS、BEA、Federal Reserve），因为FRED Release Dates通常只有日期。
5. 接入市场一致预期，填充 `economic_release_measure`。
6. 接入股票、行业、商品、美元、VIX和企业订单，形成完整周期及资产配置模型。
7. 建立数据质量告警：Series缺失、日期停更、异常NULL率、HTTP非200、记录数突变。
