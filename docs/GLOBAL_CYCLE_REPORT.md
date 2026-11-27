# 全球周期报告网站

## 定位

每天把宏观、利率、通胀、就业、金融条件、货币信贷、Fed政策、财政部流动性、CFTC仓位和SEC公司经营数据，压缩为一个可审计的周期判断。

核心原则：

1. 增长与通胀决定主象限；
2. 流动性、政策脉冲、信用风险用于修正；
3. CFTC仓位只做拥挤度修正，不替代基本面；
4. 每个评分展示底层证据、日期和数据新鲜度；
5. 输出“关注方向”，不承诺确定性和收益。

## 启动

```bash
python3 -m venv .venv
./.venv/bin/pip install -r requirements-cycle-report.txt
mysql -u root -p123456 < database/migrations/012_create_global_cycle_report.sql
./.venv/bin/python -m cycle_report.app
```

打开：`http://127.0.0.1:8088`

## 每日定时生成

爬虫和业务表清洗完成后执行：

```bash
cd /Users/stephen/stocks
./.venv/bin/python tools/generate_cycle_report.py
```

建议 cron 顺序：原始数据增量抓取 → 业务表幂等刷新 → `generate_cycle_report.py`。

## API

- `GET /api/report/current`：实时从业务表计算报告；
- `POST /api/report/refresh`：重新计算并保存当天快照；
- `GET /api/health`：数据库和数据源日期检查。

## 环境变量

- `CYCLE_MYSQL_HOST`，默认 `127.0.0.1`
- `CYCLE_MYSQL_PORT`，默认 `3306`
- `CYCLE_MYSQL_USER`，默认 `root`
- `CYCLE_MYSQL_PASSWORD`，本地默认 `123456`
- `CYCLE_MYSQL_DATABASE`，默认 `macro_data`
- `CYCLE_REPORT_PORT`，默认 `8088`
