-- How many strategy revisions reached each stage, and where they died.
select stage, count(distinct strategy_id || '-' || revision) as revisions,
       count(*) filter (where verdict = 'pass') as passed,
       count(*) filter (where verdict = 'fail') as failed,
       count(*) filter (where verdict = 'warn') as warned
from {{ ref('fct_backtest_trials') }}
where stage <> 'V2sweep'
group by stage
