-- source extract for fct_mf_sips_daily (PII columns excluded by the MDL projection)
-- Columns are enumerated, never `select *`: the extract's shape is a
-- contract with the pages reading it, and a star changes shape silently.
select
    sip_key,
    sip_id,
    account_ref,
    snapshot_date,
    fund,
    status,
    frequency,
    instalment_amount,
    completed_instalments,
    next_instalment,
    is_active
from marts.fct_mf_sips_daily
