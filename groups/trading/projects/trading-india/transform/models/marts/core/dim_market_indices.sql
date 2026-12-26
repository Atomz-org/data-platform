select index_code, yahoo_symbol, index_name, exchange_code, is_volatility_index
from {{ ref('market_indices') }}
