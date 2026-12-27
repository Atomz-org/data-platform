with src as (
    {{ optional_source('nse_bse', 'nse_bse_news', {
        'news_id': 'varchar', 'snapshot_date': 'date', 'tradingsymbol': 'varchar',
        'headline': 'varchar', 'published': 'varchar', 'url': 'varchar', 'source': 'varchar'}) }}
)
select news_id, snapshot_date, upper(tradingsymbol) as tradingsymbol, headline, published, url,
       source as news_source
from src
