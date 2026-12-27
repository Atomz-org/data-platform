# Scope — groups/trading/projects/trading-india

This workspace is one project of the `trading` group. Every model in it is a
mart of `trading-india` (MDL catalog `trading`, schema `trading_india`),
addressed by its model name; the engine maps that name to the project's own warehouse.

- Answer only from the models, cubes and rules in this workspace. Another
  project's tables are not visible here and are never guessed at or joined.
- Columns that hold personal data are absent from this workspace by design.
  A question that needs one has no answer here, and saying so is the answer.
- Every query is planned through the MDL, dry-run, row-limited and recorded
  before it runs. Write one `SELECT` over model names exactly as listed.
- A governed number is its metric: answer it from the cube `dim_broker_accounts_metrics` or from `query_metrics`, never by recomputing it in SQL.
- A price is a unit price and a percentage is already a ratio: neither is
  summed or averaged across rows. Money is additive within one currency.

## Models

- `dim_broker_accounts`
- `dim_exchanges`
- `dim_instruments`
- `dim_market_indices`
- `dim_strategies`
- `dim_trading_calendar`
- `fct_account_funds_daily`
- `fct_backtest_trials`
- `fct_broker_orders`
- `fct_broker_prices_daily`
- `fct_broker_trades`
- `fct_daily_bars`
- `fct_feature_store_daily`
- `fct_gtt_triggers_daily`
- `fct_index_daily`
- `fct_market_movers_daily`
- `fct_market_regimes_daily`
- `fct_market_state_daily`
- `fct_mf_holdings_daily`
- `fct_mf_orders`
- `fct_mf_sips_daily`
- `fct_model_forecasts_daily`
- `fct_portfolio_holdings_daily`
- `fct_portfolio_positions_daily`
- `fct_stock_fundamentals_daily`
- `fct_stock_news`
- `fct_strategy_leaderboard`
- `fct_strategy_signals_daily`
- `rpt_research_funnel`
