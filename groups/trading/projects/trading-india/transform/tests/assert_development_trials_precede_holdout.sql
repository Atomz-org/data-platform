-- No development-window trial may touch the sealed hold-out.
{{ config(tags=['research']) }}
with h as (select min(window_start) as holdout_start
           from {{ ref('fct_backtest_trials') }} where window_name = 'holdout')
select t.* from {{ ref('fct_backtest_trials') }} t, h
where t.window_name = 'development' and h.holdout_start is not null
  and t.window_end >= h.holdout_start
