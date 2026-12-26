-- Features relative to the benchmark (NIFTY 50) and to the cross-section.
-- Cross-sectional ranks are percent_rank within the session, over names with a
-- value only (a NULL feature gets a NULL rank, never the bottom rank).
with r as (
    select b.bar_id, b.instrument_id, b.trade_date, b.ret_1d, t.ret_63d, t.mom_12_1, t.vol_63,
           i.ret_1d as bench_ret_1d, i.ret_63d as bench_ret_63d
    from {{ ref('int_bars__adjusted_returns') }} b
    join {{ ref('int_features__technical') }} t using (bar_id)
    left join {{ ref('int_index__daily') }} i
        on i.trade_date = b.trade_date and i.index_code = '{{ var("benchmark_index") }}'
)
select
    bar_id, instrument_id, trade_date,
    {{ full('regr_slope(ret_1d, bench_ret_1d)', 60) }} as beta_60,
    ret_63d - bench_ret_63d                            as rel_strength_63,
    case when mom_12_1 is not null then
        percent_rank() over (partition by trade_date, mom_12_1 is null order by mom_12_1) end as xs_rank_mom_12_1,
    case when vol_63 is not null then
        percent_rank() over (partition by trade_date, vol_63 is null order by vol_63) end   as xs_rank_vol_63
from r
