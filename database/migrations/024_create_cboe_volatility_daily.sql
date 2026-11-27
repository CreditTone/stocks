USE macro_data;
CREATE TABLE IF NOT EXISTS market_volatility_daily (
    trade_date DATE NOT NULL,
    vix_open DECIMAL(20,8) NULL, vix_high DECIMAL(20,8) NULL,
    vix_low DECIMAL(20,8) NULL, vix_close DECIMAL(20,8) NULL,
    vix9d DECIMAL(20,8) NULL, vix3m DECIMAL(20,8) NULL,
    vix6m DECIMAL(20,8) NULL, vvix DECIMAL(20,8) NULL,
    ovx DECIMAL(20,8) NULL, gvz DECIMAL(20,8) NULL,
    vix_vix3m_ratio DECIMAL(20,8) NULL,
    vix3m_vix6m_ratio DECIMAL(20,8) NULL,
    term_structure_state VARCHAR(32) NULL,
    source_name VARCHAR(32) NOT NULL DEFAULT 'CBOE',
    source_updated_at DATETIME(6) NOT NULL,
    created_at DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
    updated_at DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6) ON UPDATE CURRENT_TIMESTAMP(6),
    PRIMARY KEY (trade_date), KEY idx_volatility_updated (source_updated_at)
) ENGINE=InnoDB;
