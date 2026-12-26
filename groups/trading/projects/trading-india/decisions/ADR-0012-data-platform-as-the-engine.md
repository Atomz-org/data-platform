# ADR-0012: data-platform as the engine, run at its pin

**Status:** accepted · 2026-12

## Context
The maintainer asked for every feature and every pull-request check of
[Atomz-org/data-platform](https://github.com/Atomz-org/data-platform) to be part of this
repository, with data-platform added as a submodule. The platform is 542 files and
about 92,000 lines of Python under `platform/`: the `pf` engine with 58 commands, its
ontology, knowledge graph, loops, governance and DORA evidence, and the 23 workflows
that run them. A copy would be a fork that drifts the day it lands.

This group already keeps the platform's contract (docs/integration.md): the same
layout, ontology format, annotation export, OKF bundle and graph schema.
`tst export data-platform` writes it into a platform checkout unchanged. Run that way,
data-platform's own `pf check` found three ontology topology errors that the toolkit's
copied subset of the rules had missed.

## Decision
- **Pinned like every upstream** (`vendor.lock.json`, `vendor/data-platform`). The
  platform is SHA-1 and this repository SHA-256, so it is a pinned clone, not a git
  submodule (ADR-0009). The lock's `engine` block names the CLI and Python version.
- **One launcher.** data-platform runs only through `tst platform`, never imported by the
  toolkit or the project. `tst platform` materialises a throwaway workspace under the
  gitignored `.platform/`:
  - a clone of the upstream at the locked commit (the same commit as `vendor/data-platform`);
  - the platform submodules its checks read, such as the AIR catalogue;
  - this group exported into it (`tst export data-platform --platform-kinds-only`) and
    committed there, because the platform reads tracked files;
  - the platform's environment, synced from its lock with this group's project added
    (`uv sync`: the exported project joins the platform's uv workspace, so the
    workspace's lock re-resolves).

  `pf` runs inside that workspace. The workspace never writes into this repository.
  A generated file that belongs here is copied back by name, with the command that
  produced it.
- **Rule 5 is amended, not dropped.** `vendor/` is still read, never imported or
  executed in place. Two upstreams run, each only through its launcher and at its pin:
  Live-NSE-BSE-MCP through `tst vendor serve` (ADR-0011), and data-platform through
  `tst platform`.
- **The platform's checks are the authoritative ones.** CI runs the checks
  data-platform runs on its own pull requests, through `tst platform`, scoped to this
  group. `tst ontology validate` stays as the fast offline check. When the two
  disagree, `pf check` wins, and the local rule set is brought into line.
- **Moving the pin is a maintainer decision.** It changes the code that runs and the
  checks that gate a merge, so it ships in a reviewed PR, like every pin.

## Consequences
- Every `pf` feature can be used on this group (`tst platform run -- pf <command>`).
  CI turns the pull-request checks into required gates.
- The first `tst platform prepare` builds the platform's environment (dbt, Dagster and
  their dependencies), which takes minutes. Later runs reuse it while the pin is
  unchanged.
- The workspace also holds data-platform's own demo groups. Checks are scoped to
  `trading`, and fleet-wide results report the other groups without failing on them.
- A platform release can tighten a rule. The tighter rule shows up as a failing check
  when the pin moves, in the PR that moves it.
