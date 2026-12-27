-- source extract for dim_instruments (PII columns excluded by the MDL projection)
-- Columns are enumerated, never `select *`: the extract's shape is a
-- contract with the pages reading it, and a star changes shape silently.
select
    instrument_id,
    sector,
    exchange_code
from marts.dim_instruments
