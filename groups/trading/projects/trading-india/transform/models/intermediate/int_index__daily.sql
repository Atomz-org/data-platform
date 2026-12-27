-- Index levels with one-session and lookback returns, one row per index x session.
select
    index_bar_id, index_code, trade_date, data_mode,
    open_level, high_level, low_level, close_level,
    close_level / lag(close_level) over w - 1           as ret_1d,
    ln(close_level / lag(close_level) over w)           as log_ret_1d,
    close_level / lag(close_level, 63) over w - 1       as ret_63d,
    close_level / avg(close_level) over (partition by index_code order by trade_date
                                         rows between 199 preceding and current row) - 1 as ma_200_gap
from {{ ref('stg_market_data__index_bars') }}
window w as (partition by index_code order by trade_date)
