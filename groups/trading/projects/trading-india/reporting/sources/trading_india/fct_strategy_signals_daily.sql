-- source extract for fct_strategy_signals_daily (PII columns excluded by the MDL projection)
-- Columns are enumerated, never `select *`: the extract's shape is a
-- contract with the pages reading it, and a star changes shape silently.
select
    signal_id,
    target_weight
from marts.fct_strategy_signals_daily
