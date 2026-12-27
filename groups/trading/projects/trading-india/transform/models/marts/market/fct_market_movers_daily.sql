select
    m.mover_id, m.snapshot_date, m.tool, m.list_name, m.rank,
    m.tradingsymbol, i.instrument_id, m.company_name,
    m.last_price, m.percent_change, m.volume, m.year_high, m.year_low, m.exchange_code,
    i.instrument_id is not null as in_research_universe
from {{ ref('stg_nse_bse__market_movers') }} as m
left join {{ ref('dim_instruments') }} as i on i.instrument_id = m.tradingsymbol
