-- source extract for fct_portfolio_positions_daily (PII columns excluded by the MDL projection)
-- Columns are enumerated, never `select *`: the extract's shape is a
-- contract with the pages reading it, and a star changes shape silently.
select
    position_id,
    account_ref,
    snapshot_date,
    quantity,
    pnl,
    in_research_universe
from marts.fct_portfolio_positions_daily
