# ADR-0011: Live NSE/BSE market data through the Live-NSE-BSE MCP, as snapshots

**Status:** accepted · 2026-12

## Context
The portfolio review (ADR-0010) could not report P/E, dividend yield or news, because
Kite does not serve them. The maintainer asked for
[whatifnse/Live-NSE-BSE-MCP](https://github.com/whatifnse/Live-NSE-BSE-MCP) to be added
as an upstream with its functionality included. It is an MCP server over IndianAPI
(fundamentals, analyst targets, news, market lists, mutual funds, commodities). It needs
an IndianAPI key, and it is Python we would have to run. Two facts at the pinned commit
shape the design:
- its config reads `.env` from the working directory;
- its stdio console script does not start the server.

## Decision
- **Pinned like every upstream** (`vendor.lock.json`). A git submodule is not possible,
  for the same reason as in ADR-0009.
- **Served to agents by `tst vendor serve`, never from `vendor/`.** uv builds the package
  from the upstream's git URL at the locked commit into an isolated, throwaway
  environment. The process starts in an empty directory, in Python's isolated mode, and
  its environment holds PATH, HOME, uv's settings and `ISE_API_KEY` only. The `serve`
  block in the lock names the package, module and secret. Moving the pin moves the code
  that runs, so it stays a maintainer decision. Nothing in the pipeline, toolkit or CI
  calls the launcher. Rule 5 still holds: `vendor/` is read, never imported or executed.
- **Snapshots, like Kite.** Agents save tool results verbatim under `data/nse_bse/<date>/`.
  The `nse_bse` dlt source lands them. The repository never calls IndianAPI.
- **Land in shapes that survive change.** IndianAPI's JSON differs per endpoint and is not
  versioned:
  - every scalar lands as one long-form row;
  - market-list rows land with field aliases resolved and the raw item kept;
  - every file lands verbatim as a document.

  Resolving aliases at landing departs from "dlt lands raw only". Values are untouched,
  and staging owns every parse and cast.
- **One rule set for headline numbers.** `seeds/fundamental_metric_map.csv` picks the P/E,
  dividend yield and the rest, by priority, with excluded sections (peers, statements,
  forecasts). dbt and the review both apply it, and a test holds DuckDB's and Python's
  regex engines to the same answers on it. The report names the source field of each
  number.
- **Point in time, never in a backtest.** Fundamentals as reported on a day carry
  look-ahead into any history built from them.

## Consequences
- The review reports valuation, income, analyst targets, headlines and market-list
  appearances, and it gives names outside the universe a sector. Gaps are explicit.
- The first server start builds an environment (`--warm` does it ahead of time). Every
  tool call spends the user's IndianAPI quota.
- If IndianAPI renames a field, the seed's rules may stop matching. The number then shows
  as missing, not wrong, and the fix is a reviewed change to the seed.
