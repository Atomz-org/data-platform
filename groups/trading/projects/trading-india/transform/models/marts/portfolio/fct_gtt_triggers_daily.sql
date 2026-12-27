-- GTTs standing in the account per snapshot date (read only, ADR-0015).
select
    g.gtt_key, g.account_ref, g.gtt_id, g.snapshot_date, g.trigger_type, g.status,
    g.tradingsymbol, g.exchange_code, g.trigger_values, g.last_price, g.legs,
    g.leg_transaction_type, g.leg_product, g.leg_quantity, g.created_at, g.expires_at,
    i.instrument_id is not null as in_research_universe
from {{ ref('stg_kite__gtt_triggers') }} g
left join {{ ref('dim_instruments') }} i
    on i.instrument_id = g.tradingsymbol and g.exchange_code in ('NSE', 'BSE')
