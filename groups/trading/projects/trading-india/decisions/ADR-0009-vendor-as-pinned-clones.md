# ADR-0009: Upstreams pinned in vendor.lock.json, fetched as clones (not submodules, for now)

**Status:** accepted · 2026-12

## Context
The five upstreams were to be git submodules. This repository uses the SHA-256 object
format, and the upstreams are SHA-1. Git cannot record a SHA-1 submodule in a SHA-256
superproject ("cannot add a submodule of a different hash algorithm"). Interoperability
needs a compatibility-hash build of git that the toolchains here do not have.

## Decision
`vendor.lock.json` records each upstream's URL, commit, licence, attribution and the paths
this repo reads. `tst vendor fetch` clones each one at its pin into `vendor/`, which is
gitignored and read-only to agents (`gate.yaml`). `tst vendor status` and the weekly drift
workflow report how far each has moved, and whether adopted paths changed.

## Consequences
The pins are reviewed like submodule pins (a maintainer path). If the repository is
recreated as SHA-1, `tst vendor fetch --submodules` converts them, and the `vendor/`
line comes out of `.gitignore`.
