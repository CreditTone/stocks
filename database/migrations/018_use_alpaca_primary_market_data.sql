-- Use Alpaca as the primary daily-bar source for US-listed ETFs and BTC.
-- Twelve Data remains the source for FX pairs and spot commodities that
-- Alpaca does not cover. Existing Twelve Data history is intentionally kept.

UPDATE market_price_reference
SET source_code='alpaca',
    notes=CASE
      WHEN asset_code='BTC' THEN 'Alpaca crypto daily bars'
      ELSE CONCAT('Alpaca IEX daily bars; ', COALESCE(notes,''))
    END,
    updated_at=CURRENT_TIMESTAMP
WHERE asset_code IN (
  'UST_2Y','UST_5Y','UST_10Y','UST_BOND','UST_ULTRA_BOND','SOFR_1M','SOFR_3M',
  'DXY','SP500','NASDAQ100','DOW','RUSSELL2000','EURO_STOXX50','DAX','FTSE100',
  'NIKKEI225','HANG_SENG','CSI300','NIFTY50','VIX','BTC','NATURAL_GAS','CORN','WHEAT','SOYBEANS'
);

UPDATE market_price_reference
SET source_code='twelve_data', updated_at=CURRENT_TIMESTAMP
WHERE asset_code IN ('EUR','JPY','GBP','CHF','AUD','CAD','GOLD','SILVER','COPPER','WTI');
