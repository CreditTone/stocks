USE macro_data;

INSERT INTO cftc_contract_reference
(source_report,cftc_contract_market_code,asset_code,asset_name,asset_class,asset_group,market_name_pattern,exchange_name,analysis_priority,is_enabled,notes)
VALUES
('tff','042601','UST_2Y','美国2年期国债期货','rates','us_treasury','2-YEAR U.S. TREASURY','CBOT',1,1,'标准2年期美国国债期货'),
('tff','044601','UST_5Y','美国5年期国债期货','rates','us_treasury','5-YEAR U.S. TREASURY','CBOT',1,1,'标准5年期美国国债期货'),
('tff','043602','UST_10Y','美国10年期国债期货','rates','us_treasury','10-YEAR U.S. TREASURY','CBOT',1,1,'标准10年期美国国债期货'),
('tff','020601','UST_BOND','美国长期国债期货','rates','us_treasury','U.S. TREASURY BONDS','CBOT',1,1,'标准长期美国国债期货'),
('tff','020604','UST_ULTRA_BOND','美国超长期国债期货','rates','us_treasury','ULTRA U.S. TREASURY','CBOT',2,1,'Ultra Treasury Bond'),
('tff','134741','SOFR_3M','3个月SOFR期货','rates','short_rate','SOFR-3M','CME',1,1,'短期政策利率预期'),
('tff','134742','SOFR_1M','1个月SOFR期货','rates','short_rate','SOFR-1M','CME',2,1,'短期政策利率预期'),
('tff','099741','EUR','欧元期货','fx','g10_fx','EURO FX -','CME',1,1,NULL),
('tff','097741','JPY','日元期货','fx','g10_fx','JAPANESE YEN','CME',1,1,NULL),
('tff','096742','GBP','英镑期货','fx','g10_fx','BRITISH POUND','CME',2,1,NULL),
('tff','092741','CHF','瑞士法郎期货','fx','g10_fx','SWISS FRANC','CME',2,1,NULL),
('tff','232741','AUD','澳元期货','fx','g10_fx','AUSTRALIAN DOLLAR','CME',2,1,NULL),
('tff','090741','CAD','加元期货','fx','g10_fx','CANADIAN DOLLAR','CME',2,1,NULL),
('tff','098662','DXY','美元指数期货','fx','usd_index','U.S. DOLLAR INDEX','ICE',1,1,NULL),
('tff','13874+','SP500','标普500综合期货','equity','us_large_cap','S&P 500 Consolidated','CME',1,1,'优先使用CFTC综合口径'),
('tff','20974+','NASDAQ100','纳斯达克100综合期货','equity','us_growth','NASDAQ-100 Consolidated','CME',1,1,'优先使用CFTC综合口径'),
('tff','239742','RUSSELL2000','罗素2000期货','equity','us_small_cap','RUSSELL 2000','CME',2,1,NULL),
('tff','1170E1','VIX','VIX期货','volatility','equity_volatility','VIX FUTURES','CFE',1,1,NULL),
('disaggregated','088691','GOLD','COMEX黄金期货','commodity','precious_metal','GOLD - COMMODITY EXCHANGE','COMEX',1,1,NULL),
('disaggregated','084691','SILVER','COMEX白银期货','commodity','precious_metal','SILVER - COMMODITY EXCHANGE','COMEX',2,1,NULL),
('disaggregated','085692','COPPER','COMEX铜期货','commodity','industrial_metal','COPPER- #1','COMEX',1,1,NULL),
('disaggregated','067651','WTI','WTI原油期货','commodity','energy','CRUDE OIL, LIGHT SWEET - NEW YORK','NYMEX',1,1,NULL),
('disaggregated','023651','NATURAL_GAS','NYMEX天然气期货','commodity','energy','NATURAL GAS - NEW YORK','NYMEX',2,1,NULL),
('disaggregated','002602','CORN','玉米期货','commodity','agriculture','CORN - CHICAGO','CBOT',3,1,NULL),
('disaggregated','001602','WHEAT','小麦期货','commodity','agriculture','WHEAT-SRW - CHICAGO','CBOT',3,1,NULL),
('disaggregated','005602','SOYBEANS','大豆期货','commodity','agriculture','SOYBEANS - CHICAGO','CBOT',3,1,NULL)
ON DUPLICATE KEY UPDATE
 asset_code=VALUES(asset_code),asset_name=VALUES(asset_name),asset_class=VALUES(asset_class),asset_group=VALUES(asset_group),
 market_name_pattern=VALUES(market_name_pattern),exchange_name=VALUES(exchange_name),analysis_priority=VALUES(analysis_priority),
 is_enabled=VALUES(is_enabled),notes=VALUES(notes);
