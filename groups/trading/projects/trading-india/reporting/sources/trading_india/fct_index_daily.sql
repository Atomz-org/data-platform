-- source extract for fct_index_daily (PII columns excluded by the MDL projection)
-- Columns are enumerated, never `select *`: the extract's shape is a
-- contract with the pages reading it, and a star changes shape silently.
select
    index_bar_id,
    close_level
from marts.fct_index_daily
