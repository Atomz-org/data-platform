-- IndianAPI sends numbers as text ("1,234.50", "2.3%"); value_number is the same
-- parse the portfolio review applies (trading_india.sources.nse_bse.number), and
-- match_text the same string its metric rules are matched against.
with src as (
    {{ optional_source('nse_bse', 'nse_bse_stock_metrics', {
        'metric_id': 'varchar', 'snapshot_date': 'date', 'tradingsymbol': 'varchar',
        'tool': 'varchar', 'seq': 'bigint', 'section': 'varchar', 'metric_key': 'varchar',
        'display_name': 'varchar', 'value_text': 'varchar'}) }}
)
select
    metric_id, snapshot_date, upper(tradingsymbol) as tradingsymbol, tool, seq,
    coalesce(section, '')                                                         as section,
    metric_key, display_name, value_text,
    try_cast(trim(replace(replace(value_text, ',', ''), '%', '')) as double)      as value_number,
    coalesce(section, '') || '|' || coalesce(metric_key, '') || '|' || coalesce(display_name, '')
                                                                                  as match_text
from src
