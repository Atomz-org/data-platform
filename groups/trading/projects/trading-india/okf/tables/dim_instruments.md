---
type: Table
title: dim_instruments
description: 'The traded universe: the current NIFTY 50 large caps.'
okf_x_source_of_truth: true
okf_x_table_confidence: 1.0
okf_x_concept: Instrument
okf_x_layer: marts
okf_x_grain: null
okf_x_columns_withheld: 0
okf_x_kg_node: model:dim_instruments
---

# Schema

| Column | Type | Role | Description | Confidence |
|---|---|---|---|---|
| `exchange_code` | VARCHAR | foreign_key | Reference to another concept instance. FK to [dim_exchanges](/tables/dim_exchanges.md) | 1.00 |
| `instrument_id` | VARCHAR | natural_key | Business key from the source system. (primary key) | 1.00 |
| `sector` | VARCHAR | status_enum | Lifecycle state. Monitored for category drift. | 1.00 |

# Concept

Instantiates [Instrument](/concepts/Instrument.md).

# Lineage

* **Upstream:** `stg_market_data__daily_bars`
* **Downstream:** [fct_broker_orders](/tables/fct_broker_orders.md), [fct_broker_trades](/tables/fct_broker_trades.md), [fct_gtt_triggers_daily](/tables/fct_gtt_triggers_daily.md), [fct_market_movers_daily](/tables/fct_market_movers_daily.md), [fct_portfolio_holdings_daily](/tables/fct_portfolio_holdings_daily.md), [fct_portfolio_positions_daily](/tables/fct_portfolio_positions_daily.md), [fct_stock_fundamentals_daily](/tables/fct_stock_fundamentals_daily.md), [fct_stock_news](/tables/fct_stock_news.md)
* **Read by:** `research_loop` (trading-science-desk)

# Governance

* **Policy** `entity-requires-identity` (error) — A class with no identity property cannot participate in a derived join, so every BI and MDL projection of it is a guess.
