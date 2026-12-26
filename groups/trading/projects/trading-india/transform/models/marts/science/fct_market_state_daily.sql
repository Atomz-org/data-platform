-- A transparent, rule-based market state for the benchmark, beside the learned
-- regimes the research loop writes (fct_market_regimes_daily): trailing-year
-- volatility percentile and trend. Rules, not a model, so it is the baseline any
-- learned regime has to beat.
with i as (
    select trade_date, close_level, log_ret_1d, ma_200_gap
    from {{ ref('fct_index_daily') }}
    where index_code = '{{ var("benchmark_index") }}'
),
v as (
    select *,
        stddev_samp(log_ret_1d) over (order by trade_date rows between 20 preceding and current row)
            * sqrt(252) as vol_21_annualized
    from i
),
p as (
    select *,
        percent_rank() over (order by vol_21_annualized) as vol_rank_full_sample,
        -- trailing (causal) percentile: share of the last 252 sessions with lower vol
        (select count(*) from v v2 where v2.trade_date < v.trade_date
            and v2.trade_date >= v.trade_date - interval 365 day
            and v2.vol_21_annualized < v.vol_21_annualized) * 1.0
        / nullif((select count(*) from v v2 where v2.trade_date < v.trade_date
            and v2.trade_date >= v.trade_date - interval 365 day), 0) as vol_percentile_1y
    from v
)
select
    '{{ var("benchmark_index") }}' || '|' || cast(trade_date as varchar) as market_state_id,
    '{{ var("benchmark_index") }}' as index_code,
    trade_date, close_level, vol_21_annualized, vol_percentile_1y,
    case when vol_percentile_1y >= 0.8 then 'stressed'
         when vol_percentile_1y <= 0.3 then 'calm' else 'normal' end as volatility_state,
    case when ma_200_gap > 0 then 'uptrend' when ma_200_gap <= 0 then 'downtrend' end as trend_state
from p
