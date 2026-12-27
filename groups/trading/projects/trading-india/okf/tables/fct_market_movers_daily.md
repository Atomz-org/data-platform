---
type: Table
title: fct_market_movers_daily
description: Instruments on IndianAPI's market lists per snapshot (trending, 52-week,
  most active, price shockers).
okf_x_source_of_truth: true
okf_x_table_confidence: 1.0
okf_x_concept: PriceBar
okf_x_layer: marts
okf_x_grain: null
okf_x_columns_withheld: 0
okf_x_kg_node: model:fct_market_movers_daily
---

# Schema

| Column | Type | Role | Description | Confidence |
|---|---|---|---|---|
| `company_name` | VARCHAR | free_text | Unstructured text. Never a dimension. | 1.00 |
| `exchange_code` | VARCHAR | foreign_key | Reference to another concept instance. FK to [dim_exchanges](/tables/dim_exchanges.md) | 1.00 |
| `in_research_universe` | BOOLEAN | flag | A true/false state of the row. Passes through staging; never aggregated. | 1.00 |
| `instrument_id` | VARCHAR | foreign_key | Reference to another concept instance. FK to [dim_instruments](/tables/dim_instruments.md) | 1.00 |
| `last_price` | DECIMAL | unit_price | Price or level of one unit. Non-additive — never summed across rows. Qualified by a sibling currency_code. Passes staging unrounded. | 1.00 |
| `list_name` | VARCHAR | status_enum | Lifecycle state. Monitored for category drift. | 1.00 |
| `mover_id` | VARCHAR | natural_key | Business key from the source system. (primary key) | 1.00 |
| `percent_change` | DECIMAL | return_fraction | A period return as a fraction (0.012 = 1.2%). Compounds, never sums across instruments; averaging is a measure, not a total. | 1.00 |
| `rank` | BIGINT | ordinal | A position in an ordered list (a rank on a market list, a value's place in a payload). Ordered and compared, never summed or averaged; a part of the row's key, never the key itself. | 1.00 |
| `snapshot_date` | TIMESTAMP | event_time | When the event occurred. Candidate agg time dimension. | 1.00 |
| `tool` | VARCHAR | status_enum | Lifecycle state. Monitored for category drift. | 1.00 |
| `tradingsymbol` | VARCHAR | foreign_key | Reference to another concept instance. FK to [dim_instruments](/tables/dim_instruments.md) | 1.00 |
| `volume` | BIGINT | quantity | Countable measure. | 1.00 |
| `year_high` | DECIMAL | unit_price | Price or level of one unit. Non-additive — never summed across rows. Qualified by a sibling currency_code. Passes staging unrounded. | 1.00 |
| `year_low` | DECIMAL | unit_price | Price or level of one unit. Non-additive — never summed across rows. Qualified by a sibling currency_code. Passes staging unrounded. | 1.00 |

# Concept

Instantiates [PriceBar](/concepts/PriceBar.md).

# Metrics

* [market_list_appearances](/metrics/market_list_appearances.md)
* [mean_listed_percent_change](/metrics/mean_listed_percent_change.md)

# Lineage

* **Upstream:** [dim_instruments](/tables/dim_instruments.md), `stg_nse_bse__market_movers`
* **Read by:** `report_index` (trading-science-desk), `report_metrics_market_list_appearances` (trading-science-desk), `report_metrics_mean_listed_percent_change` (trading-science-desk)

# Governance

* **Policy** `entity-requires-identity` (error) — A class with no identity property cannot participate in a derived join, so every BI and MDL projection of it is a guess.
