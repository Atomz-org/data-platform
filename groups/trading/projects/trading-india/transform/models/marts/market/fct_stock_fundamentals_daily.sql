-- One row per company per snapshot: the headline numbers picked from IndianAPI's
-- payload by seeds/fundamental_metric_map.csv. For each metric the lowest-priority
-- rule that matches wins, then the stock payload before the target-price payload,
-- then document order; peers, statements and forecasts never supply one. The
-- portfolio review applies the same seed (trading_india.sources.nse_bse).
with metrics as (
    select * from {{ ref('stg_nse_bse__stock_metrics') }}
),
rules as (
    select metric, cast(priority as integer) as priority, kind, cast(scale as double) as scale, pattern
    from {{ ref('fundamental_metric_map') }}
    where metric <> '__exclude__'
),
excluded as (
    select pattern from {{ ref('fundamental_metric_map') }} where metric = '__exclude__'
),
candidates as (
    select m.snapshot_date, m.tradingsymbol, m.tool, m.seq, m.section, m.metric_key,
           m.value_text, m.value_number, r.metric, r.priority, r.kind, r.scale
    from metrics as m
    cross join excluded as x
    inner join rules as r on regexp_matches(m.match_text, r.pattern)
    where not regexp_matches(m.section, x.pattern)
      and (r.kind = 'text' or m.value_number is not null)
),
picked as (
    select *
    from candidates
    qualify row_number() over (partition by snapshot_date, tradingsymbol, metric
                               order by priority, tool, seq) = 1
),
wide as (
    select
        snapshot_date, tradingsymbol,
        max(case when metric = 'company_name'   then value_text end)           as company_name,
        max(case when metric = 'industry'       then value_text end)           as industry,
        max(case when metric = 'pe_ratio'       then value_number * scale end) as pe_ratio,
        max(case when metric = 'pb_ratio'       then value_number * scale end) as pb_ratio,
        max(case when metric = 'dividend_yield' then value_number * scale end) as dividend_yield,
        max(case when metric = 'roe'            then value_number * scale end) as roe,
        max(case when metric = 'eps'            then value_number * scale end) as eps,
        max(case when metric = 'market_cap'     then value_number * scale end) as market_cap,
        max(case when metric = 'last_price'     then value_number * scale end) as last_price,
        max(case when metric = 'year_high'      then value_number * scale end) as year_high,
        max(case when metric = 'year_low'       then value_number * scale end) as year_low,
        max(case when metric = 'target_price'   then value_number * scale end) as target_price,
        max(case when metric = 'pe_ratio'       then section || ':' || metric_key end) as pe_ratio_key,
        max(case when metric = 'dividend_yield' then section || ':' || metric_key end) as dividend_yield_key
    from picked
    group by 1, 2
),
sector_hits as (
    select w.snapshot_date, w.tradingsymbol, s.sector
    from wide as w
    inner join {{ ref('industry_sector_map') }} as s on regexp_matches(coalesce(w.industry, ''), s.pattern)
    qualify row_number() over (partition by w.snapshot_date, w.tradingsymbol
                               order by cast(s.priority as integer)) = 1
)
select
    cast(w.snapshot_date as varchar) || '|' || w.tradingsymbol           as fundamentals_id,
    w.snapshot_date,
    w.tradingsymbol,
    i.instrument_id,
    w.company_name,
    w.industry,
    coalesce(i.sector, h.sector)                                         as desk_sector,
    case when i.sector is not null then 'desk'
         when h.sector is not null then 'industry' end                   as sector_source,
    i.instrument_id is not null                                          as in_research_universe,
    w.pe_ratio, w.pb_ratio, w.dividend_yield, w.roe, w.eps, w.market_cap,
    w.last_price, w.year_high, w.year_low, w.target_price,
    case when w.target_price > 0 and w.last_price > 0
         then w.target_price / w.last_price - 1 end                      as target_upside,
    w.pe_ratio_key, w.dividend_yield_key
from wide as w
left join {{ ref('dim_instruments') }} as i on i.instrument_id = w.tradingsymbol
left join sector_hits as h on h.snapshot_date = w.snapshot_date and h.tradingsymbol = w.tradingsymbol
