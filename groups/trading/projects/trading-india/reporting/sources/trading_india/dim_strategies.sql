-- source extract for dim_strategies (PII columns excluded by the MDL projection)
-- Columns are enumerated, never `select *`: the extract's shape is a
-- contract with the pages reading it, and a star changes shape silently.
select
    strategy_id,
    research_status
from marts.dim_strategies
