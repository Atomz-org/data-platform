-- Orders the holder placed in Kite, as last seen after the close (read only, ADR-0015).
-- filled_value adds across orders; prices never do.
select
    o.order_key, o.account_ref, o.order_id, o.order_date, o.order_timestamp, o.tradingsymbol,
    o.exchange_code, o.status, o.transaction_type, o.order_type, o.product, o.variety,
    o.quantity, o.filled_quantity, o.pending_quantity, o.cancelled_quantity,
    o.price, o.trigger_price, o.average_price,
    round(coalesce(o.filled_quantity, 0) * coalesce(o.average_price, 0), 2) as filled_value,
    o.status = 'COMPLETE'                                                  as is_complete,
    i.instrument_id is not null                                            as in_research_universe
from {{ ref('stg_kite__orders') }} o
left join {{ ref('dim_instruments') }} i
    on i.instrument_id = o.tradingsymbol and o.exchange_code in ('NSE', 'BSE')
