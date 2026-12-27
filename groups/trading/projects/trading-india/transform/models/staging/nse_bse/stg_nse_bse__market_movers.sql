-- Tickers lose their exchange suffix (RELIANCE.NS -> RELIANCE) so they meet the
-- desk's symbols; percent changes become fractions.
with src as (
    {{ optional_source('nse_bse', 'nse_bse_market_movers', {
        'mover_id': 'varchar', 'snapshot_date': 'date', 'tool': 'varchar', 'list_name': 'varchar',
        'rank': 'bigint', 'ticker': 'varchar', 'company_name': 'varchar', 'price': 'varchar',
        'percent_change': 'varchar', 'volume': 'varchar', 'year_high': 'varchar',
        'year_low': 'varchar', 'exchange': 'varchar', 'raw_item': 'varchar'}) }}
)
select
    mover_id, snapshot_date, tool, list_name, rank,
    nullif(regexp_replace(upper(trim(ticker)), '[.:](NS|NSE|BO|BSE)$', ''), '')          as tradingsymbol,
    company_name,
    try_cast(trim(replace(replace(price, ',', ''), '%', '')) as double)                   as last_price,
    try_cast(trim(replace(replace(percent_change, ',', ''), '%', '')) as double) / 100.0  as percent_change,
    try_cast(trim(replace(volume, ',', '')) as double)                                    as volume,
    try_cast(trim(replace(year_high, ',', '')) as double)                                 as year_high,
    try_cast(trim(replace(year_low, ',', '')) as double)                                  as year_low,
    upper(exchange)                                                                       as exchange_code,
    raw_item
from src
