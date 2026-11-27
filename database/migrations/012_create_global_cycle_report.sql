USE macro_data;

CREATE TABLE IF NOT EXISTS global_cycle_report (
    report_date DATE NOT NULL,
    regime_code ENUM('goldilocks','reflation','stagflation','deflation') NOT NULL,
    regime_name VARCHAR(128) NOT NULL,
    confidence JSON NOT NULL,
    summary TEXT NOT NULL,
    growth_score DECIMAL(8,2) NOT NULL,
    inflation_score DECIMAL(8,2) NOT NULL,
    liquidity_score DECIMAL(8,2) NOT NULL,
    policy_score DECIMAL(8,2) NOT NULL,
    risk_score DECIMAL(8,2) NOT NULL,
    report_json JSON NOT NULL,
    generated_at DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
    created_at DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
    updated_at DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6) ON UPDATE CURRENT_TIMESTAMP(6),
    PRIMARY KEY (report_date),
    KEY idx_cycle_regime_date (regime_code, report_date),
    KEY idx_cycle_generated_at (generated_at)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

CREATE TABLE IF NOT EXISTS global_cycle_backtest_result (
    as_of_date DATE NOT NULL,
    regime_code ENUM('goldilocks','reflation','stagflation','deflation') NOT NULL,
    asset_code VARCHAR(32) NOT NULL,
    horizon_days SMALLINT UNSIGNED NOT NULL,
    sample_count INT UNSIGNED NOT NULL,
    average_return DECIMAL(14,8) NULL,
    median_return DECIMAL(14,8) NULL,
    positive_ratio DECIMAL(10,8) NULL,
    best_return DECIMAL(14,8) NULL,
    worst_return DECIMAL(14,8) NULL,
    generated_at DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
    PRIMARY KEY (as_of_date, regime_code, asset_code, horizon_days),
    KEY idx_cycle_backtest_asset (asset_code, horizon_days, regime_code)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;
