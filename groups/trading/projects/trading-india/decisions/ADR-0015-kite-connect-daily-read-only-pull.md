# ADR-0015: A daily read-only Kite Connect pull, run in GitHub Actions

**Status:** accepted · 2026-12

## Context
ADR-0010 reads the account through the Kite MCP: an agent saves each read result as a
snapshot and the `kite` dlt source lands it. That needs an agent session every day, and the
MCP's read modes don't cover orders, trades, mutual fund orders, SIPs or GTTs as data to
keep. The user asked for every kind of account data, extracted daily by a GitHub Actions
workflow.

Kite Connect is Zerodha's REST API. A request carries an app's API key and an access token.
The token comes from one place only: the account holder signs in to Kite in a browser, Kite
redirects to the app with a request token, and the app exchanges it, signed with the API
secret, at `POST /session/token`. A token works until about 06:00 IST the next morning.

Three facts shape the design:
- Logging in for the user, with a stored password or TOTP, is not done. The holder signs in
  themselves.
- This repository is public, so its workflow logs and artifacts are readable by anyone.
- A Kite Connect token is not read-only. The client can only read, but whoever holds the
  token could trade.

## Decision
- **Rule 1 has a second read-only connection.** `tst kite pull` sends GET requests to the
  paths in `gate.yaml` `broker.kite_connect` and to nothing else. The client checks each
  path against its own copy of the list before any request leaves, and a test keeps that
  copy equal to `gate.yaml`. The one POST is the login exchange. No order, GTT or alert
  endpoint is reachable.
- **The holder logs in, once a day.** `tst kite login` opens Kite's login page in the
  holder's browser. It catches the redirect on 127.0.0.1, or takes the pasted URL, and
  exchanges the request token. It writes the token to the gitignored `secrets.toml` and,
  with `--push`, to the `kite` GitHub environment.
- **Credentials stay where they are needed.** The API key and API secret live in
  `secrets.toml`, which is gitignored and gate-blocked. The secret never leaves the holder's
  machine. The workflow gets the API key, the day's token, the account salt and, optionally,
  the client ID, all as secrets of the `kite` environment. That environment deploys from
  `main` only, so a workflow on another branch can't read them.
- **Nothing personal in the open.** The workflow runs on a schedule and by dispatch, never
  on a pull request. It writes a job summary with each endpoint's status and row count, and
  logs no holding, order or amount. It keeps its output, the snapshot and the review, only
  as an artifact encrypted with age to the holder's public key, for 30 days. Without a
  recipient it keeps nothing. `tst kite runs` downloads and decrypts the artifacts into
  `data/kite/<date>/` on the holder's machine.
- **One snapshot layout.** A pull writes the REST responses verbatim, in the folders ADR-0010
  defined, so the `kite` source, the marts and `tst portfolio review` read a pull and an MCP
  snapshot alike. Orders, trades, mutual fund orders, SIPs and GTTs are new resources with
  their own concepts.

## Consequences
- The holder signs in each trading day. A missed day fails that run with a message naming
  `tst kite login --push`.
- Daily candles need Kite Connect's historical-data add-on. Without it, the pull records the
  skip and the review reports its risk numbers as unavailable.
- The token in the `kite` environment could place orders if it leaked. Three things bound
  that:
  - it expires the next morning;
  - only `main`'s workflows can read it;
  - the holder can revoke it in Kite at any time.

  Registering a static IP for order APIs on the Kite app, where Zerodha offers it, rejects
  orders from a runner's IP too. docs/kite.md walks through these steps.
- Rule 7 now covers `secrets.toml` and the public logs.
