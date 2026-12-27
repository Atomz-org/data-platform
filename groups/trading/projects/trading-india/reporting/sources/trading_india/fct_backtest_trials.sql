-- source extract for fct_backtest_trials (PII columns excluded by the MDL projection)
-- Columns are enumerated, never `select *`: the extract's shape is a
-- contract with the pages reading it, and a star changes shape silently.
select
    trial_id,
    strategy_id,
    deflated_sharpe,
    pbo
from marts.fct_backtest_trials
