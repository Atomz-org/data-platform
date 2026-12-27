-- source extract for rpt_research_funnel (PII columns excluded by the MDL projection)
-- Columns are enumerated, never `select *`: the extract's shape is a
-- contract with the pages reading it, and a star changes shape silently.
select
    stage,
    revisions,
    passed,
    failed,
    warned
from marts.rpt_research_funnel
