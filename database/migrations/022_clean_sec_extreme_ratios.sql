-- Clean SEC percentage outliers created by near-zero comparison bases.
-- These values fit the SQL type but are economically meaningless and polluted demand_score.
START TRANSACTION;

UPDATE sec_company_demand_signal
SET
  revenue_yoy_pct = IF(ABS(revenue_yoy_pct) > 100000, NULL, revenue_yoy_pct),
  revenue_prior_yoy_pct = IF(ABS(revenue_prior_yoy_pct) > 100000, NULL, revenue_prior_yoy_pct),
  revenue_acceleration_pct = IF(ABS(revenue_acceleration_pct) > 100000, NULL, revenue_acceleration_pct),
  accounts_receivable_yoy_pct = IF(ABS(accounts_receivable_yoy_pct) > 100000, NULL, accounts_receivable_yoy_pct),
  contract_liability_yoy_pct = IF(ABS(contract_liability_yoy_pct) > 100000, NULL, contract_liability_yoy_pct),
  rpo_yoy_pct = IF(ABS(rpo_yoy_pct) > 100000, NULL, rpo_yoy_pct)
WHERE
  ABS(COALESCE(revenue_yoy_pct, 0)) > 100000 OR
  ABS(COALESCE(revenue_prior_yoy_pct, 0)) > 100000 OR
  ABS(COALESCE(revenue_acceleration_pct, 0)) > 100000 OR
  ABS(COALESCE(accounts_receivable_yoy_pct, 0)) > 100000 OR
  ABS(COALESCE(contract_liability_yoy_pct, 0)) > 100000 OR
  ABS(COALESCE(rpo_yoy_pct, 0)) > 100000;

-- Recalculate the composite from the remaining valid components.
UPDATE sec_company_demand_signal
SET demand_score = (
  COALESCE(revenue_yoy_pct, 0) +
  COALESCE(revenue_acceleration_pct, 0) +
  COALESCE(contract_liability_yoy_pct, 0) +
  COALESCE(rpo_yoy_pct, 0)
) / NULLIF(
  (revenue_yoy_pct IS NOT NULL) +
  (revenue_acceleration_pct IS NOT NULL) +
  (contract_liability_yoy_pct IS NOT NULL) +
  (rpo_yoy_pct IS NOT NULL),
  0
)
WHERE cik IN ('0001050446', '0001318605')
  AND period_end IN ('2021-12-31', '2023-03-31');

COMMIT;
