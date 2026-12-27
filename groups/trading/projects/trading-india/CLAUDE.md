# trading-india — project context

@kg/context_card.md

The NSE large-cap research desk: 30 instruments, NIFTY 50 / NIFTY BANK / India VIX,
daily bars from 2016. Group rules are in `../../CLAUDE.md`; repo rules are in the root
`CLAUDE.md`.

## Pipeline (src/trading_india/pipeline.py)

| stage | does | writes |
|---|---|---|
| ingest | dlt: `market_data` (synthetic or Yahoo), `strategy_library` (vendored cards + registry); `kite` and `nse_bse` when snapshots exist | raw schemas, `contracts/annotations.yaml` |
| transform | dbt seed + build (excluding `tag:research`) | staging → intermediate → marts core/science |
| science | regimes (GMM) + GARCH(1,1), walk-forward purged ML ensemble | `data/research/*.parquet`, `research/<mode>/model_scores.json` |
| loop | proposer → R/B/V1…V6 per strategy → signals + HRP | `research/<mode>/` ledger, cards, holdout, portfolio; `STATE.md` |
| land | dlt: `research_ledger` (trials, signals, forecasts, regimes) | raw research schema |
| research | dbt build `tag:research` | marts/strategy, semantic metrics |
| graph | `tst kg build` (or `pf kg build` inside data-platform) | `kg/graph.json`, `kg/context_card.md` |

## Conventions

- Strategies return **target weights decided at the close**. The engine trades them at
  the next open and charges `config/costs_nse_equity.yaml`. Never shift weights in a
  strategy.
- Features come from `marts.fct_feature_store_daily` through `science/panel.py`. A new
  feature is added in dbt (`int_features__technical.sql`) and documented with a role
  before any strategy reads it.
- `research/<mode>/` is per data mode, so synthetic trials never count against
  real-data strategies. `research/leads/` holds ideas, which are not per mode.
- Kite (`data/kite/`) and Live-NSE-BSE (`data/nse_bse/`) snapshots are gitignored and
  land only through `tst portfolio land` or ingest. Market fundamentals are
  point-in-time: no strategy, feature or backtest reads `marts/market` or
  `marts/portfolio`.
- Headline fundamentals are picked by `transform/seeds/fundamental_metric_map.csv`, which
  dbt and the portfolio review share. Change a rule there, never in one engine.
- Tests: `uv run pytest -q groups/trading/projects/trading-india/tests`.
