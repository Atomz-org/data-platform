---
type: Table
title: dim_trading_calendar
description: Observed NSE sessions.
okf_x_source_of_truth: true
okf_x_table_confidence: 1.0
okf_x_concept: null
okf_x_layer: marts
okf_x_grain: null
okf_x_columns_withheld: 0
okf_x_kg_node: model:dim_trading_calendar
---

# Schema

| Column | Type | Role | Description | Confidence |
|---|---|---|---|---|
| `days_since_prior_session` | BIGINT | quantity | Countable measure. | 1.00 |
| `is_month_end_session` | BOOLEAN | flag | A true/false state of the row. Passes through staging; never aggregated. | 1.00 |
| `is_week_end_session` | BOOLEAN | flag | A true/false state of the row. Passes through staging; never aggregated. | 1.00 |
| `session_index` | BIGINT | ordinal | A position in an ordered list (a rank on a market list, a value's place in a payload). Ordered and compared, never summed or averaged; a part of the row's key, never the key itself. | 1.00 |
| `trade_date` | TIMESTAMP | event_time | When the event occurred. Candidate agg time dimension. | 1.00 |

# Lineage

* **Upstream:** `stg_market_data__index_bars`

# Governance

* **Decision** ADR-0013 — a concept on every node, from dlt extraction to the answers (accepted · 2026-12)
