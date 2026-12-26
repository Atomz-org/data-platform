-- The NSE session calendar, as observed: a session is a day the benchmark printed.
-- Holidays are therefore never hard-coded; they are absent sessions.
with s as (
    select distinct trade_date
    from {{ ref('stg_market_data__index_bars') }}
    where index_code = '{{ var("benchmark_index") }}'
)
select
    trade_date,
    row_number() over (order by trade_date)                       as session_index,
    year(trade_date)                                              as calendar_year,
    month(trade_date)                                             as calendar_month,
    yearweek(trade_date)                                          as iso_year_week,
    trade_date = max(trade_date) over (partition by year(trade_date), month(trade_date)) as is_month_end_session,
    trade_date = max(trade_date) over (partition by yearweek(trade_date))                 as is_week_end_session,
    datediff('day', lag(trade_date) over (order by trade_date), trade_date)              as days_since_prior_session
from s
