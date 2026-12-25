---
name: dlt-gdpr-dora-runtime
description: 'GDPR/DORA bind in run_source via opt-in tools; add_map mutates (pseudonyms idempotent), obs timestamps are local, pf dora audit reads them via the dlt kind, registry patch awaits #637'
type: project
status: active
agent: claude-code
---

GDPR and DORA are enforced inside `pf.runtime.dlt_runtime.run_source` via
`pf.runtime.compliance`, switched on per project by the opt-in `gdpr` / `dora`
tools in tools.yaml (never by the mere presence of governance/*.yaml). Three
traps found building it (2026-12-25):

1. dlt's `add_map` mutates the resource in place, and Dagster re-runs the same
   resource object, so a plain hashing map stacks and the second run stores a
   hash of a hash. Pseudonyms are therefore self-describing
   (`hmac256:<kid>:<hex>`) and the map passes them through unchanged.
2. `pf.obs` writes `datetime.now(UTC)` into a plain TIMESTAMP column; DuckDB
   stores it in the session (local) time zone, so naive values read back are
   local. Comparing them with `now(UTC)` is off by the UTC offset —
   `pf.tools.dora._aware` reads them with `.astimezone()`.
3. `platform/src/pf/vendor/registry.yaml` is still blocked by the unanchored
   `Edit(vendor/**)` deny (PR #637 open on 2026-12-25), so the registry entries
   for vendor/dlt, vendor/verified-sources, vendor/dlthub-github-minimal and the
   harness rename shipped as a checked patch for a human to apply. Until it is
   applied `pf vendor sync` skips the three new pins.
4. `pf dora audit` (pf.aidf) reads these checks through its `dlt` check kind
   (`dora-9/12/17/28-dlt-*`), via `pf.tools.dora.check_project` — never
   re-derived, so the matrix and `pf tool dora check` cannot disagree. No dlt
   source is `not_applicable`; dlt sources with `dora` off is `unverified`.
   `dora:incidents` passes once runs are recorded even with a major-candidate
   open: Art. 19 notification is not knowable from a run history.
5. The PostToolUse formatter reflows hand-wrapped files (pf.aidf, project
   seeds with aligned `# noqa`) on any Edit; edit those by exact replacement
   so the diff stays the change.

**Why:** each of these produced a plausible wrong answer rather than an error.
**How to apply:** keep any new per-run dlt transform idempotent; read obs
timestamps as local; after #637 merges, apply the registry patch, then
`pf vendor docs` and `pf vendor approve dlt verified-sources dlthub-github-minimal`.
