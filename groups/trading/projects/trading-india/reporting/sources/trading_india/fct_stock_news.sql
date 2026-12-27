-- source extract for fct_stock_news (PII columns excluded by the MDL projection)
-- Columns are enumerated, never `select *`: the extract's shape is a
-- contract with the pages reading it, and a star changes shape silently.
select
    news_id,
    snapshot_date,
    tradingsymbol,
    instrument_id,
    headline,
    published,
    url,
    news_source
from marts.fct_stock_news
