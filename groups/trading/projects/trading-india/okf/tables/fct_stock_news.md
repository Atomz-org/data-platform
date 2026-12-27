---
type: Table
title: fct_stock_news
description: News headlines per company per snapshot.
okf_x_source_of_truth: true
okf_x_table_confidence: 1.0
okf_x_concept: PriceBar
okf_x_layer: marts
okf_x_grain: null
okf_x_columns_withheld: 0
okf_x_kg_node: model:fct_stock_news
---

# Schema

| Column | Type | Role | Description | Confidence |
|---|---|---|---|---|
| `headline` | VARCHAR | free_text | Unstructured text. Never a dimension. | 1.00 |
| `instrument_id` | VARCHAR | foreign_key | Reference to another concept instance. FK to [dim_instruments](/tables/dim_instruments.md) | 1.00 |
| `news_id` | VARCHAR | natural_key | Business key from the source system. (primary key) | 1.00 |
| `news_source` | VARCHAR | free_text | Unstructured text. Never a dimension. | 1.00 |
| `published` | VARCHAR | free_text | Unstructured text. Never a dimension. | 1.00 |
| `snapshot_date` | TIMESTAMP | event_time | When the event occurred. Candidate agg time dimension. | 1.00 |
| `tradingsymbol` | VARCHAR | foreign_key | Reference to another concept instance. FK to [dim_instruments](/tables/dim_instruments.md) | 1.00 |
| `url` | VARCHAR | free_text | Unstructured text. Never a dimension. | 1.00 |

# Concept

Instantiates [PriceBar](/concepts/PriceBar.md).

# Metrics

* [news_items](/metrics/news_items.md)

# Lineage

* **Upstream:** [dim_instruments](/tables/dim_instruments.md), `stg_nse_bse__news`
* **Read by:** `report_index` (trading-science-desk), `report_metrics_news_items` (trading-science-desk)

# Governance

* **Policy** `entity-requires-identity` (error) — A class with no identity property cannot participate in a derived join, so every BI and MDL projection of it is a guess.
