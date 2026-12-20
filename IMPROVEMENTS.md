# Improvements

Technical debt found while doing something else. One entry per finding: what is
wrong, how it was established, and what it would take to fix. An entry leaves
when the thing is fixed, not when it is explained.

The rule this file exists to serve: a session that notices a problem outside
its own scope records it here rather than widening its scope to fix it, or
quietly leaving it for the next person to rediscover.

---

## I-0002 — Agent network egress is unrestricted

**Status:** partly addressed · **Found:** 2026-09-24 · **Severity:** medium

Originally filed as "no devcontainer". `.devcontainer/` now exists and closes
the filesystem half: only this repository is mounted, the container runs as a
non-root user with `--cap-drop ALL` and `no-new-privileges`, and no host
credentials are mounted. That is the part that needed a boundary rather than a
rule — everything in `gate.yaml` and the hooks is policy an agent could in
principle be talked around; a mount namespace is not.

**Still open: network egress.** A process inside the container can still reach
the internet. Restricting it needs an egress proxy or a firewall on the
container network, and neither is configured. `.devcontainer/README.md` says so
plainly rather than letting the word "container" imply an isolation that is not
there — which matters most for exactly the case the container was built for,
running an agent you do not fully trust.

---

## I-0006 — Session observability: what is inside the repo, and how

**Status:** closed · **Found:** 2026-09-24

Everything a Claude Code session produces for this repository now lands inside
it. Two mechanisms, chosen per directory by one question: would Claude Code's
retention sweep follow a symlink there and delete what it found?

| What | Where it lands | How | Why that way |
|---|---|---|---|
| Workflow runs | `logs/workflows/` | symlink | Leaf entry; the sweep unlinks the link, not the target |
| Workflow scripts | `logs/workflows/scripts/` | symlink | Same |
| Scratch files | `.tmp/<session>/scratchpad/` | symlink | Temp root, never swept |
| Background task output | `.tmp/<session>/tasks/` | symlink | Temp root, never swept |
| Pasted images | `.tmp/<session>/images/` | symlink | Temp root, never swept |
| Session transcript | `.tmp/<session>/transcript.jsonl` | copy | In the Claude Code folder; the sweep's own target |
| Tool results | `.tmp/<session>/tool-results/` | copy | In the Claude Code folder |
| Subagent transcripts | `.tmp/<session>/subagents/` | copy | `subagents/` is one of the three directories the sweep walks |

**Why not link the last three.** The sweep walks `subagents`, `workflows` and
`remote-agents` with `readdir`, and `readdir` follows a symlinked directory. A
link from there into the repo would hand thirty days of repo history to a
delete. `pf/loops/gate.py`'s sibling reasoning in `workflows._pairs()` records
the same finding. Copying keeps the file in the repo and leaves the harness
owning its original — which is the point: the repo's copy is one the repo owns.

**When it runs.** `SessionStart` links, then captures whatever the session
already held. `Stop` captures again at the end of each turn, which is when the
files worth keeping exist. Both are incremental: an unchanged file is compared
by size and mtime and never read.

**What is not automatic.** A first capture of every session of this repo is
~196 MB across 15 sessions, so a session start does not wait for it. Older
sessions are backfilled on demand:

```bash
uv run pf workflow capture           # every session of this repo
uv run pf workflow capture --session <id>
```

**What this is not.** `.tmp/` and `logs/` are both gitignored, so none of this
is committed. Being inside the repository means it is findable, backed up with
the checkout and visible to the operator — not that it is in git history. A
transcript captured while its session is running is a prefix of the final one;
the `Stop` hook re-captures, so the last copy of a finished session is complete.

---

## I-0005 — README says two upstreams constrain shipping; there are arguably three

**Status:** open · **Found:** 2026-09-24 · **Severity:** low

`README.md:211` describes `pf vendor licences` as showing *"Licences, and the
two that constrain how this ships"*. Reading the registry notes, three carry a
shipping caveat: `dlthub-ai-workbench` (proprietary, scope limited to dltHub
Services), `asqav-compliance` (Elastic-2.0, no hosted service to third
parties), and `okf-weaver` (no licence declared, so all rights reserved —
*"confirm the terms before this platform, or a bundle produced through it, is
shipped to anyone else"*).

The likely reason for "two" is that `okf-weaver` is owned by this platform's
own maintainer, so it may not have been counted as an external constraint.
That is a defensible reading, which is why the count was left alone rather
than corrected.

"Constrains shipping" is not a modelled field — it is prose in the README, so
nothing derives or checks it. Either settle the count, or make it a registry
field so `pf vendor licences` derives it and the number cannot drift.
`COMMERCIAL.md` currently says three.

---

## I-0004 — The memory index is full

**Status:** open · **Found:** 2026-09-24 · **Severity:** low

`.memory/MEMORY.md` sits at ~1598 tokens against the 1600-token budget that
`test_the_index_is_small_enough_to_be_worth_reading` enforces. Two tokens of
headroom, and a row costs roughly forty — so **the next `pf memory add` of any
kind breaks the build**, whatever it says. This was found by adding one note
and watching it fail.

The test says what to do: *"When this binds, roll a module up rather than
raising the number."* Nothing has been rolled up, because condensing other
sessions' lessons is a judgement about their material, not this one's. Two
candidates that touch no active lesson:

- The two `*(resolved)*` notes still carry full-length descriptions. A resolved
  note's index line does not need to carry the detail; the body keeps it. That
  recovers perhaps 15 tokens.
- `commodity-tenants-stack-2026-09`'s description reads as though it was
  truncated mid-sentence — *"The commodity tenants work (india/us/rollup) is
  PR"* — and should be either finished or shortened deliberately.

The rest needs a decision about which module to summarise.

---

## I-0003 — Eight subsystems of the vardportal review were never read

**Status:** open · **Found:** 2026-09-24 · **Severity:** low

`docs/VARDPORTAL-GOVERNANCE-PORT.md` rests on 12 of 20 planned reader scopes.
Eight failed on a session limit and were never re-run: the staff workbench
screens, `Kits/`, the docs-site build, the Confluence and wiki publish
pipeline, `assets/inside-vardportal.html`, agent configuration and the brand
MCP server, and the disposition of the two anomalous ledger folders.

Nothing in the port plan rests on them, but the review is not complete over
that repository and should not be cited as though it is.
