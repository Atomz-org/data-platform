-- source extract for fct_gtt_triggers_daily (PII columns excluded by the MDL projection)
-- Columns are enumerated, never `select *`: the extract's shape is a
-- contract with the pages reading it, and a star changes shape silently.
select
    gtt_key,
    gtt_id,
    account_ref,
    snapshot_date,
    tradingsymbol,
    exchange_code,
    status,
    last_price,
    leg_quantity,
    in_research_universe
from marts.fct_gtt_triggers_daily
