-- One row per instrument in the universe, with the history this warehouse holds.
select
    i.instrument_id, i.yahoo_symbol, i.instrument_name, i.sector, i.exchange_code, i.currency_code,
    min(b.trade_date) as first_trade_date,
    max(b.trade_date) as last_trade_date,
    count(b.bar_id)   as sessions
from {{ ref('instruments') }} i
left join {{ ref('stg_market_data__daily_bars') }} b using (instrument_id)
group by all
