USE macro_data;

CREATE TABLE IF NOT EXISTS market_price_reference (
  asset_code VARCHAR(32) NOT NULL,
  source_code VARCHAR(32) NOT NULL DEFAULT 'yahoo',
  source_symbol VARCHAR(32) NOT NULL,
  return_direction SMALLINT NOT NULL DEFAULT 1 COMMENT '1 normal, -1 invert return for USD/FX quote convention',
  price_name VARCHAR(128) NOT NULL,
  is_enabled TINYINT(1) NOT NULL DEFAULT 1,
  notes VARCHAR(512) NULL,
  created_at DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
  updated_at DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6) ON UPDATE CURRENT_TIMESTAMP(6),
  PRIMARY KEY(asset_code), UNIQUE KEY uk_market_price_source_symbol(source_code,source_symbol)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

CREATE TABLE IF NOT EXISTS market_price_daily (
  source_code VARCHAR(32) NOT NULL,
  source_symbol VARCHAR(32) NOT NULL,
  price_date DATE NOT NULL,
  open_price DECIMAL(24,8) NULL, high_price DECIMAL(24,8) NULL,
  low_price DECIMAL(24,8) NULL, close_price DECIMAL(24,8) NULL,
  adjusted_close DECIMAL(24,8) NULL, volume BIGINT NULL,
  currency VARCHAR(16) NULL, exchange_timezone VARCHAR(64) NULL,
  raw_payload JSON NOT NULL, crawled_at DATETIME(6) NOT NULL,
  created_at DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
  updated_at DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6) ON UPDATE CURRENT_TIMESTAMP(6),
  PRIMARY KEY(source_code,source_symbol,price_date),
  KEY idx_market_price_date(price_date,source_symbol)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

CREATE TABLE IF NOT EXISTS cftc_positioning_trend (
  report_date DATE NOT NULL, asset_code VARCHAR(32) NOT NULL,
  participant_type VARCHAR(32) NOT NULL,
  net_position BIGINT NULL, net_change_4w BIGINT NULL,
  net_change_13w BIGINT NULL, net_change_26w BIGINT NULL,
  percentile_change_4w DECIMAL(12,4) NULL, zscore_change_4w DECIMAL(12,6) NULL,
  position_momentum ENUM('accelerating_long','decelerating_long','accelerating_short','decelerating_short','neutral','insufficient_history') NOT NULL,
  weeks_in_extreme SMALLINT UNSIGNED NOT NULL DEFAULT 0,
  extreme_transition ENUM('entered_crowded_long','entered_crowded_short','exited_crowded_long','exited_crowded_short','persisted_crowded_long','persisted_crowded_short','none','insufficient_history') NOT NULL,
  source_crawled_at DATETIME(6) NULL,
  created_at DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
  updated_at DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6) ON UPDATE CURRENT_TIMESTAMP(6),
  PRIMARY KEY(report_date,asset_code,participant_type),
  KEY idx_cftc_trend_asset(asset_code,participant_type,report_date)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

CREATE TABLE IF NOT EXISTS cftc_price_position_signal (
  report_date DATE NOT NULL, asset_code VARCHAR(32) NOT NULL,
  participant_type VARCHAR(32) NOT NULL, price_date DATE NULL,
  close_price DECIMAL(24,8) NULL,
  price_return_1w DECIMAL(16,8) NULL, price_return_4w DECIMAL(16,8) NULL,
  price_return_12w DECIMAL(16,8) NULL,
  net_position BIGINT NULL, net_change_4w BIGINT NULL, net_change_13w BIGINT NULL,
  position_percentile DECIMAL(9,4) NULL,
  price_position_regime ENUM('bullish_confirmation','bearish_confirmation','bullish_divergence','bearish_divergence','short_covering_rally','long_liquidation_decline','mixed','insufficient_data') NOT NULL,
  divergence_signal ENUM('bullish_divergence','bearish_divergence','none','insufficient_data') NOT NULL,
  composite_score DECIMAL(9,4) NULL,
  source_crawled_at DATETIME(6) NULL,
  created_at DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
  updated_at DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6) ON UPDATE CURRENT_TIMESTAMP(6),
  PRIMARY KEY(report_date,asset_code,participant_type),
  KEY idx_cftc_price_signal(asset_code,price_position_regime,report_date)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;
