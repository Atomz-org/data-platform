---
type: Table
title: fct_portfolio_holdings_daily
description: Demat holdings per snapshot, valued at last price, weighted within the
  account, with sector and desk-universe membership. The portfolio review reads it.
okf_x_source_of_truth: true
okf_x_table_confidence: 1.0
okf_x_concept: PriceBar
okf_x_layer: marts
okf_x_grain: null
okf_x_columns_withheld: 0
okf_x_kg_node: model:fct_portfolio_holdings_daily
---

# Schema

| Column | Type | Role | Description | Confidence |
|---|---|---|---|---|
| `account_ref` | VARCHAR | foreign_key | Reference to another concept instance. FK to [dim_broker_accounts](/tables/dim_broker_accounts.md) | 1.00 |
| `average_price` | DECIMAL | unit_price | Price or level of one unit. Non-additive — never summed across rows. Qualified by a sibling currency_code. Passes staging unrounded. | 1.00 |
| `cost_value` | DECIMAL | money_amount | Monetary value. Requires a sibling currency_code. | 1.00 |
| `day_change_fraction` | DECIMAL | return_fraction | A period return as a fraction (0.012 = 1.2%). Compounds, never sums across instruments; averaging is a measure, not a total. | 1.00 |
| `holding_id` | VARCHAR | natural_key | Business key from the source system. (primary key) | 1.00 |
| `in_research_universe` | BOOLEAN | flag | A true/false state of the row. Passes through staging; never aggregated. | 1.00 |
| `last_price` | DECIMAL | unit_price | Price or level of one unit. Non-additive — never summed across rows. Qualified by a sibling currency_code. Passes staging unrounded. | 1.00 |
| `market_value` | DECIMAL | money_amount | Monetary value. Requires a sibling currency_code. | 1.00 |
| `portfolio_weight` | DECIMAL | weight | A portfolio weight as a fraction of capital. Sums to gross exposure within one strategy and session only. | 1.00 |
| `quantity` | BIGINT | quantity | Countable measure. | 1.00 |
| `return_on_cost` | DECIMAL | return_fraction | A period return as a fraction (0.012 = 1.2%). Compounds, never sums across instruments; averaging is a measure, not a total. | 1.00 |
| `sector` | VARCHAR | status_enum | Lifecycle state. Monitored for category drift. | 1.00 |
| `snapshot_date` | TIMESTAMP | event_time | When the event occurred. Candidate agg time dimension. | 1.00 |
| `tradingsymbol` | VARCHAR | foreign_key | Reference to another concept instance. FK to [dim_instruments](/tables/dim_instruments.md) | 1.00 |
| `unrealised_pnl` | DECIMAL | money_amount | Monetary value. Requires a sibling currency_code. | 1.00 |

# Concept

Instantiates [PriceBar](/concepts/PriceBar.md).

# Metrics

* [holdings_count](/metrics/holdings_count.md)
* [portfolio_cost_value](/metrics/portfolio_cost_value.md)
* [portfolio_market_value](/metrics/portfolio_market_value.md)
* [portfolio_return_on_cost](/metrics/portfolio_return_on_cost.md)
* [portfolio_unrealised_pnl](/metrics/portfolio_unrealised_pnl.md)

# Lineage

* **Upstream:** [dim_instruments](/tables/dim_instruments.md), `stg_kite__holdings`
* **Read by:** `report_metrics_holdings_count` (trading-science-desk), `report_metrics_portfolio_cost_value` (trading-science-desk), `report_metrics_portfolio_market_value` (trading-science-desk), `report_metrics_portfolio_return_on_cost` (trading-science-desk), `report_metrics_portfolio_unrealised_pnl` (trading-science-desk)

# Governance

* **Policy** `entity-requires-identity` (error) — A class with no identity property cannot participate in a derived join, so every BI and MDL projection of it is a guess.
