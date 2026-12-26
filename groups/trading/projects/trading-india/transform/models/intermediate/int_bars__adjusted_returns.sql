-- Adjusted OHLC and one-session returns per instrument.
-- The adjustment factor is the source's adj_close / close, applied to the whole
-- bar, so splits and bonuses do not show up as returns. Returns use the adjusted
-- close; the overnight/intraday split is what the backtester's open-execution
-- timing is built on.
with bars as (
    select
        *,
        adj_close_price / nullif(close_price, 0) as adj_factor
    from {{ ref('stg_market_data__daily_bars') }}
),
adjusted as (
    select
        bar_id, instrument_id, trade_date, data_mode, volume, currency_code,
        open_price, high_price, low_price, close_price, adj_close_price, adj_factor,
        open_price * adj_factor  as adj_open_price,
        high_price * adj_factor  as adj_high_price,
        low_price * adj_factor   as adj_low_price,
        lag(adj_close_price) over (partition by instrument_id order by trade_date) as prev_adj_close,
        row_number() over (partition by instrument_id order by trade_date)       as session_number
    from bars
)
select
    *,
    adj_close_price / prev_adj_close - 1                  as ret_1d,
    ln(adj_close_price / prev_adj_close)                  as log_ret_1d,
    adj_open_price / prev_adj_close - 1                   as overnight_ret,
    adj_close_price / nullif(adj_open_price, 0) - 1       as intraday_ret,
    power(ln(adj_high_price / nullif(adj_low_price, 0)), 2) as hl_log_range_sq,
    greatest(adj_high_price - adj_low_price,
             abs(adj_high_price - prev_adj_close),
             abs(adj_low_price - prev_adj_close))         as true_range
from adjusted
