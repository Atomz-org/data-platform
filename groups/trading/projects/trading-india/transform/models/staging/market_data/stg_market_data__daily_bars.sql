-- 1:1 with the raw table. Renames come from the dlt annotation (`rename=`), casts
-- from its roles. No joins, no returns: those are intermediate's job.
select
    bar_id,
    instrument_id,
    cast(trade_date as date)          as trade_date,
    cast(open as double)              as open_price,
    cast(high as double)              as high_price,
    cast(low as double)               as low_price,
    cast(close as double)             as close_price,
    cast(coalesce(adj_close, close) as double) as adj_close_price,
    cast(volume as bigint)            as volume,
    coalesce(currency, 'INR')         as currency_code,
    exchange_code,
    data_mode
from {{ source('market_data', 'daily_bars') }}
where close is not null and close > 0
