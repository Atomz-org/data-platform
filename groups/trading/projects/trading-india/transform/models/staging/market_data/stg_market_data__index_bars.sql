select
    index_bar_id,
    index_code,
    cast(trade_date as date)  as trade_date,
    cast(open as double)      as open_level,
    cast(high as double)      as high_level,
    cast(low as double)       as low_level,
    cast(close as double)     as close_level,
    data_mode
from {{ source('market_data', 'index_bars') }}
where close is not null and close > 0
