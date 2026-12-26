-- Per-instrument technical features. Every window ends at the current row: a
-- value at session t uses the close of t and nothing later. `full()` returns
-- NULL until the window is complete.
with r as (
    select
        *,
        greatest(ret_1d, 0)  as gain_1d,
        greatest(-ret_1d, 0) as loss_1d
    from {{ ref('int_bars__adjusted_returns') }}
),
f as (
    select
        bar_id, instrument_id, trade_date,
        adj_close_price / lag(adj_close_price, 5)   over w - 1 as ret_5d,
        adj_close_price / lag(adj_close_price, 21)  over w - 1 as ret_21d,
        adj_close_price / lag(adj_close_price, 63)  over w - 1 as ret_63d,
        adj_close_price / lag(adj_close_price, 126) over w - 1 as ret_126d,
        adj_close_price / lag(adj_close_price, 252) over w - 1 as ret_252d,
        -- Jegadeesh–Titman 12-1: the year to a month ago, skipping the latest month
        lag(adj_close_price, 21) over w / lag(adj_close_price, 252) over w - 1 as mom_12_1,
        {{ full('stddev_samp(log_ret_1d)', 21) }}  as vol_21,
        {{ full('stddev_samp(log_ret_1d)', 63) }}  as vol_63,
        -- Parkinson (1980) range estimator: sqrt(mean(ln(H/L)^2) / (4 ln 2))
        sqrt({{ full('avg(hl_log_range_sq)', 21) }} / (4 * ln(2))) as parkinson_vol_21,
        {{ full('avg(true_range)', 14) }} / adj_close_price         as atr_14_pct,
        -- Cutler's RSI: simple averages of gains and losses (Wilder smooths recursively)
        100 - 100 / (1 + {{ full('avg(gain_1d)', 14) }} / nullif({{ full('avg(loss_1d)', 14) }}, 0)) as rsi_14,
        (adj_close_price - {{ full('avg(adj_close_price)', 20) }})
            / nullif({{ full('stddev_samp(adj_close_price)', 20) }}, 0)                        as bb_z_20,
        {{ full('avg(adj_close_price)', 12) }} / {{ full('avg(adj_close_price)', 26) }} - 1     as ppo_12_26,
        -- George–Hwang: distance from the 52-week high
        adj_close_price / {{ full('max(adj_close_price)', 252) }} - 1                         as dist_52w_high,
        (volume - {{ full('avg(volume)', 21) }}) / nullif({{ full('stddev_samp(volume)', 21) }}, 0) as volume_z_21,
        adj_close_price / {{ full('avg(adj_close_price)', 50) }} - 1                          as ma_50_gap,
        adj_close_price / {{ full('avg(adj_close_price)', 200) }} - 1                         as ma_200_gap
    from r
    window w as (partition by instrument_id order by trade_date)
)
select * from f
