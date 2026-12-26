-- source extract for fct_account_funds_daily (PII columns excluded by the MDL projection)
-- Columns are enumerated, never `select *`: the extract's shape is a
-- contract with the pages reading it, and a star changes shape silently.
select
    funds_id,
    account_ref,
    snapshot_date,
    segment,
    net,
    available_cash
from marts.fct_account_funds_daily
