-- A bar whose low is above its open or close, or whose high is below them, is a feed error.
select * from {{ ref('stg_market_data__daily_bars') }}
where low_price > least(open_price, close_price) + 1e-6
   or high_price < greatest(open_price, close_price) - 1e-6
