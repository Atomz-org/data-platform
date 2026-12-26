-- Holdings valued at the snapshot's last price, weighted within the account and
-- snapshot, and tied to the desk universe where the symbol is one of its names.
-- market_value and cost_value add across holdings of one snapshot, never across
-- snapshots (the semantic layer takes the latest snapshot in the window).
with h as (
    select *,
           quantity * last_price    as market_value,
           quantity * average_price as cost_value
    from {{ ref('stg_kite__holdings') }}
)
select
    h.holding_id, h.account_ref, h.snapshot_date, h.tradingsymbol, h.exchange_code, h.isin,
    h.quantity, h.average_price, h.last_price,
    round(h.market_value, 2)                                    as market_value,
    round(h.cost_value, 2)                                      as cost_value,
    round(h.market_value - h.cost_value, 2)                     as unrealised_pnl,
    h.reported_pnl,
    case when h.cost_value > 0 then h.market_value / h.cost_value - 1 end as return_on_cost,
    h.day_change_fraction,
    h.market_value / nullif(sum(h.market_value) over (partition by h.account_ref, h.snapshot_date), 0)
                                                                as portfolio_weight,
    i.instrument_id,
    coalesce(i.sector, 'Unclassified')                          as sector,
    i.instrument_id is not null                                 as in_research_universe
from h
left join {{ ref('dim_instruments') }} i
    on i.instrument_id = h.tradingsymbol and h.exchange_code in ('NSE', 'BSE')
