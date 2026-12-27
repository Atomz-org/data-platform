# ADR-0014: the group lives in data-platform too, kept in step both ways without a loop

**Status:** accepted · 2026-12

## Context
The maintainer asked for this repository to be a group inside
[Atomz-org/data-platform](https://github.com/Atomz-org/data-platform), for every change here
to reach that group, and for data-platform's changes to reach this repository. The sync must
not start a cycle in which each side keeps updating the other.

Four facts shape the answer:
- **The repositories can't share history.** This repository's objects are SHA-256 (ADR-0009)
  and data-platform's are SHA-1. Git can't link repositories of different object formats, so
  a submodule or a subtree is ruled out in either direction. The link has to be a copy that
  names its source commit.
- **data-platform's copy is not a plain copy.** `pf bootstrap` adds about a hundred files:
  Evidence pages, the MDL contract, capability docs and the project's CI workflow. It also
  rewrites some of ours: the OKF bundle's formatting, the knowledge graph and the HARNESS and
  architecture maps. It settles on its second pass, and a third pass changes nothing.
- **data-platform regenerates what it generates.** A copy that is not already bootstrap's
  fixed point would be rewritten there after every merge. A copier that kept restoring its own
  version would then take turns with data-platform for ever. This is the loop to avoid.
- **Some rules can't be broken.** Moving a pin is a maintainer decision here (rule 5) and
  there. data-platform caps a commit at 12 files unless it carries a `Gate-Exempt:` trailer.

## Decision
**One writer per path, in each direction.** The group is written here. data-platform's
`groups/trading/**`, the project's generated workflow and the group's share of `uv.lock` are
written only by the sync. This repository's `vendor.lock.json` pin is written only by its
maintainers, and the sync only proposes it.

**Down: `tst platform publish`, run by the `platform-publish` workflow.**
1. Rebuilds data-platform's copy with pf at the pin: the export, then `pf bootstrap` until a
   pass changes nothing.
2. Copies only the owned paths onto data-platform's main, and re-locks `uv.lock` there.
3. Commits once. The commit carries `Sync-Origin: Trading-Science-Hub/trading-science-tree@<commit>`,
   plus `Gate-Exempt:` when it has more than 12 files.
4. Opens one pull request on a `sync/trading-science-tree/…` branch.

It never pushes to data-platform's main and never force-pushes. A newer sync opens a new
pull request and closes the one it supersedes. An open one that already holds the build,
stamps aside, stays open. `groups/trading/sync.json` records the source commit and the engine.

**Up: `tst platform follow`, run by the `platform-follow` workflow.** Reads data-platform's
main. When a commit outside every group has moved the platform past the pin, it opens a pull
request here that moves the pin in `vendor.lock.json`. The workflows pf writes for a group
(one per project and a roll-up) live under `.github/` but count as that group's files, not as
the platform's. The PR body lists those commits and the adopted paths that changed. Commits
that came from this sync don't count. A maintainer merges it, and that merge is the decision
rule 5 asks for.

**Why it can't cycle.**
- Down writes only data-platform's copy of the group. Up writes only this repository's pin.
  So neither direction writes anything the other direction reads as a change of its own.
- Down's output depends only on this repository's group and the pin. Bootstrap's fixed point
  doesn't change when run on itself, so after a merge the next run finds nothing to do.
  pf also stamps each run (otop's workspace commit and times, dbt's random `.user.yml` id).
  A file that differs only in those stamps keeps data-platform's copy.
- Down waits while the pin is behind data-platform's engine. Two pf versions therefore never
  take turns rewriting the same files.
- Up skips data-platform commits that carry this sync's trailer or merge its branch.
- Every sync lands as a pull request a person merges, so even a defect can't run unattended.
  The longest chain one human change can start is one pin PR here, then one group PR there.

## Consequences
- An edit made to the group inside data-platform is replaced by the next sync. That sync's
  pull request lists the edit first, so it can be made here instead.
- **Credentials:** `platform-publish` needs a `DATA_PLATFORM_TOKEN` secret, with contents and
  pull-request write on data-platform; without it the job does nothing. `platform-follow`
  works with the repository's own token, though a PR opened with that token doesn't start
  CI. A `PLATFORM_FOLLOW_TOKEN` secret makes its checks run.
- data-platform can call `platform-follow` with a `repository_dispatch` of type
  `data-platform-main` on every push to its main. Without one, the daily schedule picks the
  change up.
- pf runs only at the pin, through `tst platform` (ADR-0012). Moving the pin is what lets
  data-platform's copy of the group follow a newer pf.
