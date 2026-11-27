#!/usr/bin/env bash
set -euo pipefail

MYSQL=(mysql -h"${FRED_MYSQL_HOST:-127.0.0.1}" -P"${FRED_MYSQL_PORT:-3306}" \
  -u"${FRED_MYSQL_USER:-root}" -p"${FRED_MYSQL_PASSWORD:-123456}" \
  "${FRED_MYSQL_DBNAME:-macro_data}")

"${MYSQL[@]}" < database/migrations/016_archive_cftc_raw_payload.sql

archive_table() {
  local hot="$1" raw="$2"
  "${MYSQL[@]}" -e "
    INSERT INTO ${raw}(
      position_id, report_date, raw_payload_compressed, raw_payload_bytes,
      raw_payload_sha256, crawled_at
    )
    SELECT UNHEX(position_id), report_date,
           COMPRESS(CAST(raw_payload AS CHAR)),
           OCTET_LENGTH(CAST(raw_payload AS CHAR)),
           UNHEX(SHA2(CAST(raw_payload AS CHAR), 256)), crawled_at
    FROM ${hot}
    ON DUPLICATE KEY UPDATE
      report_date=VALUES(report_date),
      raw_payload_compressed=VALUES(raw_payload_compressed),
      raw_payload_bytes=VALUES(raw_payload_bytes),
      raw_payload_sha256=VALUES(raw_payload_sha256),
      crawled_at=VALUES(crawled_at);"

  local invalid
  invalid=$("${MYSQL[@]}" -N -e "
    SELECT COUNT(*)
    FROM ${hot} h
    LEFT JOIN ${raw} r ON r.position_id=UNHEX(h.position_id)
    WHERE r.position_id IS NULL
       OR r.raw_payload_bytes <> OCTET_LENGTH(CAST(h.raw_payload AS CHAR))
       OR r.raw_payload_sha256 <> UNHEX(SHA2(CAST(h.raw_payload AS CHAR), 256))
       OR UNCOMPRESS(r.raw_payload_compressed) IS NULL
       OR JSON_VALID(CONVERT(UNCOMPRESS(r.raw_payload_compressed) USING utf8mb4)) = 0;")
  if [[ "$invalid" != "0" ]]; then
    echo "Archive verification failed for ${hot}: ${invalid} invalid rows" >&2
    exit 1
  fi

  local hot_count raw_count
  hot_count=$("${MYSQL[@]}" -N -e "SELECT COUNT(*) FROM ${hot};")
  raw_count=$("${MYSQL[@]}" -N -e "SELECT COUNT(*) FROM ${raw};")
  if [[ "$hot_count" != "$raw_count" ]]; then
    echo "Count mismatch for ${hot}/${raw}: ${hot_count}/${raw_count}" >&2
    exit 1
  fi
  echo "Verified ${hot}: ${hot_count} rows"
}

archive_table cftc_disaggregated_position cftc_disaggregated_position_raw
archive_table cftc_tff_position cftc_tff_position_raw

"${MYSQL[@]}" -e "
  ALTER TABLE cftc_disaggregated_position DROP COLUMN raw_payload;
  ALTER TABLE cftc_tff_position DROP COLUMN raw_payload;
  OPTIMIZE TABLE cftc_disaggregated_position, cftc_tff_position;
  ANALYZE TABLE cftc_disaggregated_position, cftc_tff_position,
                cftc_disaggregated_position_raw, cftc_tff_position_raw;"
