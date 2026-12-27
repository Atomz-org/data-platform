-- Out-of-sample forecasts joined to what actually happened next (10-session return),
-- so calibration and hit rate are queryable from the semantic layer.
select
    f.forecast_id, f.model_id, f.instrument_id, f.forecast_date, f.prob_up, f.label,
    lead(b.adj_close_price, 10) over (partition by f.model_id, f.instrument_id order by f.forecast_date)
        / b.adj_close_price - 1 as realised_ret_10d
from {{ ref('stg_research_ledger__model_forecasts') }} f
left join {{ ref('fct_daily_bars') }} b
    on b.instrument_id = f.instrument_id and b.trade_date = f.forecast_date
