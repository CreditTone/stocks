-- MySQL 8.0+
-- Business-layer signals derived from Federal Reserve raw tables.
USE macro_data;

CREATE TABLE IF NOT EXISTS fed_policy_stance (
    meeting_id VARCHAR(32) NOT NULL,
    meeting_end_date DATE NOT NULL,
    has_sep BOOLEAN NOT NULL DEFAULT 0,
    effective_rate DECIMAL(12,6) NULL,
    previous_effective_rate DECIMAL(12,6) NULL,
    rate_change_bps DECIMAL(12,4) NULL,
    real_rate_10y DECIMAL(12,6) NULL,
    spread_2s10s DECIMAL(12,6) NULL,
    policy_action ENUM('hike','cut','hold','unknown') NOT NULL,
    policy_stance ENUM('hawkish','neutral','dovish','unknown') NOT NULL,
    stance_score DECIMAL(8,4) NULL COMMENT '-100 dovish to +100 hawkish',
    confidence ENUM('high','medium','low') NOT NULL DEFAULT 'medium',
    rationale VARCHAR(1000) NULL,
    source_max_crawled_at DATETIME(6) NULL,
    created_at DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
    updated_at DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6) ON UPDATE CURRENT_TIMESTAMP(6),
    PRIMARY KEY (meeting_id), KEY idx_fps_date (meeting_end_date)
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS fed_rate_projection (
    projection_date DATE NOT NULL,
    target_period VARCHAR(32) NOT NULL,
    target_year SMALLINT NULL,
    fed_funds_median DECIMAL(12,6) NULL,
    real_gdp_median DECIMAL(12,6) NULL,
    unemployment_median DECIMAL(12,6) NULL,
    pce_inflation_median DECIMAL(12,6) NULL,
    core_pce_median DECIMAL(12,6) NULL,
    prior_projection_rate DECIMAL(12,6) NULL,
    revision_bps DECIMAL(12,4) NULL,
    path_change_bps DECIMAL(12,4) NULL COMMENT 'change from prior target period in same SEP',
    path_direction ENUM('hike','cut','flat','unknown') NOT NULL DEFAULT 'unknown',
    source_max_crawled_at DATETIME(6) NULL,
    created_at DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
    updated_at DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6) ON UPDATE CURRENT_TIMESTAMP(6),
    PRIMARY KEY (projection_date,target_period), KEY idx_frp_year (target_year,projection_date)
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS fed_speech_signal (
    speech_id VARCHAR(80) NOT NULL,
    speech_date DATE NOT NULL,
    speaker_name VARCHAR(255) NULL,
    title VARCHAR(1000) NOT NULL,
    hawkish_score INT NOT NULL DEFAULT 0,
    dovish_score INT NOT NULL DEFAULT 0,
    balance_score INT NOT NULL DEFAULT 0 COMMENT 'positive hawkish, negative dovish',
    stance ENUM('hawkish','neutral','dovish') NOT NULL,
    policy_relevance ENUM('high','medium','low') NOT NULL,
    matched_hawkish_terms VARCHAR(1000) NULL,
    matched_dovish_terms VARCHAR(1000) NULL,
    confidence ENUM('high','medium','low') NOT NULL,
    source_max_crawled_at DATETIME(6) NULL,
    created_at DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
    updated_at DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6) ON UPDATE CURRENT_TIMESTAMP(6),
    PRIMARY KEY (speech_id), KEY idx_fss_date (speech_date), KEY idx_fss_stance (stance,speech_date)
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS fed_policy_risk_window (
    event_id CHAR(64) NOT NULL,
    event_date DATE NOT NULL,
    event_time_text VARCHAR(128) NULL,
    title VARCHAR(1000) NOT NULL,
    event_category ENUM('fomc','minutes','speech','financial_stability','bank_credit','liquidity','rates_fx','data_release','other') NOT NULL,
    risk_level ENUM('high','medium','low') NOT NULL,
    risk_score TINYINT UNSIGNED NOT NULL,
    expected_asset_impact VARCHAR(1000) NULL,
    is_future BOOLEAN NOT NULL,
    days_to_event INT NULL,
    source_max_crawled_at DATETIME(6) NULL,
    created_at DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
    updated_at DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6) ON UPDATE CURRENT_TIMESTAMP(6),
    PRIMARY KEY (event_id), KEY idx_fprw_date (event_date,risk_level)
) ENGINE=InnoDB;
