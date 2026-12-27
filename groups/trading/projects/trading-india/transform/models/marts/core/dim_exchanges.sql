select exchange_code, mic, exchange_name, country_code, timezone
from {{ ref('exchanges') }}
