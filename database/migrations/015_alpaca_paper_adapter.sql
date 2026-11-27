USE macro_data;

ALTER TABLE paper_order
    ADD COLUMN broker VARCHAR(32) NOT NULL DEFAULT 'local' AFTER order_id,
    ADD COLUMN broker_order_id VARCHAR(64) NULL AFTER broker,
    ADD COLUMN client_order_id VARCHAR(64) NULL AFTER broker_order_id,
    ADD COLUMN broker_status VARCHAR(32) NULL AFTER client_order_id,
    ADD COLUMN submitted_at DATETIME(6) NULL AFTER broker_status,
    ADD COLUMN broker_payload JSON NULL AFTER submitted_at,
    ADD UNIQUE KEY uk_paper_broker_order (broker, broker_order_id),
    ADD UNIQUE KEY uk_paper_client_order (client_order_id);
