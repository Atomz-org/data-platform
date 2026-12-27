select p.*, i.instrument_id is not null as in_research_universe
from {{ ref('stg_kite__positions') }} p
left join {{ ref('dim_instruments') }} i on i.instrument_id = p.tradingsymbol
where p.quantity <> 0
