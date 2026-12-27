-- Coin mutual fund holdings per snapshot, valued at the last NAV. Units are fractional,
-- so they stay apart from the demat holdings. market_value and cost_value add across
-- funds of one snapshot, never across snapshots.
select
    holding_id, account_ref, snapshot_date, tradingsymbol as isin, fund, folio,
    units, average_price, last_price,
    round(units * last_price, 2)                         as market_value,
    round(units * average_price, 2)                      as cost_value,
    round(units * (last_price - average_price), 2)       as unrealised_pnl,
    reported_pnl,
    case when average_price > 0 then last_price / average_price - 1 end as return_on_cost
from {{ ref('stg_kite__mf_holdings') }}
