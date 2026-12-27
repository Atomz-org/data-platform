-- source extract for fct_strategy_leaderboard (PII columns excluded by the MDL projection)
-- Columns are enumerated, never `select *`: the extract's shape is a
-- contract with the pages reading it, and a star changes shape silently.
select
    strategy_revision_id,
    strategy_id,
    revision,
    dev_sharpe,
    deflated_sharpe,
    pbo,
    holdout_sharpe,
    holdout_max_drawdown,
    holdout_cagr,
    outcome
from marts.fct_strategy_leaderboard
