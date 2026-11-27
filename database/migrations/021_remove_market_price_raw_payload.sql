-- Version 2.0 writes normalized bars only. The JSON source archive is no
-- longer part of the market_price_daily business-table contract.
USE macro_data;
ALTER TABLE market_price_daily
  DROP COLUMN raw_payload;
