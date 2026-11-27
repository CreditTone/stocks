USE macro_data;

CREATE TABLE IF NOT EXISTS paper_account (
    account_id BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
    account_name VARCHAR(128) NOT NULL,
    initial_cash DECIMAL(20,6) NOT NULL DEFAULT 1000000,
    cash_balance DECIMAL(20,6) NOT NULL DEFAULT 1000000,
    realized_pnl DECIMAL(20,6) NOT NULL DEFAULT 0,
    status ENUM('active','paused','closed') NOT NULL DEFAULT 'active',
    base_currency CHAR(3) NOT NULL DEFAULT 'USD',
    created_at DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
    updated_at DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6) ON UPDATE CURRENT_TIMESTAMP(6),
    PRIMARY KEY (account_id), UNIQUE KEY uk_paper_account_name (account_name)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

CREATE TABLE IF NOT EXISTS paper_order (
    order_id BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
    account_id BIGINT UNSIGNED NOT NULL,
    signal_date DATE NOT NULL,
    asset_code VARCHAR(64) NOT NULL,
    asset_name VARCHAR(128) NOT NULL,
    symbol VARCHAR(64) NOT NULL,
    direction ENUM('long','short') NOT NULL,
    order_type ENUM('limit_zone') NOT NULL DEFAULT 'limit_zone',
    entry_low DECIMAL(20,8) NOT NULL,
    entry_high DECIMAL(20,8) NOT NULL,
    planned_entry DECIMAL(20,8) NOT NULL,
    stop_price DECIMAL(20,8) NOT NULL,
    take_profit_1 DECIMAL(20,8) NOT NULL,
    take_profit_2 DECIMAL(20,8) NOT NULL,
    take_profit_3 DECIMAL(20,8) NOT NULL,
    quantity DECIMAL(20,8) NOT NULL,
    risk_amount DECIMAL(20,6) NOT NULL,
    quality_score DECIMAL(8,2) NULL,
    setup_basis VARCHAR(128) NULL,
    status ENUM('pending','filled','cancelled','expired','rejected') NOT NULL DEFAULT 'pending',
    expires_at DATETIME(6) NOT NULL,
    filled_at DATETIME(6) NULL,
    cancelled_reason VARCHAR(255) NULL,
    created_at DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
    updated_at DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6) ON UPDATE CURRENT_TIMESTAMP(6),
    PRIMARY KEY (order_id),
    UNIQUE KEY uk_paper_daily_asset (account_id,signal_date,asset_code,direction),
    KEY idx_paper_order_status (account_id,status,expires_at),
    CONSTRAINT fk_paper_order_account FOREIGN KEY (account_id) REFERENCES paper_account(account_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

CREATE TABLE IF NOT EXISTS paper_position (
    position_id BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
    account_id BIGINT UNSIGNED NOT NULL,
    order_id BIGINT UNSIGNED NOT NULL,
    asset_code VARCHAR(64) NOT NULL,
    asset_name VARCHAR(128) NOT NULL,
    symbol VARCHAR(64) NOT NULL,
    direction ENUM('long','short') NOT NULL,
    entry_price DECIMAL(20,8) NOT NULL,
    initial_quantity DECIMAL(20,8) NOT NULL,
    open_quantity DECIMAL(20,8) NOT NULL,
    stop_price DECIMAL(20,8) NOT NULL,
    take_profit_1 DECIMAL(20,8) NOT NULL,
    take_profit_2 DECIMAL(20,8) NOT NULL,
    take_profit_3 DECIMAL(20,8) NOT NULL,
    tp1_done TINYINT(1) NOT NULL DEFAULT 0,
    tp2_done TINYINT(1) NOT NULL DEFAULT 0,
    tp3_done TINYINT(1) NOT NULL DEFAULT 0,
    last_price DECIMAL(20,8) NULL,
    unrealized_pnl DECIMAL(20,6) NOT NULL DEFAULT 0,
    realized_pnl DECIMAL(20,6) NOT NULL DEFAULT 0,
    status ENUM('open','closed') NOT NULL DEFAULT 'open',
    opened_at DATETIME(6) NOT NULL,
    closed_at DATETIME(6) NULL,
    close_reason VARCHAR(64) NULL,
    updated_at DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6) ON UPDATE CURRENT_TIMESTAMP(6),
    PRIMARY KEY (position_id), UNIQUE KEY uk_paper_position_order (order_id),
    KEY idx_paper_position_status (account_id,status),
    CONSTRAINT fk_paper_position_account FOREIGN KEY (account_id) REFERENCES paper_account(account_id),
    CONSTRAINT fk_paper_position_order FOREIGN KEY (order_id) REFERENCES paper_order(order_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

CREATE TABLE IF NOT EXISTS paper_fill (
    fill_id BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
    account_id BIGINT UNSIGNED NOT NULL,
    order_id BIGINT UNSIGNED NOT NULL,
    position_id BIGINT UNSIGNED NULL,
    fill_type ENUM('entry','take_profit_1','take_profit_2','take_profit_3','stop_loss','manual_close') NOT NULL,
    price DECIMAL(20,8) NOT NULL,
    quantity DECIMAL(20,8) NOT NULL,
    realized_pnl DECIMAL(20,6) NOT NULL DEFAULT 0,
    filled_at DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
    PRIMARY KEY (fill_id), KEY idx_paper_fill_account_time (account_id,filled_at),
    CONSTRAINT fk_paper_fill_account FOREIGN KEY (account_id) REFERENCES paper_account(account_id),
    CONSTRAINT fk_paper_fill_order FOREIGN KEY (order_id) REFERENCES paper_order(order_id),
    CONSTRAINT fk_paper_fill_position FOREIGN KEY (position_id) REFERENCES paper_position(position_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

CREATE TABLE IF NOT EXISTS paper_equity_snapshot (
    account_id BIGINT UNSIGNED NOT NULL,
    snapshot_at DATETIME(6) NOT NULL,
    cash_balance DECIMAL(20,6) NOT NULL,
    market_value DECIMAL(20,6) NOT NULL,
    unrealized_pnl DECIMAL(20,6) NOT NULL,
    realized_pnl DECIMAL(20,6) NOT NULL,
    total_equity DECIMAL(20,6) NOT NULL,
    gross_exposure DECIMAL(20,6) NOT NULL,
    PRIMARY KEY (account_id,snapshot_at),
    CONSTRAINT fk_paper_equity_account FOREIGN KEY (account_id) REFERENCES paper_account(account_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

INSERT INTO paper_account (account_name,initial_cash,cash_balance)
VALUES ('Atlas Cycle Paper Fund',1000000,1000000)
ON DUPLICATE KEY UPDATE account_name=VALUES(account_name);
