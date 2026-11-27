-- Archive complete CFTC source rows outside the hot analytical tables.
-- Existing installations should populate and verify these tables before dropping
-- raw_payload; see database/scripts/migrate_cftc_raw_payload.sh.

CREATE TABLE IF NOT EXISTS cftc_disaggregated_position_raw (
    position_id BINARY(32) NOT NULL COMMENT 'UNHEX(SHA-256 natural key)',
    report_date DATE NOT NULL,
    raw_payload_compressed MEDIUMBLOB NOT NULL COMMENT 'MySQL COMPRESS(JSON text)',
    raw_payload_bytes INT UNSIGNED NOT NULL COMMENT 'Uncompressed UTF-8 byte length',
    raw_payload_sha256 BINARY(32) NOT NULL COMMENT 'SHA-256 of uncompressed JSON text',
    crawled_at DATETIME(6) NOT NULL,
    created_at DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
    updated_at DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6) ON UPDATE CURRENT_TIMESTAMP(6),
    PRIMARY KEY (position_id),
    KEY idx_cftc_disagg_raw_report_date (report_date)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

CREATE TABLE IF NOT EXISTS cftc_tff_position_raw (
    position_id BINARY(32) NOT NULL COMMENT 'UNHEX(SHA-256 natural key)',
    report_date DATE NOT NULL,
    raw_payload_compressed MEDIUMBLOB NOT NULL COMMENT 'MySQL COMPRESS(JSON text)',
    raw_payload_bytes INT UNSIGNED NOT NULL COMMENT 'Uncompressed UTF-8 byte length',
    raw_payload_sha256 BINARY(32) NOT NULL COMMENT 'SHA-256 of uncompressed JSON text',
    crawled_at DATETIME(6) NOT NULL,
    created_at DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
    updated_at DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6) ON UPDATE CURRENT_TIMESTAMP(6),
    PRIMARY KEY (position_id),
    KEY idx_cftc_tff_raw_report_date (report_date)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;
