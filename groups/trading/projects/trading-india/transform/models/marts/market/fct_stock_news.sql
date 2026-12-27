select n.news_id, n.snapshot_date, n.tradingsymbol, i.instrument_id, n.headline, n.published,
       n.url, n.news_source
from {{ ref('stg_nse_bse__news') }} as n
left join {{ ref('dim_instruments') }} as i on i.instrument_id = n.tradingsymbol
