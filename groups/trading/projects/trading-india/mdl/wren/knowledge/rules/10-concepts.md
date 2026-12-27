# Concepts

What each model is an instance of, and how a row is identified.

| model | concept | identity | meaning |
|---|---|---|---|
| `dim_broker_accounts` | BrokerAccount | account_ref | One brokerage account's entitlements (exchanges, products, order types). Identified by a one-way reference, never by the client ID, name or email. |
| `dim_exchanges` | Exchange | exchange_code | A regulated venue that lists instruments and publishes the official session prices. |
| `dim_instruments` | Instrument | instrument_id | One listed equity, identified by its exchange symbol, quoted in INR. |
| `dim_market_indices` | MarketIndex | index_code | A published index level series (NIFTY 50, NIFTY BANK, India VIX) used as benchmark or market state. |
| `dim_strategies` | Strategy | strategy_id | An implemented, versioned trading rule: a hypothesis, its parameters and grid, the features it reads and whether it needs F&O. A new idea is a new revision. |
| `dim_trading_calendar` | — | — |  |
| `fct_account_funds_daily` | GttTrigger | gtt_key | One good-till-triggered order standing in the account on one snapshot date - type, status, trigger prices and its first leg. Created by the account holder in Kite, never by the desk. |
| `fct_backtest_trials` | BacktestTrial | trial_id | One validation-stage run (R, B, V1-V6) of one strategy revision on one data window, as written to the hash-chained research ledger. Every trial counts toward the deflated-Sharpe trial total; none is ever deleted. |
| `fct_broker_orders` | PriceBar | bar_id | One instrument's open/high/low/close/volume for one exchange session. Prices are never summed. |
| `fct_broker_prices_daily` | PriceBar | bar_id | One instrument's open/high/low/close/volume for one exchange session. Prices are never summed. |
| `fct_broker_trades` | PriceBar | bar_id | One instrument's open/high/low/close/volume for one exchange session. Prices are never summed. |
| `fct_daily_bars` | PriceBar | bar_id | One instrument's open/high/low/close/volume for one exchange session. Prices are never summed. |
| `fct_feature_store_daily` | PriceBar | bar_id | One instrument's open/high/low/close/volume for one exchange session. Prices are never summed. |
| `fct_gtt_triggers_daily` | PriceBar | bar_id | One instrument's open/high/low/close/volume for one exchange session. Prices are never summed. |
| `fct_index_daily` | IndexLevel | index_bar_id | One index's level for one session. |
| `fct_market_movers_daily` | PriceBar | bar_id | One instrument's open/high/low/close/volume for one exchange session. Prices are never summed. |
| `fct_market_regimes_daily` | MarketRegime | regime_id | The benchmark's causal regime (calm / normal / stressed) and GARCH(1,1) volatility forecast for one session. |
| `fct_market_state_daily` | MarketState | market_state_id | A rule-based reading of the benchmark on one session (trailing-year volatility percentile and 200-session trend). The transparent baseline a learned MarketRegime has to beat. |
| `fct_mf_holdings_daily` | GttTrigger | gtt_key | One good-till-triggered order standing in the account on one snapshot date - type, status, trigger prices and its first leg. Created by the account holder in Kite, never by the desk. |
| `fct_mf_orders` | GttTrigger | gtt_key | One good-till-triggered order standing in the account on one snapshot date - type, status, trigger prices and its first leg. Created by the account holder in Kite, never by the desk. |
| `fct_mf_sips_daily` | GttTrigger | gtt_key | One good-till-triggered order standing in the account on one snapshot date - type, status, trigger prices and its first leg. Created by the account holder in Kite, never by the desk. |
| `fct_model_forecasts_daily` | ModelForecast | forecast_id | One model's walk-forward, purged, out-of-sample probability that a long entered on that session closes in profit under the triple barrier (the meta-label). |
| `fct_portfolio_holdings_daily` | PriceBar | bar_id | One instrument's open/high/low/close/volume for one exchange session. Prices are never summed. |
| `fct_portfolio_positions_daily` | GttTrigger | gtt_key | One good-till-triggered order standing in the account on one snapshot date - type, status, trigger prices and its first leg. Created by the account holder in Kite, never by the desk. |
| `fct_stock_fundamentals_daily` | PriceBar | bar_id | One instrument's open/high/low/close/volume for one exchange session. Prices are never summed. |
| `fct_stock_news` | PriceBar | bar_id | One instrument's open/high/low/close/volume for one exchange session. Prices are never summed. |
| `fct_strategy_leaderboard` | BacktestTrial | trial_id | One validation-stage run (R, B, V1-V6) of one strategy revision on one data window, as written to the hash-chained research ledger. Every trial counts toward the deflated-Sharpe trial total; none is ever deleted. |
| `fct_strategy_signals_daily` | Signal | signal_id | One validated strategy's target portfolio weight for one instrument after one session close. |
| `rpt_research_funnel` | ValidationStage | stage | One stage of the pre-registered validation pipeline (R, B, V1-V6) and how the strategy revisions that reached it fared. The pass bars are gate.yaml's, fixed before results. |

## Column roles

Every column carries `pf.role` in the manifest. What a role means for a query:

| role | rule |
|---|---|
| `event_time` | the time axis; the default for any trend or period |
| `flag` | true/false; count the trues |
| `foreign_key` | a join to another model along a declared relationship |
| `free_text` | as named |
| `money_amount` | additive within one currency; the sibling currency_code says which |
| `natural_key` | identity of the row; count it, never sum it |
| `ordinal` | as named |
| `probability` | as named |
| `quantity` | additive count or volume; never money |
| `rate_fraction` | as named |
| `ratio_statistic` | as named |
| `reference_date` | a date attribute, not the time axis |
| `return_fraction` | as named |
| `status_enum` | a fixed set of values; see the enumerations |
| `surrogate_key` | as named |
| `unit_price` | a price per unit — never summed, never averaged across rows; weight by quantity or take a ratio of additive parts |
| `weight` | as named |
