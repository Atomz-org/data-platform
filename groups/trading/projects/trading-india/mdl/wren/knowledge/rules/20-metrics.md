# Metrics

## Cube `dim_broker_accounts_metrics` on `dim_broker_accounts`

Ask it with `wren_cube` (MCP) or `pf tool wren cube <g> <p> --cube <name> --measures <m>
--dimensions <d>`: the engine writes the GROUP BY and the gate runs it. Only this
cube's own measures and dimensions go together.

Measures:

| measure | expression | meaning |
|---|---|---|
| `broker_accounts` | `count(distinct account_ref)` | Kite accounts |

Dimensions: `broker`, `has_fno_product`
Time dimensions: `as_of_date`

## Cube `fct_account_funds_daily_metrics` on `fct_account_funds_daily`

Ask it with `wren_cube` (MCP) or `pf tool wren cube <g> <p> --cube <name> --measures <m>
--dimensions <d>`: the engine writes the GROUP BY and the gate runs it. Only this
cube's own measures and dimensions go together.

Measures:

| measure | expression | meaning |
|---|---|---|
| `account_net_funds` | `sum(net)` | Net funds (INR) |
| `available_cash` | `sum(fct_account_funds_daily.available_cash)` | Available cash (INR) |

Dimensions: `segment`
Time dimensions: `snapshot_date`

## Cube `fct_backtest_trials_metrics` on `fct_backtest_trials`

Ask it with `wren_cube` (MCP) or `pf tool wren cube <g> <p> --cube <name> --measures <m>
--dimensions <d>`: the engine writes the GROUP BY and the gate runs it. Only this
cube's own measures and dimensions go together.

Measures:

| measure | expression | meaning |
|---|---|---|
| `avg_deflated_sharpe` | `sum(deflated_sharpe) / nullif(sum(case when deflated_sharpe is not null then 1 else 0 end), 0)` | Mean deflated Sharpe |
| `deflated_sharpe_count` | `sum(case when deflated_sharpe is not null then 1 else 0 end)` | Trials with a deflated Sharpe |
| `deflated_sharpe_sum` | `sum(deflated_sharpe)` | Deflated Sharpe sum |
| `strategies_tried` | `count(distinct strategy_id)` | Strategies tried |
| `trial_count` | `count(trial_id)` | Trials |
| `trials` | `count(trial_id)` | Trials run |

Dimensions: —
Time dimensions: —

## Cube `fct_broker_orders_metrics` on `fct_broker_orders`

Ask it with `wren_cube` (MCP) or `pf tool wren cube <g> <p> --cube <name> --measures <m>
--dimensions <d>`: the engine writes the GROUP BY and the gate runs it. Only this
cube's own measures and dimensions go together.

Measures:

| measure | expression | meaning |
|---|---|---|
| `complete_orders` | `sum(case when is_complete then 1 else 0 end)` | Completed orders |
| `filled_order_value` | `sum(filled_value)` | Filled order value (INR) |
| `order_completion_rate` | `sum(case when is_complete then 1 else 0 end) / nullif(count(order_key), 0)` | Share of orders completed |
| `orders_placed` | `count(order_key)` | Orders |

Dimensions: `status`, `transaction_type`
Time dimensions: `order_date`

## Cube `fct_broker_prices_daily_metrics` on `fct_broker_prices_daily`

Ask it with `wren_cube` (MCP) or `pf tool wren cube <g> <p> --cube <name> --measures <m>
--dimensions <d>`: the engine writes the GROUP BY and the gate runs it. Only this
cube's own measures and dimensions go together.

Measures:

| measure | expression | meaning |
|---|---|---|
| `broker_avg_daily_log_return` | `sum(log_ret_1d) / nullif(sum(case when log_ret_1d is not null then 1 else 0 end), 0)` | Mean daily log return (Kite) |
| `broker_log_return_sum` | `sum(log_ret_1d)` | Kite log return sum |
| `broker_return_sessions` | `sum(case when log_ret_1d is not null then 1 else 0 end)` | Kite sessions with a return |

Dimensions: `tradingsymbol`
Time dimensions: `trade_date`

## Cube `fct_broker_trades_metrics` on `fct_broker_trades`

Ask it with `wren_cube` (MCP) or `pf tool wren cube <g> <p> --cube <name> --measures <m>
--dimensions <d>`: the engine writes the GROUP BY and the gate runs it. Only this
cube's own measures and dimensions go together.

Measures:

| measure | expression | meaning |
|---|---|---|
| `fills` | `count(trade_key)` | Fills |
| `traded_value` | `sum(trade_value)` | Traded value (INR) |

Dimensions: `tradingsymbol`, `transaction_type`
Time dimensions: `trade_date`

## Cube `fct_daily_bars_metrics` on `fct_daily_bars`

Ask it with `wren_cube` (MCP) or `pf tool wren cube <g> <p> --cube <name> --measures <m>
--dimensions <d>`: the engine writes the GROUP BY and the gate runs it. Only this
cube's own measures and dimensions go together.

Measures:

| measure | expression | meaning |
|---|---|---|
| `avg_daily_log_return` | `sum(log_ret_1d) / nullif(count(bar_id), 0)` | Mean daily log return |
| `log_return_sq_sum` | `sum(log_ret_1d * log_ret_1d)` | Squared log return sum |
| `log_return_sum` | `sum(log_ret_1d)` | Log return sum |
| `mean_squared_log_return` | `sum(log_ret_1d * log_ret_1d) / nullif(count(bar_id), 0)` | Mean squared daily log return |
| `sessions` | `count(bar_id)` | Sessions |
| `traded_volume` | `sum(volume)` | Traded volume (shares) |
| `up_session_ratio` | `sum(case when ret_1d > 0 then 1 else 0 end) / nullif(count(bar_id), 0)` | Share of up sessions |
| `up_sessions` | `sum(case when ret_1d > 0 then 1 else 0 end)` | Up sessions |

Dimensions: —
Time dimensions: `trade_date`

## Cube `fct_gtt_triggers_daily_metrics` on `fct_gtt_triggers_daily`

Ask it with `wren_cube` (MCP) or `pf tool wren cube <g> <p> --cube <name> --measures <m>
--dimensions <d>`: the engine writes the GROUP BY and the gate runs it. Only this
cube's own measures and dimensions go together.

Measures:

| measure | expression | meaning |
|---|---|---|
| `gtt_count` | `count(gtt_key)` | GTTs |

Dimensions: `status`
Time dimensions: `snapshot_date`

## Cube `fct_index_daily_metrics` on `fct_index_daily`

Ask it with `wren_cube` (MCP) or `pf tool wren cube <g> <p> --cube <name> --measures <m>
--dimensions <d>`: the engine writes the GROUP BY and the gate runs it. Only this
cube's own measures and dimensions go together.

Measures:

| measure | expression | meaning |
|---|---|---|
| `index_sessions` | `count(index_bar_id)` | Benchmark sessions |

Dimensions: —
Time dimensions: —

## Cube `fct_market_movers_daily_metrics` on `fct_market_movers_daily`

Ask it with `wren_cube` (MCP) or `pf tool wren cube <g> <p> --cube <name> --measures <m>
--dimensions <d>`: the engine writes the GROUP BY and the gate runs it. Only this
cube's own measures and dimensions go together.

Measures:

| measure | expression | meaning |
|---|---|---|
| `market_list_appearances` | `count(mover_id)` | Market list appearances |
| `mean_listed_percent_change` | `avg(percent_change)` | Mean move of listed stocks |

Dimensions: `in_research_universe`, `list_name`, `tool`
Time dimensions: `snapshot_date`

## Cube `fct_market_regimes_daily_metrics` on `fct_market_regimes_daily`

Ask it with `wren_cube` (MCP) or `pf tool wren cube <g> <p> --cube <name> --measures <m>
--dimensions <d>`: the engine writes the GROUP BY and the gate runs it. Only this
cube's own measures and dimensions go together.

Measures:

| measure | expression | meaning |
|---|---|---|
| `regime_sessions` | `count(regime_id)` | Regime sessions |

Dimensions: —
Time dimensions: —

## Cube `fct_mf_holdings_daily_metrics` on `fct_mf_holdings_daily`

Ask it with `wren_cube` (MCP) or `pf tool wren cube <g> <p> --cube <name> --measures <m>
--dimensions <d>`: the engine writes the GROUP BY and the gate runs it. Only this
cube's own measures and dimensions go together.

Measures:

| measure | expression | meaning |
|---|---|---|
| `mf_cost_value` | `sum(cost_value)` | Mutual fund cost (INR) |
| `mf_holdings_count` | `count(holding_id)` | Mutual fund holdings |
| `mf_market_value` | `sum(market_value)` | Mutual fund value (INR) |

Dimensions: `fund`
Time dimensions: `snapshot_date`

## Cube `fct_mf_orders_metrics` on `fct_mf_orders`

Ask it with `wren_cube` (MCP) or `pf tool wren cube <g> <p> --cube <name> --measures <m>
--dimensions <d>`: the engine writes the GROUP BY and the gate runs it. Only this
cube's own measures and dimensions go together.

Measures:

| measure | expression | meaning |
|---|---|---|
| `mf_invested_amount` | `sum(case when is_complete then amount else 0 end)` | Mutual fund orders completed (INR) |
| `mf_orders_count` | `count(order_key)` | Mutual fund orders |

Dimensions: `fund`, `status`, `transaction_type`
Time dimensions: `order_date`

## Cube `fct_mf_sips_daily_metrics` on `fct_mf_sips_daily`

Ask it with `wren_cube` (MCP) or `pf tool wren cube <g> <p> --cube <name> --measures <m>
--dimensions <d>`: the engine writes the GROUP BY and the gate runs it. Only this
cube's own measures and dimensions go together.

Measures:

| measure | expression | meaning |
|---|---|---|
| `active_sips` | `sum(case when is_active then 1 else 0 end)` | Active SIPs |
| `sip_instalment_amount` | `sum(case when is_active then instalment_amount else 0 end)` | Active SIP instalments (INR) |

Dimensions: `frequency`, `fund`, `status`
Time dimensions: `snapshot_date`

## Cube `fct_model_forecasts_daily_metrics` on `fct_model_forecasts_daily`

Ask it with `wren_cube` (MCP) or `pf tool wren cube <g> <p> --cube <name> --measures <m>
--dimensions <d>`: the engine writes the GROUP BY and the gate runs it. Only this
cube's own measures and dimensions go together.

Measures:

| measure | expression | meaning |
|---|---|---|
| `forecasts` | `count(forecast_id)` | Forecasts |
| `mean_forecast_probability` | `sum(prob_up) / nullif(count(forecast_id), 0)` | Mean forecast P(up) |
| `prob_up_sum` | `sum(prob_up)` | Sum of forecast probabilities |

Dimensions: —
Time dimensions: —

## Cube `fct_portfolio_holdings_daily_metrics` on `fct_portfolio_holdings_daily`

Ask it with `wren_cube` (MCP) or `pf tool wren cube <g> <p> --cube <name> --measures <m>
--dimensions <d>`: the engine writes the GROUP BY and the gate runs it. Only this
cube's own measures and dimensions go together.

Measures:

| measure | expression | meaning |
|---|---|---|
| `holdings_count` | `count(holding_id)` | Holdings |
| `portfolio_cost_value` | `sum(cost_value)` | Portfolio cost (INR) |
| `portfolio_market_value` | `sum(market_value)` | Portfolio market value (INR) |
| `portfolio_return_on_cost` | `sum(unrealised_pnl) / nullif(sum(cost_value), 0)` | Return on cost |
| `portfolio_unrealised_pnl` | `sum(unrealised_pnl)` | Unrealised P&L (INR) |

Dimensions: `in_research_universe`, `sector`
Time dimensions: `snapshot_date`

## Cube `fct_portfolio_positions_daily_metrics` on `fct_portfolio_positions_daily`

Ask it with `wren_cube` (MCP) or `pf tool wren cube <g> <p> --cube <name> --measures <m>
--dimensions <d>`: the engine writes the GROUP BY and the gate runs it. Only this
cube's own measures and dimensions go together.

Measures:

| measure | expression | meaning |
|---|---|---|
| `open_positions` | `count(position_id)` | Open positions |
| `positions_pnl` | `sum(pnl)` | Positions P&L (INR) |

Dimensions: `in_research_universe`
Time dimensions: `snapshot_date`

## Cube `fct_stock_fundamentals_daily_metrics` on `fct_stock_fundamentals_daily`

Ask it with `wren_cube` (MCP) or `pf tool wren cube <g> <p> --cube <name> --measures <m>
--dimensions <d>`: the engine writes the GROUP BY and the gate runs it. Only this
cube's own measures and dimensions go together.

Measures:

| measure | expression | meaning |
|---|---|---|
| `companies_with_fundamentals` | `count(distinct tradingsymbol)` | Companies with fundamentals |
| `mean_dividend_yield` | `avg(dividend_yield)` | Mean dividend yield |
| `median_pe_ratio` | `percentile_cont(0.5) within group (order by pe_ratio)` | Median P/E |

Dimensions: `desk_sector`, `in_research_universe`, `industry`
Time dimensions: `snapshot_date`

## Cube `fct_stock_news_metrics` on `fct_stock_news`

Ask it with `wren_cube` (MCP) or `pf tool wren cube <g> <p> --cube <name> --measures <m>
--dimensions <d>`: the engine writes the GROUP BY and the gate runs it. Only this
cube's own measures and dimensions go together.

Measures:

| measure | expression | meaning |
|---|---|---|
| `news_items` | `count(news_id)` | News headlines |

Dimensions: `news_source`, `tradingsymbol`
Time dimensions: `snapshot_date`

## Metric definitions

The governed definitions, as the semantic layer declares them.

| metric | type | model | how | unit | filter | meaning |
|---|---|---|---|---|---|---|
| `account_net_funds` | simple | `fct_account_funds_daily` | `sum(net)` |  |  | Net funds (INR) |
| `active_sips` | simple | `fct_mf_sips_daily` | `sum(case when is_active then 1 else 0 end)` |  |  | Active SIPs |
| `available_cash` | simple | `fct_account_funds_daily` | `sum(available_cash)` |  |  | Latest snapshot in the window; group by segment. |
| `avg_daily_log_return` | ratio | `fct_daily_bars` | `log_return_sum / sessions` |  |  | Group by instrument; a mean across instruments of different volatility is not a return anyone earned. |
| `avg_deflated_sharpe` | ratio | `fct_backtest_trials` | `deflated_sharpe_sum / deflated_sharpe_count` |  |  | Mean deflated Sharpe |
| `avg_gross_exposure` | ratio | `fct_strategy_signals_daily` | `gross_weight_sum / signal_sessions` |  |  | Mean gross exposure per session |
| `avg_trial_sharpe` | ratio | `fct_backtest_trials` | `sharpe_sum / sharpe_count` |  |  | Group by strategy. Averaging Sharpe ratios across strategies is not a portfolio Sharpe. |
| `benchmark_avg_daily_log_return` | ratio | `fct_index_daily` | `index_log_return_sum / index_sessions` |  |  | Benchmark mean daily log return |
| `broker_accounts` | simple | `dim_broker_accounts` | `count(distinct account_ref)` |  |  | Kite accounts |
| `broker_avg_daily_log_return` | ratio | `fct_broker_prices_daily` | `broker_log_return_sum / broker_return_sessions` |  |  | Group by tradingsymbol. Unadjusted closes, so a split day is in it. |
| `broker_log_return_sum` | simple | `fct_broker_prices_daily` | `sum(log_ret_1d)` |  |  | Kite log return sum |
| `broker_return_sessions` | simple | `fct_broker_prices_daily` | `sum(case when log_ret_1d is not null then 1 else 0 end)` |  |  | Kite sessions with a return |
| `companies_with_fundamentals` | simple | `fct_stock_fundamentals_daily` | `count(distinct tradingsymbol)` |  |  | Companies with fundamentals |
| `complete_orders` | simple | `fct_broker_orders` | `sum(case when is_complete then 1 else 0 end)` |  |  | Completed orders |
| `confident_calls` | simple | `fct_model_forecasts_daily` | `sum(case when prob_up > 0.5 and realised_ret_10d is not null then 1 else 0 end)` |  |  | Calls above 0.5 with a 10-day outcome |
| `confident_hits` | simple | `fct_model_forecasts_daily` | `sum(case when prob_up > 0.5 and realised_ret_10d > 0 then 1 else 0 end)` |  |  | Calls above 0.5 that rose in 10 days |
| `deflated_sharpe_count` | simple | `fct_backtest_trials` | `sum(case when deflated_sharpe is not null then 1 else 0 end)` |  |  | Trials with a deflated Sharpe |
| `deflated_sharpe_sum` | simple | `fct_backtest_trials` | `sum(deflated_sharpe)` |  |  | Deflated Sharpe sum |
| `filled_order_value` | simple | `fct_broker_orders` | `sum(filled_value)` |  |  | Filled order value (INR) |
| `fills` | simple | `fct_broker_trades` | `count(trade_key)` |  |  | Fills |
| `forecast_precision` | ratio | `fct_model_forecasts_daily` | `confident_hits / confident_calls` |  |  | Precision when P(up) > 0.5 |
| `forecasts` | simple | `fct_model_forecasts_daily` | `count(forecast_id)` |  |  | Forecasts |
| `gross_weight_sum` | simple | `fct_strategy_signals_daily` | `sum(gross_weight)` |  |  | Gross target weight sum |
| `gtt_count` | simple | `fct_gtt_triggers_daily` | `count(gtt_key)` |  |  | Latest snapshot in the window; group by status. |
| `holdings_count` | simple | `fct_portfolio_holdings_daily` | `count(holding_id)` |  |  | Holdings |
| `index_log_return_sum` | simple | `fct_index_daily` | `sum(log_ret_1d)` |  |  | Benchmark log return sum |
| `index_sessions` | simple | `fct_index_daily` | `count(index_bar_id)` |  |  | Benchmark sessions |
| `log_return_sq_sum` | simple | `fct_daily_bars` | `sum(log_ret_1d * log_ret_1d)` |  |  | Squared log return sum |
| `log_return_sum` | simple | `fct_daily_bars` | `sum(log_ret_1d)` |  |  | Log return sum |
| `market_list_appearances` | simple | `fct_market_movers_daily` | `count(mover_id)` |  |  | Rows on IndianAPI's market lists at the latest snapshot; group by list_name or tool. |
| `mean_dividend_yield` | simple | `fct_stock_fundamentals_daily` | `avg(dividend_yield)` |  |  | Mean dividend yield |
| `mean_forecast_probability` | ratio | `fct_model_forecasts_daily` | `prob_up_sum / forecasts` |  |  | Mean forecast P(up) |
| `mean_listed_percent_change` | simple | `fct_market_movers_daily` | `avg(percent_change)` |  |  | Mean move of listed stocks |
| `mean_squared_log_return` | ratio | `fct_daily_bars` | `log_return_sq_sum / sessions` |  |  | Mean squared daily log return |
| `median_pe_ratio` | simple | `fct_stock_fundamentals_daily` | `percentile_cont(0.5) within group (order by pe_ratio)` |  |  | Median trailing P/E of the companies with fundamentals; group by desk_sector. |
| `mf_cost_value` | simple | `fct_mf_holdings_daily` | `sum(cost_value)` |  |  | Mutual fund cost (INR) |
| `mf_holdings_count` | simple | `fct_mf_holdings_daily` | `count(holding_id)` |  |  | Mutual fund holdings |
| `mf_invested_amount` | simple | `fct_mf_orders` | `sum(case when is_complete then amount else 0 end)` |  |  | Completed orders' amounts; group by transaction_type for purchases and redemptions. |
| `mf_market_value` | simple | `fct_mf_holdings_daily` | `sum(market_value)` |  |  | Latest snapshot in the window; group by fund. |
| `mf_orders_count` | simple | `fct_mf_orders` | `count(order_key)` |  |  | Mutual fund orders |
| `news_items` | simple | `fct_stock_news` | `count(news_id)` |  |  | Headlines at the latest snapshot in the window; group by tradingsymbol. |
| `open_positions` | simple | `fct_portfolio_positions_daily` | `count(position_id)` |  |  | Open positions |
| `order_completion_rate` | ratio | `fct_broker_orders` | `complete_orders / orders_placed` |  |  | Share of orders completed |
| `orders_placed` | simple | `fct_broker_orders` | `count(order_key)` |  |  | Orders the holder placed, by order date; group by status or transaction_type. |
| `passed_trials` | simple | `fct_backtest_trials` | `sum(case when verdict = 'pass' then 1 else 0 end)` |  |  | Passed trials |
| `portfolio_cost_value` | simple | `fct_portfolio_holdings_daily` | `sum(cost_value)` |  |  | Portfolio cost (INR) |
| `portfolio_market_value` | simple | `fct_portfolio_holdings_daily` | `sum(market_value)` |  |  | Latest snapshot in the window; group by sector for exposure. |
| `portfolio_return_on_cost` | ratio | `fct_portfolio_holdings_daily` | `portfolio_unrealised_pnl / portfolio_cost_value` |  |  | Unrealised P&L over cost, at the latest snapshot in the window. |
| `portfolio_unrealised_pnl` | simple | `fct_portfolio_holdings_daily` | `sum(unrealised_pnl)` |  |  | Unrealised P&L (INR) |
| `positions_pnl` | simple | `fct_portfolio_positions_daily` | `sum(pnl)` |  |  | Positions P&L (INR) |
| `prob_up_sum` | simple | `fct_model_forecasts_daily` | `sum(prob_up)` |  |  | Sum of forecast probabilities |
| `realised_count` | simple | `fct_model_forecasts_daily` | `sum(case when realised_ret_10d is not null then 1 else 0 end)` |  |  | Forecasts with a realised 10-day return |
| `realised_up` | simple | `fct_model_forecasts_daily` | `sum(case when realised_ret_10d > 0 then 1 else 0 end)` |  |  | Forecasts followed by a positive 10-day return |
| `realised_up_rate` | ratio | `fct_model_forecasts_daily` | `realised_up / realised_count` |  |  | Realised up rate (10 sessions) |
| `realized_volatility_annualized` | derived | `fct_daily_bars` | `derived` |  |  | sqrt(252 x (E[r^2] - E[r]^2)) over the queried sessions, per instrument. |
| `regime_sessions` | simple | `fct_market_regimes_daily` | `count(regime_id)` |  |  | Group by regime_label for the share of sessions in each regime. |
| `sessions` | simple | `fct_daily_bars` | `count(bar_id)` |  |  | Sessions |
| `sharpe_count` | simple | `fct_backtest_trials` | `sum(case when sharpe is not null then 1 else 0 end)` |  |  | Trials with a Sharpe ratio |
| `sharpe_sum` | simple | `fct_backtest_trials` | `sum(sharpe)` |  |  | Sum of trial Sharpe ratios |
| `signal_sessions` | simple | `fct_strategy_signals_daily` | `count(distinct signal_date)` |  |  | Sessions with a signal |
| `sip_instalment_amount` | simple | `fct_mf_sips_daily` | `sum(case when is_active then instalment_amount else 0 end)` |  |  | Latest snapshot in the window; group by frequency. |
| `stage_pass_rate` | ratio | `fct_backtest_trials` | `passed_trials / trial_count` |  |  | Stage pass rate |
| `strategies_tried` | simple | `fct_backtest_trials` | `count(distinct strategy_id)` |  |  | Strategies tried |
| `traded_value` | simple | `fct_broker_trades` | `sum(trade_value)` |  |  | Quantity times price over fills; group by transaction_type for buys and sells. |
| `traded_volume` | simple | `fct_daily_bars` | `sum(volume)` |  |  | Traded volume (shares) |
| `trial_count` | simple | `fct_backtest_trials` | `count(trial_id)` |  |  | Trials |
| `trials` | simple | `fct_backtest_trials` | `count(trial_id)` |  |  | Trials run |
| `up_session_ratio` | ratio | `fct_daily_bars` | `up_sessions / sessions` |  |  | Share of up sessions |
| `up_sessions` | simple | `fct_daily_bars` | `sum(case when ret_1d > 0 then 1 else 0 end)` |  |  | Up sessions |
