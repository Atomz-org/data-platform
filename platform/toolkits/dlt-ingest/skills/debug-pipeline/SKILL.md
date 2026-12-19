---
name: debug-pipeline
description: Diagnose a failed or empty dlt load with dlt Core's own tools — trace, load packages, failed and retrying jobs, schema and the dataset API. Also covers pipelines built on a verified source.
---
# Debug a dlt pipeline

Pipelines are named `<project>_<source>` (`pf.runtime.dlt_runtime.build_pipeline`)
and keep their working folder under dlt's default `~/.dlt/pipelines/<name>`.

1. `dlt pipeline <name> info` — state, dataset, last load. Then
   `dlt pipeline <name> trace`: the last run step by step, with timings and the
   exception that stopped it.
2. `dlt pipeline <name> load-package [<load_id>]` — the package's state and every
   job in it. **A job that failed is usually still pending.** Since dlt 1.30 a
   terminal failure puts the job back in the package's queue and the run raises
   `LoadClientJobTerminalRetry`; the package stays pending. `failed-jobs` lists
   only jobs moved to `failed_jobs/`, so it misses exactly this case.
   `load-package <load_id> job <pattern>` shows the full exception history of
   matching jobs, across retries.
   Recovering a package that cannot load: fix the cause and rerun (the job
   retries); `load-package <load_id> fail-job <job_id>` gives up on one job;
   `load-package <load_id> abort` cancels that package and every newer one;
   `abort-packages` cancels all pending loads and resyncs state from the
   destination.
3. `dlt pipeline <name> schema` — the inferred schema. Compare column types
   with the annotation and the generated dbt source; a `data_type: freeze`
   violation names the column that changed type upstream.
4. Rows, through the same API the seed uses:
   `python -c "import dlt; print(dlt.attach('<name>').dataset().row_counts().fetchall())"`.
   Staging reads exactly these tables, so an empty one here is the whole story.
5. Rebackfill one resource with `dlt pipeline <name> drop <resource>` (its
   tables and state go; the next run reloads it). Deleting `data/<project>.duckdb`
   rebackfills everything: dlt drops local state when the dataset is gone.

**A pipeline on a verified source** (`dlt init <source> duckdb`, the second
tier of `find-source`) lives in its own `<source>/` folder and is recorded in
`.dlt/.sources`. Read `<source>/README.md` before the code — search it for the
exception, the resource and the argument — then the source's docs page, which
the README links. Compare with the latest upstream notes,
`https://raw.githubusercontent.com/dlt-hub/verified-sources/master/sources/<source>/README.md`;
if a newer version fixes the issue, update the source by rerunning `dlt init`
rather than patching it. Do not patch the source first: `dlt init` tracks
local edits through `.dlt/.sources`, and a patched copy no longer updates
cleanly.

Classify before fixing, as `troubleshoot-runs` does for dbt: feed down, shape
changed, contract too strict, or cursor wrong. Never fix a red load by editing
the raw table — fix the source or the contract, then `pf seed`.
