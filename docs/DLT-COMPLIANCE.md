# GDPR and DORA on the dlt platform

Data enters through dlt, is transformed by dbt, and two EU regulations are
enforced where the data actually moves — inside the dlt run — rather than in
each project's source code. A source file cannot forget an obligation it never
had to remember.

```
dlt resource ──► pf.runtime.dlt_runtime.run_source ──► warehouse ──► dbt
                    │
                    ├─ pf.runtime.compliance   (GDPR: pseudonymise, clear dlt's copies)
                    │                          (DORA: pinned retries, fail closed, record run)
                    └─ pf.runtime.engines      (nothing writes rows any other way)
```

| Piece | Where | What it answers |
|---|---|---|
| Engine scan | `pf engines [group] [project]` | Does any code write rows outside dlt, or derive tables outside dbt? |
| GDPR tool | `pf tool gdpr …`, `governance/gdpr.yaml` | Regulation (EU) 2016/679 |
| DORA tool | `pf tool dora …`, `governance/dora.yaml` | Regulation (EU) 2022/2554 |
| Policies | `platform/src/pf/ontology/policy.yaml` | intent → constraint → artifact → evidence for each of the above |

Both tools are **opt-in** (`default_enabled=False`). GDPR binds entities that
process EU personal data and DORA binds financial entities; a platform-wide
default would assert obligations a project does not have. Enable per group or
per project:

```console
$ pf tool enable gdpr acme acme-eu
$ pf tool enable dora acme acme-eu
$ pf bootstrap acme acme-eu      # seeds governance/{gdpr,dora}.yaml + docs/
```

The seeded YAML is the declaration; the runtime reads it only while the tool is
enabled in `tools.yaml`. A file left behind by a disabled tool decides nothing.

---

## dlt in, dbt through

`ingest-goes-through-dlt` and `transform-goes-through-dbt` are platform-floor
policies, backed by `pf.runtime.engines.scan_project`:

| Finding | Meaning |
|---|---|
| `dlt-bypassed` | `dlt.pipeline(...)` built by hand. It runs dlt — but no contract, write window, annotation export, pseudonymisation or retries. |
| `ingest-outside-dlt` | `INSERT INTO`, `COPY … FROM`, `.to_sql(`, `.executemany(` in project Python. |
| `transform-outside-dbt` | `CREATE TABLE/VIEW`, `MERGE INTO`, `UPDATE … SET` outside `transform/`. No lineage, so no blast radius — and no place an erasure can find. |

Warning severity: `pf engines` reports, `pf engines --strict` exits 1. A
considered exception carries its reason on the line or as the file's first
line — `# pf: engine-exempt <reason>` — and an exemption with no reason is
still a finding.

---

## GDPR

### At ingest — `pf.runtime.compliance`

- **Pseudonymised before normalisation** (Art. 25, 32). Every column whose
  ontology role is `pii_*` is replaced by `hmac256:<key id>:<hex>` — keyed
  HMAC-SHA256 over a role-normalised value (`Jane@X.eu ` and `jane@x.eu` meet).
  The key is `[gdpr] pseudonymisation_key` in the project's `.dlt/secrets.toml`
  or `GDPR__PSEUDONYMISATION_KEY`, at least 32 bytes. **No key, no load**: the
  run is refused before extraction rather than landing raw PII.
  - dlt's own guide salts with a constant in the source file. A salt anyone
    can read is not Art. 4(5)'s "additional information kept separately", so
    that recipe is not the one used.
  - `add_map` mutates the resource, and Dagster re-runs the same resource
    object. Pseudonyms are self-describing, so a second pass is a no-op rather
    than a hash of a hash no erasure could find.
  - Source keys are matched through dlt's snake_case naming, so an annotation
    on `email_address` covers a payload key `emailAddress`; `parent__child`
    annotations reach nested dicts. Dict rows, pyarrow tables/batches and
    pandas frames are all handled.
  - `pseudonymise: drop` removes the columns instead; `none` lands them raw
    and `pf tool gdpr check` fails it. A column may stay raw only via
    `raw_allowed: {column: reason}` — an empty reason is not one.
- **dlt's copies are cleared** (Art. 5(1)(e), 17). dlt keeps completed load
  packages and the merge staging dataset by default — both are full copies of
  the rows. GDPR mode sets `[load] delete_completed_jobs` and
  `truncate_staging_dataset` for the run. Truncation is safe here because each
  project's writes are serialised (one writer pool, one write window).

### The declaration — `governance/gdpr.yaml`

```yaml
controller: Acme EU GmbH
dpo: privacy@acme.eu
pseudonymise: hmac
residency: [EU, EEA]
destination_region: EU
activities:
  customers:                    # a dlt resource with a pii_* role
    purpose: Order fulfilment and customer support
    lawful_basis: contract      # Art. 6(1): consent | contract | legal_obligation |
                                #   vital_interests | public_task | legitimate_interests
    retention_days: 1095        # needs an event_time column to age rows by
    recipients: [payment processor]
```

### Commands

| Command | Article | Notes |
|---|---|---|
| `pf tool gdpr check` | 5, 25, 30, 44 | Controller named, every PII resource has purpose + basis + retention, retention has an `event_time`, region inside residency, no `dlt-bypassed` code. |
| `pf tool gdpr ropa` | 30(1) | Writes `governance/ropa.md` from the declaration and the annotations — a new PII column cannot land without a row. |
| `pf tool gdpr erase --subject pii_email=… [--apply --request-id REF]` | 17 | Plan by default. Deletes from the raw table **and every materialised dbt node whose column meta carries a PII role**, in one transaction, plus dlt's leftover load-package files. |
| `pf tool gdpr access --subject … --out PATH` | 15 | The same lookup, exported to a file — never to a terminal. |
| `pf tool gdpr retention [--apply]` | 5(1)(e) | Rows past their period, raw and in materialised descendants of the source. |

Erasure is the part most designs get wrong. A raw delete followed by a rebuild
misses twice: an **incremental** model never re-reads rows it already merged,
and a **snapshot** exists to keep what the source no longer has. So:

- copies are located from the annotations (raw) and from dbt's column `meta.role`
  (derived) — not guessed from column names;
- the match covers the raw form *and* the pseudonym, so rows loaded before
  pseudonymisation was switched on are found;
- an erasure with no `transform/target/manifest.json` is **refused** — "we
  deleted what we could find" is not an erasure;
- the provenance record carries the request id, counts and table names, never
  the identifier. A log of who asked to be forgotten, keyed by their email, is
  a new copy of the data being erased.

`erase` and `retention --apply` delete rows, so the capability allow-lists only
`check` and `ropa`; the destructive subcommands prompt every time.

---

## DORA

### At ingest — `pf.runtime.compliance`

- **Fail closed** (Art. 9, 10). dlt's HTTP client gets the declared
  `request_max_attempts`, back-off, timeout and max retry delay, and
  `[load] raise_on_failed_jobs` is pinned on, so a terminally failed job fails
  the run instead of committing a partial load. These are environment variables,
  which outrank `.dlt/config.toml`: a project config cannot switch them off.
  A `RESTClient` built at module import keeps the settings it was built with —
  build it inside the resource.
- **Every run recorded** (Art. 17). Ok or failed, into the platform's
  `pipeline_runs` — a load the runtime refuses before extraction (no
  pseudonymisation key, say) included, because a feed that did not arrive is
  an outage whatever stopped it. Under GDPR the failure message is the exception *type* only:
  a destination error can quote the row it refused.

### The declaration — `governance/dora.yaml`

```yaml
entity: 529900T8BM49AURSDO55          # LEI
providers:                             # one per dlt source (annotation `source`)
  stripe:
    provider: Stripe Payments Europe Ltd
    service: payments REST API
    function: revenue recognition input
    criticality: important             # critical | important | standard
    data_location: IE                  # required for critical/important
    exit_strategy: replay from bank settlement files   # ditto (Art. 28(8))
resilience: {rto_minutes: 240, rpo_minutes: 1440, request_max_attempts: 5}
incidents: {major_after_minutes: 120}
```

### Commands

| Command | Article | Notes |
|---|---|---|
| `pf tool dora check` | 9, 12, 17, 28 | LEI, a register row for every source and none for a source that is gone, exit strategy for critical/important, a restore drill within a year, the run record incidents are classified from, no dlt run outside the runtime. |
| `pf tool dora register [--csv PATH]` | 28(3) | Writes `governance/dora-register.md`: every dlt source, plus the warehouse as an ICT service. |
| `pf tool dora incidents [--days N]` | 17, 18 | Failure streaks per pipeline, derived from `pipeline_runs` on every call — never stored. |
| `pf tool dora drill` | 11, 12, 24, 25 | For each source, a fresh pipeline in an empty working directory runs `sync_destination()` and must recover state and schemas within the RTO. Recorded as evidence. |

### In the entity's DORA matrix — `pf dora audit`

`pf dora audit <group> <project>` (the entity-level evidence matrix,
`docs/AIDF.md`) reads these checks through the `dlt` check kind, so the
infrastructure scans and the data feeds land in one matrix:

| Matrix check | Article | Reads |
|---|---|---|
| `dora-9-dlt-runtime` | 9 | `dora:bypass` |
| `dora-12-dlt-restore-drill` | 12 | `dora:targets`, `dora:drill` |
| `dora-17-dlt-incidents` | 17 | `dora:incidents` |
| `dora-28-dlt-register` | 28 | `dora:entity`, `dora:provider:*` |

An entity that loads no dlt source reads `not_applicable`; one that does with
the `dora` tool off reads `unverified` — the matrix cannot pass evidence nobody
produced. A missing `governance/dora.yaml` fails all four. `dora:incidents`
passes once runs are recorded, even with a major-candidate open: Art. 17 asks
that incidents be recorded and classified, and whether a major one was notified
(Art. 19) is not something a run history can know.

`incidents` labels a streak **major-candidate** when a critical or important
source was down longer than `major_after_minutes`, and stops there. Whether it
is major turns on clients affected and economic impact (Delegated Regulation
(EU) 2024/1772), which no pipeline can see. If it is: initial notification
within 4 hours of classification and no later than 24 hours from detection,
intermediate within 72 hours, final within a month — check against your
competent authority's current guidance.

---

## Vendored upstreams

| Pin | Branch | Used for |
|---|---|---|
| `vendor/dlt` | `devel` | `parity`: every dlt config key the regimes set is checked against this source (`test_dlt_config_keys_exist_in_the_vendored_upstream`), so a rename fails a build instead of silently switching an obligation off. The dlt that runs is `uv.lock`'s. |
| `vendor/verified-sources` | `master` | Tier one of the `find-source` ladder: read a maintained source before writing a REST client. |
| `vendor/dlthub-ai-workbench` | `master` | Now `dlt-hub/dlthub-ai-harness` upstream; same pin, new address. |
| `vendor/dlthub-github-minimal` | `main` | dltHub's deploy-on-merge layout, read for comparison. No licence file, so nothing is copied. |

All four are in `.gitmodules` with `branch =` and `shallow = true`, so
`vendor-sync.yml` fetches them daily with the rest and proposes a pin bump in
the `vendor/sync` PR — which a human merges.
