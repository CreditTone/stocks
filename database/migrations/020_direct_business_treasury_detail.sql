-- Business-only crawler support. Keep daily issuance/redemption components so
-- weekly funding pressure can be recalculated idempotently without raw tables.
USE macro_data;
ALTER TABLE treasury_liquidity
  ADD COLUMN bill_issuance DECIMAL(30,2) NULL AFTER marketable_net_issuance,
  ADD COLUMN bill_redemption DECIMAL(30,2) NULL AFTER bill_issuance,
  ADD COLUMN note_issuance DECIMAL(30,2) NULL AFTER bill_net_issuance,
  ADD COLUMN note_redemption DECIMAL(30,2) NULL AFTER note_issuance,
  ADD COLUMN bond_issuance DECIMAL(30,2) NULL AFTER note_net_issuance,
  ADD COLUMN bond_redemption DECIMAL(30,2) NULL AFTER bond_issuance;
