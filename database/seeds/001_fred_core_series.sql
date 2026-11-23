USE macro_data;

INSERT INTO data_source (source_code, source_name, base_url)
VALUES ('FRED', 'Federal Reserve Economic Data', 'https://fred.stlouisfed.org')
ON DUPLICATE KEY UPDATE source_name = VALUES(source_name), base_url = VALUES(base_url);

INSERT INTO economic_category (category_code, category_name_zh, category_name_en, sort_order) VALUES
('policy_rate',       '政策利率',       'Policy Rate',                 10),
('treasury_yield',    '美国国债收益率', 'US Treasury Yield',           20),
('yield_curve',       '期限利差',       'Yield Curve Spread',          30),
('real_rate',         '实际利率',       'Real Interest Rate',          40),
('inflation_expect',  '通胀预期',       'Inflation Expectations',      50),
('inflation',         '通胀指标',       'Inflation',                   60),
('labor',             '就业市场',       'Labor Market',                70),
('production',        '生产与产能',     'Production and Capacity',     80),
('financial_condition','金融条件',      'Financial Conditions',        90),
('credit_spread',     '信用利差',       'Credit Spreads',             100),
('usd',               '美元',           'US Dollar',                  110),
('money_credit',      '货币与银行信贷', 'Money and Bank Credit',       120),
('confidence',        '消费者信心',     'Consumer Confidence',         130)
ON DUPLICATE KEY UPDATE
category_name_zh = VALUES(category_name_zh),
category_name_en = VALUES(category_name_en),
sort_order = VALUES(sort_order);

-- Metadata such as title/frequency/units should subsequently be refreshed from fred/series.
-- Placeholder metadata below makes this seed executable before the first metadata sync.
INSERT INTO economic_series
(series_id, source_id, category_id, title, title_zh, frequency_code, units,
 seasonal_adjustment_short, expected_update_frequency)
SELECT x.series_id, ds.source_id, c.category_id, x.title, x.title_zh,
       x.frequency_code, x.units, x.sa, x.update_freq
FROM (
    SELECT 'DFF' series_id, 'policy_rate' category_code, 'Effective Federal Funds Rate' title, '有效联邦基金利率（日）' title_zh, 'D' frequency_code, 'Percent' units, 'NSA' sa, 'daily' update_freq UNION ALL
    SELECT 'FEDFUNDS','policy_rate','Federal Funds Effective Rate','有效联邦基金利率（月）','M','Percent','NSA','monthly' UNION ALL
    SELECT 'DGS2','treasury_yield','Market Yield on U.S. Treasury Securities at 2-Year Constant Maturity','美国2年期国债收益率','D','Percent','NSA','daily' UNION ALL
    SELECT 'DGS5','treasury_yield','Market Yield on U.S. Treasury Securities at 5-Year Constant Maturity','美国5年期国债收益率','D','Percent','NSA','daily' UNION ALL
    SELECT 'DGS10','treasury_yield','Market Yield on U.S. Treasury Securities at 10-Year Constant Maturity','美国10年期国债收益率','D','Percent','NSA','daily' UNION ALL
    SELECT 'DGS30','treasury_yield','Market Yield on U.S. Treasury Securities at 30-Year Constant Maturity','美国30年期国债收益率','D','Percent','NSA','daily' UNION ALL
    SELECT 'T10Y2Y','yield_curve','10-Year Treasury Constant Maturity Minus 2-Year Treasury Constant Maturity','10年-2年期限利差','D','Percent','NSA','daily' UNION ALL
    SELECT 'T10Y3M','yield_curve','10-Year Treasury Constant Maturity Minus 3-Month Treasury Constant Maturity','10年-3个月期限利差','D','Percent','NSA','daily' UNION ALL
    SELECT 'DFII5','real_rate','5-Year Treasury Inflation-Indexed Security, Constant Maturity','5年期TIPS实际利率','D','Percent','NSA','daily' UNION ALL
    SELECT 'DFII10','real_rate','10-Year Treasury Inflation-Indexed Security, Constant Maturity','10年期TIPS实际利率','D','Percent','NSA','daily' UNION ALL
    SELECT 'DFII30','real_rate','30-Year Treasury Inflation-Indexed Security, Constant Maturity','30年期TIPS实际利率','D','Percent','NSA','daily' UNION ALL
    SELECT 'T5YIE','inflation_expect','5-Year Breakeven Inflation Rate','5年盈亏平衡通胀率','D','Percent','NSA','daily' UNION ALL
    SELECT 'T10YIE','inflation_expect','10-Year Breakeven Inflation Rate','10年盈亏平衡通胀率','D','Percent','NSA','daily' UNION ALL
    SELECT 'T5YIFR','inflation_expect','5-Year, 5-Year Forward Inflation Expectation Rate','5年后5年远期通胀预期','D','Percent','NSA','daily' UNION ALL
    SELECT 'CPIAUCSL','inflation','Consumer Price Index for All Urban Consumers: All Items','CPI','M','Index','SA','monthly' UNION ALL
    SELECT 'CPILFESL','inflation','Consumer Price Index for All Urban Consumers: All Items Less Food and Energy','核心CPI','M','Index','SA','monthly' UNION ALL
    SELECT 'PCEPI','inflation','Personal Consumption Expenditures: Chain-type Price Index','PCE价格指数','M','Index','SA','monthly' UNION ALL
    SELECT 'PCEPILFE','inflation','Personal Consumption Expenditures Excluding Food and Energy: Chain-type Price Index','核心PCE价格指数','M','Index','SA','monthly' UNION ALL
    SELECT 'PPIFIS','inflation','Producer Price Index by Commodity: Final Demand','最终需求PPI','M','Index','SA','monthly' UNION ALL
    SELECT 'PAYEMS','labor','All Employees, Total Nonfarm','非农就业人数','M','Thousands of Persons','SA','monthly' UNION ALL
    SELECT 'UNRATE','labor','Unemployment Rate','失业率','M','Percent','SA','monthly' UNION ALL
    SELECT 'JTSJOL','labor','Job Openings: Total Nonfarm','JOLTS职位空缺','M','Level','SA','monthly' UNION ALL
    SELECT 'INDPRO','production','Industrial Production: Total Index','工业生产指数','M','Index','SA','monthly' UNION ALL
    SELECT 'TCU','production','Capacity Utilization: Total Index','产能利用率','M','Percent','SA','monthly' UNION ALL
    SELECT 'NFCI','financial_condition','Chicago Fed National Financial Conditions Index','芝加哥联储全国金融条件指数','W','Index','NSA','weekly' UNION ALL
    SELECT 'ANFCI','financial_condition','Chicago Fed Adjusted National Financial Conditions Index','芝加哥联储调整后金融条件指数','W','Index','NSA','weekly' UNION ALL
    SELECT 'STLFSI4','financial_condition','St. Louis Fed Financial Stress Index','圣路易斯联储金融压力指数','W','Index','NSA','weekly' UNION ALL
    SELECT 'BAMLH0A0HYM2','credit_spread','ICE BofA US High Yield Index Option-Adjusted Spread','美国高收益债OAS','D','Percent','NSA','daily' UNION ALL
    SELECT 'BAMLC0A0CM','credit_spread','ICE BofA US Corporate Index Option-Adjusted Spread','美国投资级公司债OAS','D','Percent','NSA','daily' UNION ALL
    SELECT 'DTWEXBGS','usd','Nominal Broad U.S. Dollar Index','名义广义美元指数','D','Index','NSA','daily' UNION ALL
    SELECT 'M2SL','money_credit','M2','M2货币供应量','M','Billions of Dollars','SA','monthly' UNION ALL
    SELECT 'TOTBKCR','money_credit','Bank Credit, All Commercial Banks','商业银行信贷总额','W','Billions of Dollars','SA','weekly' UNION ALL
    SELECT 'UMCSENT','confidence','University of Michigan: Consumer Sentiment','密歇根大学消费者信心指数','M','Index','NSA','monthly'
) x
JOIN data_source ds ON ds.source_code = 'FRED'
JOIN economic_category c ON c.category_code = x.category_code
ON DUPLICATE KEY UPDATE
category_id = VALUES(category_id),
title_zh = VALUES(title_zh),
is_active = TRUE;
