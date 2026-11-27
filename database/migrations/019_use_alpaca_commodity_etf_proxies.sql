-- Twelve Data Basic returned HTTP 404 for XAG/USD, HG1 and WTI/USD.
-- Use liquid US-listed ETF proxies available through Alpaca instead.
UPDATE market_price_reference
SET source_code='alpaca',
    source_symbol=CASE asset_code
      WHEN 'SILVER' THEN 'SLV'
      WHEN 'COPPER' THEN 'CPER'
      WHEN 'WTI' THEN 'USO'
    END,
    price_name=CASE asset_code
      WHEN 'SILVER' THEN 'iShares Silver Trust'
      WHEN 'COPPER' THEN 'United States Copper Index Fund'
      WHEN 'WTI' THEN 'United States Oil Fund'
    END,
    notes=CASE asset_code
      WHEN 'SILVER' THEN 'Alpaca ETF proxy for silver; not XAG/USD spot'
      WHEN 'COPPER' THEN 'Alpaca ETF proxy for copper futures; not HG1 spot'
      WHEN 'WTI' THEN 'Alpaca ETF proxy for WTI futures; not WTI/USD spot'
    END,
    updated_at=CURRENT_TIMESTAMP
WHERE asset_code IN ('SILVER','COPPER','WTI');
