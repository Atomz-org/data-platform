-- Fills of the holder's orders (read only, ADR-0015). trade_value adds across fills.
select
    t.trade_key, t.account_ref, t.trade_id, t.order_key, t.trade_date, t.fill_timestamp,
    t.tradingsymbol, t.exchange_code, t.transaction_type, t.product, t.quantity, t.average_price,
    round(t.quantity * t.average_price, 2)                    as trade_value,
    i.instrument_id is not null                               as in_research_universe
from {{ ref('stg_kite__trades') }} t
left join {{ ref('dim_instruments') }} i
    on i.instrument_id = t.tradingsymbol and t.exchange_code in ('NSE', 'BSE')
