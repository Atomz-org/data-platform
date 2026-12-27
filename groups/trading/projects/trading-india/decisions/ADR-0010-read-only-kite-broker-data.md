# ADR-0010: Read Zerodha Kite through its MCP, read-only, as snapshots

**Status:** accepted · 2026-12

## Context
The desk was asked to read the user's own Zerodha account and to review it the way a
hedge fund manager would (after Kushal Banda's "AI Hedge Fund Manager Using Zerodha's MCP &
OpenAI", 2025). Before this, rule 1 said nothing here calls a broker API. Zerodha's
official Kite MCP server (hosted at mcp.kite.trade, OAuth; source pinned as
`vendor/kite-mcp-server`) groups its tools by mode. `orders` holds both `list` and
`place`, so a per-tool permission cannot separate reading from trading.

## Decision
- **Read-only, enforced by mode.** `gate.yaml` `broker:` allow-lists the read modes of
  each Kite tool. `tst gate hook` refuses every other `mcp__kite__*` call in Claude Code,
  including unknown tools and modes (an allow-list, so a new write mode stays refused).
  The Gemini CLI and Qwen Code configs generated from `.mcp.json` exclude the
  write-bearing tools (`orders`, `gtt`, `alerts`). Every agent's instructions carry
  rule 1. Kite's own order approval is the last line for clients with neither guard.
- **No credentials in the repository.** The OAuth session lives in the agent's MCP
  client. The pipeline never calls Kite: an agent saves read results verbatim as
  `data/kite/<date>/*.json`, and the `kite` dlt source lands those files.
- **Personal data stays local.** `data/` is gitignored. The profile lands entitlements
  only; the client ID, name, email and avatar are dropped at ingest. The account is
  keyed by a salted hash. These are the two exceptions to ADR-0001's raw-only ingest.
  Holdings never reach STATE.md, the ledger, PR reports or the knowledge graph (schema
  only).
- **Numbers before narrative.** `tst portfolio review` computes the review: value, P&L,
  sector and concentration, risk from Kite candles, policy breaches and an
  inverse-volatility or HRP proposal within the caps, net of NSE costs. The
  `hedge-fund-manager` skill narrates it. A cap is never broken to stay fully invested;
  the remainder is shown as cash.
- **Research stays independent.** The research loop never reads the account. Desk signals
  are compared with real holdings only on real (non-synthetic) data.

## Consequences
The review works with any MCP-capable agent and needs no Kite Connect subscription. An
unattended scheduled review may stop at Kite's daily 06:00 IST re-login, and says so.
Fundamentals (P/E, dividend yield) and news are not in Kite; the review names that gap
instead of filling it. Loosening `config/portfolio_policy.yaml` is a maintainer decision
(gate.yaml).
