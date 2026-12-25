"""`pf` — the platform CLI. Every justfile recipe delegates here."""

from __future__ import annotations

import json
import os
import subprocess
import sys
import time
from pathlib import Path

import click
import typer
from rich.console import Console
from rich.markup import escape
from rich.table import Table
from typer.core import TyperGroup

from pf import obs
from pf.agents.base import AGENTS, validate_routing
from pf.agents.models import MODELS
from pf.capabilities import (
    CAPABILITIES,
    UnknownCapability,
    gate_additions,
)
from pf.capabilities import (
    apply as apply_capability,
)
from pf.capabilities import (
    resolve as resolve_capabilities,
)
from pf.kg.build import build_graph
from pf.kg.card import (
    GROUP_CARD_BUDGET,
    GROUP_CLAUDE_BUDGET,
    PROJECT_CARD_BUDGET,
    PROJECT_CLAUDE_BUDGET,
    ROUTER_BUDGET,
    ROUTING_BUDGET,
    estimate_tokens,
    render_group_card,
    render_project_card,
)

# Aliased: the `gate` command below is a *path* gate and would otherwise shadow
# this import at module level, so `pf impact-gate` would call the wrong one.
from pf.kg.impact import (
    GateNotExercised,
    impact_of,
    impact_of_many,
)
from pf.kg.impact import (
    gate as impact_gate,
)
from pf.kg.query import kg_neighbors, kg_search
from pf.loops import config as loop_config
from pf.loops.audit import audit as loop_audit
from pf.loops.audit import project_readiness, recommended_level
from pf.loops.gate import GateResult, check_paths, nodes_for, project_for, tracked_denied
from pf.loops.registry import all_bodies, all_specs, watch_list
from pf.loops.runner import Ledger, run_loop, update_state
from pf.ontology.model import load_ontology
from pf.ontology.validate import validate_instance, validate_project, validate_topology
from pf.runtime.staging import generate as generate_staging
from pf.scaffold import provision
from pf.scaffold.bootstrap import STEPS, bootstrap
from pf.stack import frontdoor, storage, token

app = typer.Typer(add_completion=False, help="Agentic data platform control CLI.")
kg_app = typer.Typer(help="Knowledge graph operations.")
app.add_typer(kg_app, name="kg")
console = Console()


@app.callback()
def _bootstrap_commit_gate() -> None:
    """Runs before every command. Installs the commit gate if its slot is empty.

    The gate is enforced only by `.git/hooks/pre-commit`, and a git hook cannot
    be committed — so every clone starts ungated and stays that way until
    somebody runs a setup step. `pf check` reporting the gap only helps the
    person who runs `pf check`; the person who does not is exactly the one
    committing 21 files unchecked.

    So it self-heals here instead. Anyone doing real work in this repo runs some
    `pf` command long before their first commit, which makes this the widest net
    git actually permits. It is not total — a clone where nobody ever runs `pf`
    is still ungated, and no amount of code fixes that.

    Deliberately quiet and unfailable:

      * it only ever fills an *empty* slot. `install_hook` refuses a hook it did
        not write, so someone's own pre-commit script is never touched, and the
        refusal is not reported here — nagging on every command trains people to
        ignore output. `pf check` is where that surfaces.
      * the notice goes to stderr, once, on the run that installs. A line on
        stdout would corrupt piped output like `pf pr report --markdown`.
      * every failure is swallowed. Not being able to install a hook must never
        stop the command the user actually asked for.

    `PF_NO_HOOK_INSTALL=1` opts out.
    """
    if os.environ.get("PF_NO_HOOK_INSTALL"):
        return
    try:
        from pf.loops.gate import install_hooks

        for hook, changed, detail in install_hooks(root()):
            if changed:
                print(f"· {hook} gate installed — {detail}", file=sys.stderr)
    except Exception:  # noqa: BLE001 — never block the real command
        pass


# A tool's scaffold-time half *is* a capability, so it is merged into the same
# registry `pf new-project --with` and `pf capability-add` read. One scaffolder,
# one gate merge — a tool is not a second way to write files into a project.
# Done here rather than in pf.capabilities to keep that module free of any
# dependency on the tool layer.
from pf.tools import register_capabilities as _register_tool_capabilities  # noqa: E402

_register_tool_capabilities()


def root() -> Path:
    return obs.repo_root()


def pdir(group: str, project: str) -> Path:
    p = root() / "groups" / group / "projects" / project
    if not p.exists():
        console.print(f"[red]project {group}/{project} not found[/]")
        raise typer.Exit(1)
    return p


def all_projects() -> list[tuple[str, str, Path]]:
    out = []
    gdir = root() / "groups"
    if not gdir.exists():
        return out
    for g in sorted(x for x in gdir.iterdir() if x.is_dir() and not x.name.startswith(".")):
        p_dir = g / "projects"
        if p_dir.exists():
            for p in sorted(x for x in p_dir.iterdir() if x.is_dir() and not x.name.startswith(".")):
                out.append((g.name, p.name, p))
    return out


# ------------------------------------------------------------- scaffolding --
@app.command("new-group")
def cmd_new_group(
    group: str,
    domain: str = typer.Option("b2b_saas", help="b2b_saas | ecommerce | marketplace | fintech"),
    display_name: str = typer.Option("", "--display-name", help="the family's name as a human writes it"),
    owner_team: str = typer.Option("", "--owner-team", help="team accountable for this family"),
    owner_contact: str = typer.Option("", "--owner-contact", help="how to reach that team"),
    tier: str = typer.Option("standard", help="standard | critical"),
) -> None:
    """Create a new company group (a family of sister companies).

    The owner options are not decoration. `new_group` templates `group.yaml` with
    an empty owner because a template cannot know one, and every group in this
    repository still has it empty — which is how `pf offboard` came to have
    nobody to notify. The cheapest moment to record it is while the person who
    knows is the one typing.
    """
    try:
        result = provision.create_group(
            root(),
            group,
            domain,
            display_name=display_name,
            owner_team=owner_team,
            owner_contact=owner_contact,
            tier=tier,
        )
    except provision.ProvisionError as exc:
        console.print(f"[red]{exc}[/]")
        raise typer.Exit(1)

    console.print(f"[green]✓[/] group [bold]{group}[/] created with {len(result.files)} files")
    console.print(f"  [dim]{domain}: {', '.join(result.classes)}[/]")
    if not (owner_team or owner_contact):
        console.print(
            f"  [yellow]![/] no owner recorded — set [cyan]owner:[/] in "
            f"[cyan]groups/{group}/group.yaml[/] before this family goes live"
        )
    console.print(f"  next: [cyan]pf new-project {group} {group}-us[/]")


@app.command("new-project")
def cmd_new_project(
    group: str,
    project: str,
    rollup: bool = typer.Option(False, "--rollup", help="cross-entity roll-up project"),
    sisters: str = typer.Option("", help="comma-separated sister projects (roll-up only)"),
    with_: str = typer.Option(
        "", "--with", help="comma-separated capabilities to add on top of the defaults (see `pf capabilities`)"
    ),
    without: str = typer.Option("", "--without", help="comma-separated default capabilities to skip"),
    plan: bool = typer.Option(False, "--plan", help="resolve and report, write nothing"),
) -> None:
    """Create a project (one legal entity) inside a group.

    One command, everything wired: scaffold, knowledge graph, group card,
    optional capabilities, gate rules, and the Dagster code location. Nothing
    here is a follow-up step you can forget — a half-registered project is how a
    gate ends up inert.
    """
    sister_list = [s.strip() for s in sisters.split(",") if s.strip()]
    # Defaults first, `--with` on top, `--without` removed. A project that has to
    # be asked for its capabilities gets the ones whoever typed the command
    # remembered — which is how seven projects ended up with no CI merge gate
    # while the eighth had one. Opting out stays possible and stays explicit.
    #
    # Resolved by `pf.scaffold.provision`, which is also what the control plane's
    # create form calls. Two implementations of this rule is how a project made
    # in a browser and one made in a shell come to differ.
    try:
        caps = provision.resolve_capability_set(
            [c.strip() for c in with_.split(",") if c.strip()],
            [c.strip() for c in without.split(",") if c.strip()],
        )
    except provision.ProvisionError as exc:
        console.print(f"[red]{exc}[/]")
        raise typer.Exit(1)

    # Plan before apply. Scaffolding is cheap to run and expensive to run wrong:
    # `pf bootstrap` backfills what is missing but never removes what should not
    # have been added, so the capability set is decided here or corrected by hand.
    from pf.scaffold import plan as planner

    resolved = provision.plan_project(root(), group, project, caps, is_rollup=rollup)
    if plan:
        console.print(planner.render(resolved))
        raise typer.Exit(0 if resolved.ok else 1)
    if not resolved.ok:
        console.print(planner.render(resolved))
        console.print("\n[red]refusing to scaffold[/] — resolve the blocker(s) above")
        raise typer.Exit(1)

    # Everything from here lives in `pf.scaffold.provision`, which ends by running
    # the `pf.scaffold.bootstrap` ladder shared with `pf bootstrap`. Inlining it
    # here is what previously left projects created before a capability landed
    # permanently missing it.
    result = provision.create_project(root(), group, project, caps=caps, is_rollup=rollup, sisters=sister_list)
    for name, written in result.capability_files.items():
        console.print(f"  [green]+[/] capability [bold]{name}[/] ({written} file(s))")
    if result.gate_rules_added:
        console.print(f"  [dim]gate overlay += {result.gate_rules_added} rule(s) → gate.capabilities.yaml[/]")
    console.print(f"[green]✓[/] project [bold]{group}/{project}[/] created with {len(result.files)} files")
    _print_bootstrap(result.steps)
    if caps:
        console.print(f"  [dim]capabilities: {', '.join(c.name for c in caps)}[/]")
    for cap, missing in result.missing_env.items():
        console.print(f"  [yellow]![/] {cap} needs unset env: {', '.join(missing)}")

    # What to do next, named as commands rather than described. An agent that
    # has to work out its own next step explores the project it just created —
    # which is the most expensive possible way to learn something the scaffolder
    # already knew.
    console.print()
    steps = [
        (f"pf seed {group} {project}", "load data, build dbt, refresh the graph"),
        ("/quick-start", "source → annotations → mart → metric"),
        ("pf check", "conformance, before the first commit"),
    ]
    width = max(len(c) for c, _ in steps)
    console.print("  [bold]next[/]")
    for i, (cmd, why) in enumerate(steps, 1):
        console.print(f"    {i}. [cyan]{cmd:<{width}}[/]  [dim]{why}[/]")
    console.print(
        f"  [dim]what you got: groups/{group}/projects/{project}/kg/context_card.md "
        f"— read that, not the scaffolded files[/]"
    )


def _print_gate_rules(changed: list[str]) -> None:
    """Report an overlay merge as a count per section.

    A count, not the patterns. The six full globs this used to print are already
    in `--plan`, are in `gate.capabilities.yaml`, and are the same every time —
    three copies of a fixed list in output someone is reading for what changed.
    """
    if not changed:
        return
    by_section: dict[str, int] = {}
    for entry in changed:
        by_section[entry.split(":", 1)[0]] = by_section.get(entry.split(":", 1)[0], 0) + 1
    summary = ", ".join(f"{k} ×{v}" for k, v in sorted(by_section.items()))
    console.print(f"  [dim]gate overlay += {len(changed)} rule(s) ({summary}) → gate.capabilities.yaml[/]")


def _merge_gate_rules(additions: dict[str, list[str]]) -> None:
    """Merge capability-contributed gate patterns, then report what moved.

    The merge itself is `pf.scaffold.provision.merge_gate_rules`, shared with the
    control plane. Only the printing is the CLI's.
    """
    _print_gate_rules(provision.merge_gate_rules(root(), additions))


@app.command()
def capabilities() -> None:
    """Optional features `pf new-project --with` can wire into a project."""
    t = Table("capability", "adds", "needs env", "description")
    for c in CAPABILITIES.values():
        t.add_row(c.name, f"{len(c.files)} file(s)", ", ".join(c.env) or "—", c.description)
    console.print(t)
    console.print(
        "[dim]Adding one is a single entry in pf.capabilities.CAPABILITIES — "
        "it does not touch the scaffolder, the CLI, or the gate.[/]"
    )


@app.command()
def models() -> None:
    """Model routing per step, with what each model actually accepts."""
    t = Table("step", "model", "effort", "thinking", "cache", "$/Mtok in/out", title="Agent routing")
    for cfg in AGENTS.values():
        s = MODELS.get(cfg.model)
        if s is None:
            t.add_row(cfg.name, f"[red]{cfg.model} (unknown)[/]", "—", "—", "—", "—")
            continue
        effort = cfg.effort if s.supports_effort else "[dim]n/a[/]"
        thinking = (
            "adaptive"
            if s.thinking == "adaptive" and cfg.thinking
            else "budget"
            if s.thinking == "budget" and cfg.thinking
            else "off"
        )
        t.add_row(cfg.name, s.id, effort, thinking, f"≥{s.cache_min_tokens} tok", f"{s.usd_in:.2f}/{s.usd_out:.2f}")
    console.print(t)
    for cfg in AGENTS.values():
        if cfg.purpose:
            console.print(f"  [dim]{cfg.name}: {cfg.purpose}[/]")
    issues = validate_routing()
    for i in issues:
        console.print(f"  [yellow]![/] {i}")
    if not issues:
        console.print("[green]✓[/] every routed step matches its model's capabilities")


@app.command("capability-add")
def cmd_capability_add(capability: str, group: str, project: str) -> None:
    """Add a capability to an existing project, then bootstrap it.

    Capabilities were previously opt-in only at creation, which meant a project
    made before one existed could never get it — the same hole `pf bootstrap`
    closed for platform steps.
    """
    try:
        caps = resolve_capabilities([capability])
    except (UnknownCapability, ValueError) as exc:
        console.print(f"[red]{exc}[/]")
        raise typer.Exit(1)

    d = pdir(group, project)
    ctx = {"group": group, "project": project, "module": project.replace("-", "_")}
    for cap in caps:
        written = apply_capability(cap, root(), d, ctx)
        console.print(f"  [green]+[/] {cap.name} ({len(written)} file(s))")
    _merge_gate_rules(gate_additions(caps))
    _print_bootstrap(bootstrap(root(), group, project))


_SEVERITY_STYLE = {"blocks": "red", "decide": "yellow", "note": "dim"}


def _print_risks(risks: list) -> None:
    for r in risks:
        style = _SEVERITY_STYLE.get(r.severity, "white")
        console.print(f"  [{style}]{r.severity:>6}[/] [bold]{r.kind}[/]  {r.detail}")
        console.print(f"         [dim]{r.remedy}[/]")


@app.command("onboard")
def cmd_onboard(
    group: str,
    project: str,
    source: str,
    apply_: bool = typer.Option(False, "--apply", help="write the changes; default is a plan"),
    force: bool = typer.Option(False, "--force", help="apply despite blocking findings"),
) -> None:
    """Adopt an existing repository (git URL or path) as a project.

    Plans by default. The apply writes a whole project, rewrites an orchestrator
    and merges dependency files — the moment to find out where `intermediate/`
    landed is before it happens.
    """
    from pf.onboard import apply as apply_plan
    from pf.onboard import plan as make_plan
    from pf.onboard import resolve_source

    scratch = root() / "data" / "onboard" / f"{group}-{project}"
    try:
        src = resolve_source(source, scratch)
    except RuntimeError as exc:
        console.print(f"[red]✗[/] {exc}")
        raise typer.Exit(1) from exc

    p = make_plan(root(), group, project, src)
    s = p.survey

    console.print(f"[bold]{src}[/] [dim]→ {group}/{project}[/]")
    console.print(
        f"  dbt: [cyan]{s.dbt_name or 'none found'}[/] "
        f"({s.sql_model_count} model(s), {len(s.macros)} macro(s), "
        f"{len(s.seeds)} seed(s), {len(s.tests)} test(s))"
    )
    if s.layer_mapping:
        console.print("  layers: " + ", ".join(f"{k}→{v}" for k, v in sorted(s.layer_mapping.items())))
    if s.orchestrators:
        console.print(f"  orchestrator: [cyan]{', '.join(sorted(s.orchestrators))}[/]")
    if s.ingestion:
        console.print(f"  ingestion: {', '.join(sorted(s.ingestion))}")
    if s.warehouses:
        console.print(f"  warehouse: {', '.join(sorted(s.warehouses))}")

    console.print("\n[bold]plan[/]")
    for a in p.actions:
        count = f" [dim]×{a.count}[/]" if a.count else ""
        console.print(f"  [green]+[/] {a.kind:<12} {a.detail}{count}")

    if p.risks:
        console.print("\n[bold]findings[/]")
        _print_risks(p.risks)
    for w in p.warnings:
        console.print(f"  [yellow]![/] {w}")

    if not apply_:
        console.print("\n[dim]plan only — re-run with --apply to write it[/]")
        raise typer.Exit(0)

    # A blocking finding means the result either will not build or will build
    # and be wrong. Applying over the top of that produces a project someone
    # then has to un-import, so it takes a deliberate second instruction.
    if p.blocking and not force:
        console.print(
            f"\n[red]✗[/] {len(p.blocking)} blocking finding(s) — resolve them, or re-run with --force to apply anyway"
        )
        raise typer.Exit(1)

    console.print("\n[bold]applying[/]")
    try:
        for line in apply_plan(root(), p):
            console.print(f"  [green]✓[/] {line}")
    except FileExistsError as exc:
        console.print(f"  [red]✗[/] {exc}")
        raise typer.Exit(1) from exc

    _print_bootstrap(bootstrap(root(), group, project))

    console.print("\n[bold]still to do[/] [dim]— the part no tool can infer[/]")
    for item in p.checklist:
        console.print(f"  [yellow]□[/] {item}")


@app.command("dialect")
def cmd_dialect(
    path: str = typer.Argument(".", help="a repo, a project, or any directory of SQL"),
) -> None:
    """Which SQL functions a tree calls, and whether they are portable.

    Not only for imports. Run it against an existing project after adopting SQL
    from anywhere. The ambiguous findings deserve the attention: those already
    run, and can already be wrong.
    """
    from pf.onboard.dialect import AMBIGUOUS, UNSUPPORTED, analyse, toolkit_macros
    from pf.onboard.survey import is_build_artifact

    target = Path(path).expanduser().resolve()
    files = [f for f in target.rglob("*.sql") if not is_build_artifact(f.relative_to(target).parts)]
    if not files:
        console.print(f"[yellow]![/] no .sql under {target}")
        raise typer.Exit(0)

    local = {f.stem for f in files if "macros" in f.parts}
    r = analyse(files, local_macros=local)
    console.print(f"[bold]{target}[/] [dim]— {len(files)} file(s), {len(r.calls)} distinct function(s)[/]")

    if r.clean:
        console.print("\n[green]✓[/] every call is portable as written")
        return

    available = toolkit_macros(root())

    if r.ambiguous:
        console.print("\n[red]ambiguous[/] [dim]— these run, and can be wrong[/]")
        for name, n in r.ambiguous.most_common():
            console.print(f"  [yellow]![/] [bold]{name}[/] [dim]×{n}[/] — {AMBIGUOUS[name]}")
    if r.covered:
        console.print("\n[yellow]needs wrapping[/] [dim]— a portable macro exists[/]")
        for name, n in r.covered.most_common():
            macro = UNSUPPORTED[name].macro
            missing = "" if macro in available else " [red](macro not found!)[/]"
            console.print(
                f"  [yellow]→[/] {name} [dim]×{n}[/]  "
                f"use [cyan]{{{{ {macro}(...) }}}}[/]"
                f" [dim]({UNSUPPORTED[name].seen_in})[/]{missing}"
            )
    if r.unsupported:
        console.print("\n[red]unsupported[/] [dim]— no macro covers these[/]")
        for name, n in r.unsupported.most_common():
            console.print(f"  [red]✗[/] {name} [dim]×{n}[/]")

    console.print(f"\n[dim]{len(available)} portable macro(s) available from platform/toolkits/[/]")


# ------------------------------------------------------------- the ladder --
align_app = typer.Typer(help="Onboarding ladder: evaluate → implement → validate, one stage at a time.")
app.add_typer(align_app, name="align")

_MARK = {"pass": ("green", "✓"), "fail": ("red", "✗"), "unexercised": ("yellow", "?")}


def _print_verdict(stage, verdict) -> None:
    for c in verdict.checks:
        style, glyph = _MARK[c.status]
        console.print(f"    [{style}]{glyph}[/] {c.name:<34} [dim]{c.evidence}[/]")


@align_app.command("status")
def cmd_align_status(
    group: str,
    project: str,
    write_state: bool = typer.Option(False, "--state", help="also write the position into STATE.md"),
) -> None:
    """Which rung of the onboarding ladder this project is on.

    Every verdict is re-derived from the project on disk, so it cannot be stale.
    The ladder stops at the first closed gate rather than reporting the stages
    behind it, whose findings a fix upstream would erase anyway.

    `--state` writes the position to STATE.md, the durable spine that outlives a
    conversation. The verdicts are still not stored — only where the ladder
    stopped and what it stopped on, both re-derived on every write.
    """
    from pf.onboard.ladder import STAGES, ladder, state_entries

    rungs = ladder(root(), group, project)
    console.print(f"[bold]{group}/{project}[/] [dim]— onboarding ladder[/]\n")

    done = 0
    for stage, verdict in rungs:
        if verdict.complete:
            console.print(f"  [green]✓[/] [bold]{stage.name}[/] [dim]{verdict.summary}[/]")
            done += 1
        elif verdict.open:
            console.print(f"  [yellow]~[/] [bold]{stage.name}[/] [dim]{verdict.summary}[/]")
            _print_verdict(stage, verdict)
            done += 1
        else:
            console.print(f"  [red]✗[/] [bold]{stage.name}[/] — {stage.subject}")
            _print_verdict(stage, verdict)

    remaining = [s.name for s in STAGES[len(rungs) :]]
    if remaining:
        console.print(f"  [dim]· {', '.join(remaining)} — not reached[/]")
    console.print(
        f"\n[dim]{done}/{len(STAGES)} stage(s) open. `pf align evaluate {group} {project}` for what to do next.[/]"
    )

    if write_state:
        from pf.loops.runner import update_state

        p = update_state(
            root(),
            state_entries(root(), group, project),
            watch=watch_list(),
            group=group,
            project=project,
            writer="onboarding",
        )
        console.print(f"[dim]wrote {p.relative_to(root())}[/]")

    raise typer.Exit(0 if done == len(STAGES) else 1)


@align_app.command("evaluate")
def cmd_align_evaluate(
    group: str,
    project: str,
    stage: str = typer.Option("", "--stage", help="a stage name; default is the current one"),
) -> None:
    """Phase one of a stage: what is wrong, and what to do about it.

    Read-only and free. Nothing here calls a model — the findings are derived
    from the project, and the judgement they need is the implement phase's job.
    """
    from pf.onboard.ladder import BY_NAME, Ctx, current

    if stage:
        if stage not in BY_NAME:
            console.print(f"[red]unknown stage '{stage}'[/] — {', '.join(BY_NAME)}")
            raise typer.Exit(1)
        st = BY_NAME[stage]
    else:
        cur = current(root(), group, project)
        if cur is None:
            console.print(f"[green]✓[/] {group}/{project} is through every stage")
            raise typer.Exit(0)
        st = cur[0]

    c = Ctx(root=root(), group=group, project=project)
    risks = st.evaluate(c)
    console.print(f"[bold]{group}/{project}[/] [dim]— stage[/] [cyan]{st.name}[/]")
    console.print(f"[dim]{st.subject}[/]\n")
    if not risks:
        console.print(f"[green]✓[/] nothing to do — run [cyan]pf align validate {group} {project} --stage {st.name}[/]")
        raise typer.Exit(0)
    _print_risks(risks)
    console.print(
        f"\n[dim]implement: read {st.reference} in the project-onboarding toolkit, fix one finding, then validate.[/]"
    )
    raise typer.Exit(1 if any(r.blocking for r in risks) else 0)


@align_app.command("validate")
def cmd_align_validate(
    group: str,
    project: str,
    stage: str = typer.Option("", "--stage", help="a stage name; default is the current one"),
) -> None:
    """Phase three of a stage: the gate, with the evidence for its verdict.

    A check reports `unexercised` when the tool that would decide it is not
    installed. That is not a pass — it is the honest answer, and it does not
    close the gate, because a missing MetricFlow CLI must not wall a project off
    from the rest of the ladder.
    """
    from pf.onboard.ladder import BY_NAME, Ctx, Verdict, current, record

    if stage and stage not in BY_NAME:
        console.print(f"[red]unknown stage '{stage}'[/] — {', '.join(BY_NAME)}")
        raise typer.Exit(1)
    if stage:
        st = BY_NAME[stage]
    else:
        cur = current(root(), group, project)
        if cur is None:
            console.print(f"[green]✓[/] {group}/{project} is through every stage")
            raise typer.Exit(0)
        st = cur[0]

    c = Ctx(root=root(), group=group, project=project)
    verdict = Verdict(st.name, st.validate(c))
    console.print(f"[bold]{group}/{project}[/] [dim]— stage[/] [cyan]{st.name}[/]\n")
    _print_verdict(st, verdict)

    allowed, why = record(root(), group, project, st, verdict)

    if verdict.complete:
        console.print(f"\n[green]✓[/] {verdict.summary} — the next stage is open")
        raise typer.Exit(0)
    if verdict.open:
        console.print(
            f"\n[yellow]~[/] {verdict.summary}. The gate is open; the "
            f"unexercised checks are gaps in the evidence, not passes."
        )
        raise typer.Exit(0)

    console.print(f"\n[red]✗[/] {verdict.summary} — `pf align evaluate {group} {project} --stage {st.name}`")
    if not allowed:
        console.print(f"\n[red]■ {why}[/]")
        console.print(
            "[dim]Stop. Do not attempt this stage a fourth time — "
            "report what was tried and what decision it needs. "
            f"`pf loop reset onboard-{st.name} {group} {project}` "
            "clears the breaker once that decision is made.[/]"
        )
    raise typer.Exit(1)


@align_app.command("verify")
def cmd_align_verify(
    group: str,
    project: str,
    stage: str = typer.Option("", "--stage", help="a stage name; default is the current one"),
) -> None:
    """The checker half: judge the change, not the result.

    `validate` asks whether the project is correct now. This asks whether the
    change that got it there is one to accept — scope, size, and whether
    anything was switched off rather than fixed. They catch different things: a
    project passes every gate if you delete the test that was failing.

    Run it before committing a stage's work, and treat a rejection as a
    rejection. The default stance of a checker is no.
    """
    from pf.onboard.ladder import BY_NAME, Ctx, Verdict, current, verify

    if stage and stage not in BY_NAME:
        console.print(f"[red]unknown stage '{stage}'[/] — {', '.join(BY_NAME)}")
        raise typer.Exit(1)
    if stage:
        st = BY_NAME[stage]
    else:
        cur = current(root(), group, project)
        if cur is None:
            console.print(f"[green]✓[/] {group}/{project} is through every stage")
            raise typer.Exit(0)
        st = cur[0]

    c = Ctx(root=root(), group=group, project=project)
    verdict = Verdict(st.name, verify(c, st))
    console.print(f"[bold]{group}/{project}[/] [dim]— checker on stage[/] [cyan]{st.name}[/]\n")
    _print_verdict(st, verdict)
    if verdict.failures:
        console.print(
            f"\n[red]✗ REJECT[/] — {verdict.summary}. Narrow the change to what the finding needed and re-run."
        )
        raise typer.Exit(1)
    console.print(
        f"\n[green]✓ ACCEPT[/] — {verdict.summary}. Scope and shape are "
        f"fine; whether it addresses the right finding is not decidable "
        f"here and is still yours to confirm."
    )
    raise typer.Exit(0)


@align_app.command("ship")
def cmd_align_ship(
    group: str,
    project: str,
    stage: str = typer.Option("", "--stage", help="a stage name; default is the current one"),
    dry_run: bool = typer.Option(False, "--dry-run", help="record the proposal, open nothing"),
) -> None:
    """Ship one validated stage as one pull request.

    The stage's working-tree changes go through the same chain a loop proposal
    takes — gate, branch, impact, Recce, PR — scoped to the files the stage
    owns. A stage whose gate is closed is not shipped.
    """
    from pf.onboard.funnel import ship_stage
    from pf.onboard.ladder import BY_NAME, Ctx, Verdict, current

    if stage and stage not in BY_NAME:
        console.print(f"[red]unknown stage '{stage}'[/] — {', '.join(BY_NAME)}")
        raise typer.Exit(1)
    if stage:
        st = BY_NAME[stage]
    else:
        cur = current(root(), group, project)
        if cur is None:
            console.print(f"[green]✓[/] {group}/{project} is through every stage")
            raise typer.Exit(0)
        st = cur[0]
    c = Ctx(root=root(), group=group, project=project)
    verdict = Verdict(st.name, st.validate(c))
    _print_verdict(st, verdict)
    if not verdict.open:
        console.print(f"\n[red]✗[/] {verdict.summary} — not shipping a stage whose gate is closed")
        raise typer.Exit(1)
    from pf import trace

    with trace.start(root(), "command", f"align-ship-{st.name}", group=group, project=project) as tr:
        tr.intent(
            f"ship onboarding stage {st.name} as one pull request",
            stage=st.name,
            checks=[c.name for c in verdict.checks],
            open=verdict.open,
        )
        out = ship_stage(root(), group, project, st, verdict, dry_run=dry_run)
    colour = {"proposed": "green", "branched": "cyan", "recorded": "yellow"}.get(out.status, "red")
    console.print(f"\n[{colour}]{out.status}[/] stage {st.name} · {out.pr_url or out.branch or out.path}")
    if out.impact_severity:
        console.print(f"  impact {out.impact_severity} ({out.impact_total}) · {out.review}")
    if out.message:
        console.print(f"  [dim]{out.message}[/]")
    raise typer.Exit(0 if out.status in ("proposed", "branched", "recorded") else 1)


@align_app.command("funnel")
def cmd_align_funnel(
    group: str = typer.Argument(""), project: str = typer.Argument(""), as_json: bool = typer.Option(False, "--json")
) -> None:
    """Time-to-first-governed-metric, per project, from the ledger."""
    from pf.onboard.funnel import funnel_all

    targets = [(g, p) for g, p, _ in all_projects() if (not group or g == group) and (not project or p == project)]
    rows = funnel_all(root(), targets)
    if as_json:
        console.print_json(json.dumps([f.to_dict() for f in rows]))
        return
    t = Table(
        "group/project",
        "started",
        "stage",
        *[s[:4] for s in ("import", "ontology", "dialect", "layers", "metrics", "review")],
        "hours to first governed metric",
    )
    for f in rows:
        marks = ["[green]✓[/]" if s.passed else ("[yellow]•[/]" if s.attempts else "[dim]–[/]") for s in f.stages]
        h = f.hours_to_first_governed_metric
        t.add_row(
            f"{f.group}/{f.project}", f.started[:16] or "—", f.current, *marks, f"{h:.1f}" if h is not None else "—"
        )
    console.print(t)
    console.print(
        "[dim]• attempted  ✓ passed. The ladder records every `pf align validate`; "
        "the funnel is read back from the ledger, never declared.[/]"
    )


@align_app.command("stages")
def cmd_align_stages() -> None:
    """The ladder itself: what each stage is for, and why it is where it is."""
    from pf.onboard.ladder import STAGES

    table = Table()
    table.add_column("#", justify="right", style="dim")
    table.add_column("stage", style="cyan")
    table.add_column("subject")
    table.add_column("budget", justify="right", style="dim")
    for i, s in enumerate(STAGES, 1):
        table.add_row(str(i), s.name, s.subject, f"{s.token_budget:,}" if s.token_budget else "0")
    console.print(table)
    console.print(
        "[dim]Each stage is evaluate → implement → validate. The gate is code; only the middle phase is an agent's.[/]"
    )


@app.command("housekeeping")
def cmd_housekeeping(
    group: str = typer.Argument("", help="group (omit both for platform scope)"),
    project: str = typer.Argument("", help="project (omit both for platform scope)"),
    apply: bool = typer.Option(False, "--apply", help="Execute the automated tasks; default is plan only."),
    retention: int = typer.Option(
        None,
        "--retention-days",
        help="Retention override in days (defaults: "
        "PF_LAKE_RETENTION_DAYS/7 for a lakehouse, "
        "PF_OPS_RETENTION_DAYS/14 for the platform).",
    ),
) -> None:
    """Plan (and with --apply run) maintenance the engines do not do alone.

    With a group and project: lakehouse maintenance on that project's prod.
    DuckLake tasks execute — flush inlined data, merge adjacent files, expire
    snapshots past retention, delete the unreferenced files, in that order.
    Iceberg-on-R2 tasks report: the catalog compacts itself once told to, and
    expiry needs an engine with delete rights. A non-lakehouse prod exits 1.

    With no arguments: the platform's own accumulation — Dagster run history
    and orphaned compute logs, oversized dbt logs, expired PR and Elementary
    reports — plus a warning for any stray warehouse WAL.
    """
    from pf.housekeeping import plan_for_project, plan_platform, run

    if bool(group) != bool(project):
        console.print("[red]give a group and a project, or neither[/]")
        raise typer.Exit(1)

    if not group:
        report = plan_platform(root(), retention)
    else:
        report = plan_for_project(group, project, pdir(group, project), retention)
    for note in report.notes:
        console.print(f"[dim]{note}[/]")
    if not report.engine:
        raise typer.Exit(1)

    console.print(f"[bold]{group + '/' + project if group else 'platform'}[/] · {report.engine}")
    fragmented = [t for t in report.tables if t.get("files")]
    for t in sorted(fragmented, key=lambda t: -t["files"])[:10]:
        console.print(f"  [dim]{t['table']}: {t['files']} file(s), {t['bytes'] / 1e6:,.0f} MB[/]")
    for task in report.tasks:
        mark = "[green]auto[/]" if task.automated else "[yellow]manual[/]"
        console.print(f"  {mark} {task.name:24} {task.reason}")
        if task.manual:
            console.print(f"       [dim]{task.manual}[/]")

    if apply:
        done = run(report)
        for name in done.applied:
            console.print(f"  [green]✓[/] applied {name}")
        if not done.applied:
            console.print("  [dim]nothing automated to apply[/]")
    elif any(t.automated for t in report.tasks):
        console.print("[dim]plan only — re-run with --apply to execute[/]")


@app.command("bootstrap")
def bootstrap_cmd(
    group: str = typer.Argument("", help="group (omit with --all)"),
    project: str = typer.Argument("", help="project (omit with --all)"),
    all_: bool = typer.Option(False, "--all", help="every project in the repo"),
) -> None:
    """Re-run every post-scaffold step. Idempotent.

    Run this after upgrading the platform: a project created before a capability
    existed gets it here, rather than by hand-patching.
    """
    targets = all_projects() if all_ else [(group, project, pdir(group, project))]
    if not all_ and not (group and project):
        console.print("[red]give a group and project, or --all[/]")
        raise typer.Exit(1)

    # Repo-level, so it runs once rather than per project. Bootstrap is "re-run
    # every post-scaffold step", and installing the gate's hooks is exactly
    # that: a step every checkout needs and nobody remembers. Both of them —
    # `pre-commit` judges what is staged, `pre-push` re-measures what was
    # committed without it.
    from pf.loops.gate import install_hooks

    for hook, changed, detail in install_hooks(root()):
        console.print(f"  {'[green]✓[/]' if changed else '[dim]·[/]'} {hook + ' gate':24} [dim]{detail}[/]")

    failed = False
    for g, p, _ in targets:
        console.print(f"[bold]{g}/{p}[/]")
        results = _print_bootstrap(bootstrap(root(), g, p))
        failed = failed or not results
    raise typer.Exit(1 if failed else 0)


def _print_bootstrap(results) -> bool:
    ok = True
    for r in results:
        # `.get`, not `[...]`: a step returning a status this map has not been
        # taught yet is a display problem, and crashing the whole bootstrap over
        # one glyph turns it into an outage. `group air.yaml` returned "created"
        # and took `pf bootstrap --all` down with a KeyError.
        mark = {"ok": "[green]✓[/]", "created": "[green]+[/]", "skipped": "[dim]·[/]", "failed": "[red]✗[/]"}.get(
            r.status, "[yellow]?[/]"
        )
        console.print(f"  {mark} {r.name:24} [dim]{r.detail}[/]")
        ok = ok and r.ok
    return ok


@app.command("atlas")
def cmd_atlas(
    group: str = typer.Argument("", help="group (omit with --all)"),
    project: str = typer.Argument("", help="project (omit with --all)"),
    all_: bool = typer.Option(False, "--all", help="every project in the repo"),
    show_config: bool = typer.Option(False, "--config", help="what this project resolved to, and why"),
) -> None:
    """Publish a project's own atlas into its own folder.

    Written to `kg/atlas.html` beside the graph it draws, and regenerated around
    `dbt run` / `dbt build` according to that project's `atlas.yaml`. Platform
    defaults, then the group's file, then the project's — later wins.
    """
    from pf import atlas

    if not all_ and not (group and project):
        console.print("[red]give a group and project, or --all[/]")
        raise typer.Exit(1)
    targets = all_projects() if all_ else [(group, project, pdir(group, project))]

    failed = False
    for g, p, _ in targets:
        try:
            cfg = atlas.load_config(root(), g, p)
        except atlas.InvalidConfig as exc:
            console.print(f"[red]✗[/] {g}/{p}  {exc}")
            failed = True
            continue

        if show_config:
            console.print(f"[bold]{g}/{p}[/]")
            for f in ("enabled", "output", "phases", "keep_previous", "sections"):
                console.print(f"  {f:14} [dim]{getattr(cfg, f)}[/]")
            continue

        out = atlas.write(root(), g, p, cfg)
        if out is None:
            console.print(f"[dim]·[/] {g}/{p}  [dim]disabled in atlas.yaml[/]")
            continue
        facts = atlas.gather(root(), g, p)
        console.print(
            f"[green]✓[/] {g}/{p}  [dim]{out.relative_to(root())} · "
            f"{facts.nodes} node(s) · on: "
            f"{', '.join(cfg.phases) or 'request only'}[/]"
        )
        for gap in facts.gaps:
            console.print(f"    [yellow]gap[/] {gap}")
    raise typer.Exit(1 if failed else 0)


def cmd_arch(
    group: str = typer.Argument("", help="group (omit with --all)"),
    project: str = typer.Argument("", help="project (omit with --all)"),
    all_: bool = typer.Option(False, "--all", help="every project in the repo"),
    check: bool = typer.Option(False, "--check", help="fail on a stale map or an unmapped feature; writes nothing"),
    show: bool = typer.Option(False, "--show", help="print it instead of writing it"),
    as_json: bool = typer.Option(False, "--json", help="machine-readable summary"),
) -> None:
    """Design this project's architecture map — every feature, present or not.

    Written to `kg/architecture.md` and regenerated by every `pf bootstrap`, so
    a new project has one at scaffold time and an existing one gets it on the
    next bootstrap. Never hand-edit it.

    `--check` fails on a map that no longer matches its project, and on any
    directory the feature registry does not account for. It needs a built
    graph — run `pf kg build` first, or you are measuring the missing build.
    """
    from pf import architecture as arch

    if not all_ and not (group and project):
        console.print("[red]give a group and project, or --all[/]")
        raise typer.Exit(1)
    targets = all_projects() if all_ else [(group, project, pdir(group, project))]

    if show or as_json:
        for g, p, _ in targets:
            a = arch.gather(root(), g, p)
            print(arch.as_json(a) if as_json else arch.render(a), end="")
        raise typer.Exit(0)

    if check:
        failed = False
        for g, p, _ in targets:
            d = arch.drift(root(), g, p)
            console.print(f"[{'green' if d.ok else 'red'}]{'✓' if d.ok else '✗'}[/] {d}")
            failed = failed or not d.ok
        if failed:
            console.print("[dim]run `pf arch --all` to regenerate[/]")
        raise typer.Exit(1 if failed else 0)

    for g, p, _ in targets:
        path, a = arch.write(root(), g, p)
        problems = arch.lint_doc(path.read_text())
        n = estimate_tokens(path.read_text())
        console.print(f"[green]✓[/] {g}/{p}  [dim]{path.relative_to(root())} · ~{n} tokens · {len(a.gaps)} gap(s)[/]")
        for gap in a.gaps:
            console.print(f"    [yellow]gap[/] {gap.feature.title:22} [dim]{gap.feature.made_by}[/]")
        for u in a.unmapped:
            console.print(f"    [red]unmapped[/] {u} [dim]— add it to pf.architecture.FEATURES[/]")
        for x in problems:
            console.print(f"    [red]diagram[/] {x}")


@app.command("bootstrap-steps")
def cmd_bootstrap_steps() -> None:
    """What `pf bootstrap` does, and why each step exists."""
    t = Table("step", "why")
    for s in STEPS:
        t.add_row(s.name, s.why)
    console.print(t)


@app.command()
def work(group: str, project: str) -> None:
    """Launch Claude Code scoped to exactly one project."""
    d = pdir(group, project)
    console.print(f"[dim]cwd → {d}[/]")
    os.chdir(d)
    os.execvp("claude", ["claude"])


# ------------------------------------------------------------ graph & card --
@kg_app.command("build")
def cmd_kg_build(
    group: str = typer.Argument("", help="omit for every group"),
    project: str = typer.Argument("", help="omit for every project in the group"),
    parse: bool = typer.Option(True, help="parse the dbt project first if it has no manifest"),
) -> None:
    """Rebuild knowledge graphs. No arguments → every project."""
    targets = _targets(group, project)
    rows: list[tuple[str, dict[str, int]]] = []
    for g, p, d in targets:
        # The builder treats the manifest as optional and degrades without it.
        # That is the right default for a source of documentation and the wrong
        # one for the graph CI gates against: no manifest means no Model, Metric
        # or Exposure nodes, and a blast-radius query over that graph finds
        # nothing and says so.
        if parse:
            from pf.runtime.dbt_runtime import ensure_manifest
            from pf.runtime.warehouse import Warehouse

            ensure_manifest(d, duckdb_path=Warehouse.for_project(d, g, p).path)
        rows.append((f"{g}/{p}", build_graph(d, group=g, project=p)))

    if len(rows) == 1:
        name, counts = rows[0]
        t = Table("kind", "nodes", title=f"{name} graph")
        for k, v in sorted(counts.items()):
            t.add_row(k, str(v))
        console.print(t)
        return

    # Across many projects the per-kind breakdown is noise; what is worth seeing
    # at a glance is the kinds whose absence means something. A zero here is the
    # finding — no Model means the gate cannot run at all.
    t = Table("project", "nodes", "models", "metrics", "policies", title=f"{len(rows)} graph(s) rebuilt")
    for name, counts in rows:

        def cell(kind: str, c: dict[str, int] = counts) -> str:
            n = c.get(kind, 0)
            return str(n) if n else "[red]0[/]"

        t.add_row(name, str(sum(counts.values())), cell("Model"), cell("Metric"), cell("Policy"))
    console.print(t)


@kg_app.command("bloom")
def cmd_kg_bloom(
    out: str = typer.Option("", help="output directory (default: docs/bloom)"),
) -> None:
    """Export every project's graph as one Neo4j Bloom workspace.

    Eight project graphs, unioned and qualified by project, plus the perspective
    that makes 13,000 nodes readable — colours by plane, `Column` hidden, and
    the questions people actually ask saved as search phrases.
    """
    from pf.bloom import write

    corpus, paths = write(root(), out or None)
    console.print(
        f"[green]✓[/] {len(corpus.nodes):,} nodes, {len(corpus.edges):,} edges from {len(corpus.projects)} project(s)"
    )
    if corpus.dangling:
        # Neo4j rejects a dangling relationship and names one row. Naming all of
        # them here is the difference between a fixable report and a hunt.
        console.print(f"[yellow]![/] {len(corpus.dangling)} edge(s) dropped for a missing endpoint:")
        for kind, missing in corpus.dangling[:10]:
            console.print(f"    {kind} → {missing}")
        if len(corpus.dangling) > 10:
            console.print(f"    … and {len(corpus.dangling) - 10} more")
    for path in paths:
        console.print(f"    {path}")


@kg_app.command("card")
def cmd_kg_card(
    group: str = typer.Argument("", help="omit for every group"),
    project: str = typer.Argument("", help="omit for every project in the group"),
) -> None:
    """Regenerate context cards. No arguments → every project."""
    targets = _targets(group, project)
    for g, p, d in targets:
        card = render_project_card(d, g, p)
        tokens = estimate_tokens(card.read_text(encoding="utf-8"))
        ok = tokens <= PROJECT_CARD_BUDGET
        # Rendering reports the budget but does not enforce it — `pf tokens` is
        # the enforcement point, and having two commands fail on the same
        # condition means fixing it twice and trusting neither.
        console.print(f"[{'green' if ok else 'red'}]✓[/] {g}/{p}  [dim](~{tokens} tokens / {PROJECT_CARD_BUDGET})[/]")
    # Once per group, not once per project: the group card is a roster of
    # sisters, so rendering it inside the loop rewrites the same file N times.
    for g in sorted({g for g, _, _ in targets}):
        render_group_card(root() / "groups" / g, g)


@kg_app.command("check")
def cmd_kg_check(
    group: str = typer.Argument("", help="omit for every group"),
    project: str = typer.Argument("", help="omit for every project in the group"),
    strict: bool = typer.Option(False, "--strict", help="a project that cannot be judged fails too"),
    parse: bool = typer.Option(True, help="parse the dbt project first if it has no manifest"),
) -> None:
    """Is each committed graph current with the dbt project beside it?

    The graph has no clock. One built before a model landed answers every query
    confidently and wrongly, and nothing else in the repo notices — it simply
    holds fewer nodes than the project has models. This is what notices.
    """
    from pf.kg.build import graph_drift

    drifted = unexercised = 0
    for g, p, d in _targets(group, project):
        # `target/` is gitignored, so a fresh checkout — every CI runner — has no
        # manifest to compare the committed graph against. Without this the check
        # reports "not exercised" everywhere it matters most and passes.
        if parse:
            from pf.runtime.dbt_runtime import ensure_manifest
            from pf.runtime.warehouse import Warehouse

            try:
                ensure_manifest(d, duckdb_path=Warehouse.for_project(d, g, p).path)
            except Exception as exc:  # noqa: BLE001 — reported per project, not fatal
                console.print(f"[dim]{g}/{p}: dbt parse failed — {exc}[/]")
        report = graph_drift(d, f"{g}/{p}")
        console.print(report.render())
        if not report.exercised:
            unexercised += 1
        elif report.total:
            drifted += 1

    if drifted:
        console.print(f"[red]{drifted} stale graph(s)[/] — run `pf kg build` and commit kg/graph.json")
    if unexercised and strict:
        console.print(f"[red]{unexercised} graph(s) could not be checked[/]")
    raise typer.Exit(1 if drifted or (unexercised and strict) else 0)


@kg_app.command("search")
def cmd_kg_search(group: str, project: str, term: str) -> None:
    """Search the graph."""
    console.print(kg_search(pdir(group, project) / "kg" / "graph.duckdb", term))


@kg_app.command("neighbors")
def cmd_kg_neighbors(group: str, project: str, node: str, depth: int = 1) -> None:
    """Explore around a node."""
    console.print(kg_neighbors(pdir(group, project) / "kg" / "graph.duckdb", node, depth=depth))


# ---------------------------------------------------------------- impact ----
@app.command()
def impact(
    group: str, project: str, node: str, record: bool = typer.Option(True, help="write to the tracking DB")
) -> None:
    """Blast radius of changing a node. The merge gate."""
    gp = pdir(group, project) / "kg" / "graph.duckdb"
    try:
        report = impact_of(gp, node)
    except KeyError:
        console.print(f"[red]node '{node}' not in graph[/]")
        console.print(kg_search(gp, node.split(":")[-1]))
        raise typer.Exit(1)
    console.print(report.render())
    if record:
        obs.record_impact(
            group=group,
            project=project,
            root_node=node,
            severity=report.severity,
            total=report.total,
            report=report.to_dict(),
        )
    if report.severity == "breaking":
        raise typer.Exit(1)


@app.command("impact-gate")
def cmd_impact_gate(
    group: str,
    project: str,
    nodes: str,
    decisions: str = typer.Option(
        "",
        "--decisions",
        help="comma-separated decision records (decisions/*.md) this change adds or edits; "
        "a breaking radius is reported, not blocked, when there is one",
    ),
) -> None:
    """CI gate over a comma-separated set of changed nodes."""
    gp = pdir(group, project) / "kg" / "graph.duckdb"
    try:
        code, rendered = impact_gate(
            gp,
            [n.strip() for n in nodes.split(",") if n.strip()],
            decisions=[d.strip() for d in decisions.split(",") if d.strip()],
        )
    except GateNotExercised as exc:
        console.print(f"[red]✗[/] gate not exercised — {exc}")
        raise typer.Exit(1) from exc
    console.print(rendered)
    raise typer.Exit(code)


# ----------------------------------------------------------------- checks ---
@app.command()
def check(
    group: str = "", project: str = "", impact: bool = typer.Option(True, help="also gate on blast radius of changes")
) -> None:
    """Ontology conformance, and the blast radius of anything you have changed."""
    targets = [(g, p, d) for g, p, d in all_projects() if (not group or g == group) and (not project or p == project)]
    if not targets:
        # A named group with nothing in it used to exit 0 here, so a family that
        # was scaffolded and then abandoned passed every gate in the repo by
        # having nothing to fail. Whether that is an error depends on what the
        # family claims to be: `proposed` is allowed to be empty, `active` is not.
        from pf import groups as groups_mod

        if group:
            try:
                manifest = groups_mod.load(root(), group)
            except groups_mod.GroupError as exc:
                console.print(f"[red]✗[/] {escape(group)}  {escape(str(exc))}")
                raise typer.Exit(1) from None
            if manifest.strict:
                console.print(
                    f"[red]✗[/] {group} is {manifest.lifecycle} and has no projects — nothing here can be conformant"
                )
                raise typer.Exit(1)
            console.print(f"[yellow]no projects in {group}[/] (lifecycle: {manifest.lifecycle})")
            raise typer.Exit(0)
        console.print("[yellow]no projects found[/]")
        raise typer.Exit(0)

    # Before anything project-specific: does git agree with the gate about what
    # is generated? When it does not, every later diff is polluted with files
    # nobody edited, and a reviewer stops reading them.
    tracked = tracked_denied(root())
    if tracked:
        console.print(
            f"[red]✗[/] tracked artefacts  {len(tracked)} file(s) git is tracking that the gate calls generated"
        )
        for r in tracked[:8]:
            console.print(f"    [red]{r.path}[/] [dim]({r.rule})[/]")
        if len(tracked) > 8:
            console.print(f"    [dim]…and {len(tracked) - 8} more[/]")
        console.print("    [dim]git rm --cached <paths>, then add the pattern to .gitignore[/]")
    else:
        console.print("[green]✓[/] tracked artefacts  git and gate.yaml agree")

    # The gate is enforced locally first — so an uninstalled hook is not a
    # missing convenience, it is the gate not running at all. This check exists
    # because that was true for the whole life of the repo and nothing said so:
    # `maxFiles` and the staged-set denylist were unenforced while reading as
    # configured.
    #
    # Both hooks, because they fail differently. Without `pre-commit` nothing
    # judges a commit before it is made; without `pre-push` nothing re-measures
    # one that was made with `--no-verify`, or before the hooks were installed
    # at all — and the whole point of that second look is that the first one
    # leaves no trace when it is skipped.
    from pf.loops.gate import hooks_status

    for hook, hstate, hdetail in hooks_status(root()):
        label = f"{hook} gate".ljust(17)
        if hstate == "ok":
            console.print(f"[green]✓[/] {label} {hdetail}")
        elif hstate == "no-git":
            console.print(f"[dim]·[/] {label} {hdetail}")
        else:
            console.print(f"[red]✗[/] {label} {hdetail}")
            console.print("    [dim]run `pf install-hook`[/]")

    topo = validate_topology()
    topo_errors = [i for i in topo if i.severity == "error"]
    mark = "[red]✗[/]" if topo_errors else "[green]✓[/]"
    console.print(f"{mark} ontology + topology  {len(topo_errors)} error(s), {len(topo) - len(topo_errors)} warning(s)")
    for i in topo:
        console.print(f"    {i}")

    failed = bool(topo_errors) or bool(tracked)
    from pf import groups as groups_mod

    # The agent's own gate. A change to a prompt, the routing table, a skill or
    # a pin is judged by the contract evals the way a model change is judged
    # by impact — here, in the same command, so CI cannot run one and not the
    # other.
    from pf import pr as pr_mod
    from pf.evals import gate as eval_gate
    from pf.runtime.dbt_runtime import validate_paths

    erep = eval_gate.run_gate(root(), group, project, changed=pr_mod.changed_files(root()))
    if erep.required:
        mark = "[red]✗[/]" if erep.contract_ok is False else "[green]✓[/]"
        console.print(
            f"{mark} agent surface  {len(erep.surface)} file(s) changed; "
            f"contract evals {'fail' if erep.contract_ok is False else 'pass'}"
        )
        for c in erep.contract:
            if c["outcome"] == "fail":
                console.print(f"    [red]{c['name']}[/] {c['detail']}")
        if erep.live_required:
            console.print(
                f"    [yellow]![/] prompt/skill changed — `pf evals-gate "
                f"{group or '<group>'} {project or '<project>'} --live` "
                f"before merging"
            )
        failed = failed or erep.contract_ok is False
    else:
        console.print("[green]✓[/] agent surface  unchanged")

    strict_groups: dict[str, bool] = {}
    for g, p, d in targets:
        issues = validate_project(d) + validate_paths(d)
        inst = validate_instance(root() / "groups" / g / "ontology" / "instance.yaml")
        if g not in strict_groups:
            try:
                strict_groups[g] = groups_mod.load(root(), g).strict
            except groups_mod.GroupError:
                # Unmanaged: legacy, and not something to start failing over.
                strict_groups[g] = False
        errors = [i for i in issues + inst if i.severity == "error"]
        warns = [i for i in issues + inst if i.severity == "warning"]
        if strict_groups[g]:
            # A family that declared itself live does not get to carry warnings
            # forever. Before the lifecycle existed this severity had to be one
            # value for every group, and picking the strict one is how five of
            # nine projects came to be permanently yellow and ignored.
            errors, warns = errors + warns, []
        mark = "[red]✗[/]" if errors else "[green]✓[/]"
        console.print(f"{mark} {g}/{p}  {len(errors)} error(s), {len(warns)} warning(s)")
        for i in errors + warns:
            console.print(f"    {i}")
        failed = failed or bool(errors)

        if impact:
            failed = _impact_on_changes(g, p, d) or failed
    raise typer.Exit(1 if failed else 0)


def _impact_on_changes(group: str, project: str, d: Path) -> bool:
    """Blast radius of every uncommitted change to models or sources.

    This is the gate that makes impact analysis structural rather than a rule an
    agent has to remember. It was written after a session in which the agent
    regenerated staging models, broke three marts, and never ran the gate it had
    built for exactly that failure.
    """
    changed = _changed_nodes(d)
    if not changed:
        return False
    gp = d / "kg" / "graph.duckdb"
    if not gp.exists():
        console.print("    [yellow]graph not built; cannot assess impact[/]")
        return False
    report = impact_of_many(gp, changed)
    if report.total == 0:
        console.print(f"    [green]✓[/] {len(changed)} changed node(s), no downstream impact")
        return False
    console.print(f"    [dim]changed:[/] {', '.join(changed)}")
    for line in report.render().splitlines():
        console.print(f"    {line}")
    obs.record_impact(
        group=group,
        project=project,
        root_node=",".join(changed),
        severity=report.severity,
        total=report.total,
        report=report.to_dict(),
    )
    return report.severity == "breaking"


def _changed_nodes(project_dir: Path) -> list[str]:
    """Graph node ids for models/sources touched in the working tree."""
    proc = subprocess.run(
        ["git", "status", "--porcelain", "--", str(project_dir)], capture_output=True, text=True, cwd=str(root())
    )
    nodes: list[str] = []
    for line in proc.stdout.splitlines():
        path = line[3:].strip().strip('"')
        p = Path(path)
        if p.suffix == ".sql" and "models" in p.parts:
            nodes.append(f"model:{p.stem}")
        elif p.suffix == ".py" and "sources" in p.parts:
            nodes.append(f"source:{p.stem}")
    return sorted(set(nodes))


@app.command("evals-gen")
def cmd_evals_gen(
    group: str,
    project: str,
    toolkit: str = typer.Option("", help="only templates from these toolkits (comma-separated)"),
) -> None:
    """Ground every toolkit's eval templates in this project's own models.

    A toolkit knows what correct judgement looks like; it cannot know which
    tables to say it about. This resolves the second half from the project's
    knowledge graph and writes real cases into `evals/cases/generated/`.
    """
    from pf.evals.generate import generate
    from pf.evals.template import TemplateError

    pdir(group, project)  # exits if the project does not exist
    wanted = {t.strip() for t in toolkit.split(",") if t.strip()} or None

    try:
        results = generate(root(), group, project, toolkits=wanted)
    except TemplateError as exc:
        console.print(f"[red]✗[/] {exc}")
        raise typer.Exit(1) from exc

    if not results:
        console.print(
            "[yellow]no templates found[/] [dim]— toolkits ship them in platform/toolkits/<toolkit>/evals/templates/[/]"
        )
        raise typer.Exit(0)

    for r in results:
        if r.path:
            console.print(f"  [green]✓[/] {r.template.toolkit:<14} {r.template.name}")
        else:
            console.print(f"  [yellow]–[/] {r.template.toolkit:<14} {r.template.name} [dim]{r.skipped}[/]")

    written = [r for r in results if r.path]
    console.print(f"\n{len(written)} case(s) written to groups/{group}/projects/{project}/evals/cases/generated/")
    if written:
        console.print(
            "[dim]Generated from this project's models — the reasoning is the "
            "toolkit's, the expectations are a starting point. Read them "
            "before trusting a green run.[/]"
        )


@app.command()
def evals(
    group: str = typer.Argument("", help="omit to run the platform tier alone"),
    project: str = typer.Argument(""),
    live: bool = typer.Option(False, "--live", help="call the real models and grade the responses (costs money)"),
    samples: int = typer.Option(1, help="samples per live case; >1 exposes unstable prompts"),
    agent: str = typer.Option("", help="only cases for this agent"),
    tag: str = typer.Option("", help="only cases carrying this tag"),
    scope: str = typer.Option("", help="platform, group or project; default is every tier that applies"),
) -> None:
    """Test the parts of this platform that are prompts.

    Two tiers. The contract tier is deterministic, needs no credential and costs
    nothing, so it runs by default and belongs in CI. The live tier calls the
    real models and is the only one that can tell you a prompt got worse — it is
    opt-in because it bills.
    """
    from pf.evals import discover, run_contract, run_live
    from pf.evals.case import CaseError

    scopes = {s.strip() for s in scope.split(",") if s.strip()} or None

    # --------------------------------------------------------- contract ----
    console.print("[bold]contract[/] [dim]— no credential, no spend[/]")
    contract = run_contract(root(), group, project)
    for r in contract:
        mark = {"pass": "[green]✓[/]", "warn": "[yellow]![/]", "fail": "[red]✗[/]"}[r.outcome]
        console.print(f"  {mark} {r.name:<44} [dim]{r.detail}[/]")
    failed = any(r.outcome == "fail" for r in contract)

    # ------------------------------------------------------------ cases ----
    # Loading every case is itself a check: a malformed fixture or an expectation
    # naming a field the schema does not have is caught here, for free, instead
    # of after a round of billed calls.
    try:
        cases = discover(
            root(),
            group or None,
            project or None,
            agents={agent} if agent else None,
            tags={tag} if tag else None,
            scopes=scopes,
        )
    except CaseError as exc:
        console.print(f"[red]✗[/] {exc}")
        raise typer.Exit(1) from exc

    tiers: dict[str, list] = {}
    for c in cases:
        tiers.setdefault(c.scope, []).append(c)

    console.print(f"\n[bold]cases[/] [dim]— {len(cases)} loaded[/]")
    for tier in ("platform", "group", "project"):
        owned: dict[str, int] = {}
        for c in tiers.get(tier, []):
            owned[c.owner or "—"] = owned.get(c.owner or "—", 0) + 1
        if owned:
            detail = ", ".join(f"{k} ({v})" for k, v in sorted(owned.items()))
            console.print(f"  [cyan]{tier:<9}[/] {detail}")
    if not cases:
        console.print("  [dim]none — add cases to a toolkit's evals/, or this project's evals/cases/[/]")

    if not live:
        if cases:
            console.print("\n[dim]cases loaded and valid; --live to grade them against the real models[/]")
        raise typer.Exit(1 if failed else 0)

    # ---------------------------------------------------------- live -------
    if not group or not project:
        console.print("[red]✗[/] --live needs a group and a project: the agents run against a project's context card")
        raise typer.Exit(1)

    from pf.agents.base import NoCredentials

    console.print(f"\n[bold]live[/] [dim]— {len(cases)} case(s) × {samples} sample(s)[/]")
    try:
        report = run_live(root(), group, project, cases, samples=samples)
    except NoCredentials as exc:
        console.print(f"[red]✗[/] {exc}")
        raise typer.Exit(1) from exc

    for r in report.results:
        if r.error:
            mark, note = "[red]✗[/]", f"[red]{r.error}[/]"
        elif r.ok:
            mark, note = "[green]✓[/]", f"[dim]{r.pass_rate}  {r.tokens:,}t[/]"
        elif r.flaky:
            mark, note = "[yellow]![/]", f"[yellow]unstable {r.pass_rate}[/]"
        else:
            mark, note = "[red]✗[/]", f"[red]{r.pass_rate}[/]"
        console.print(f"  {mark} [dim]{r.case.scope[:4]}[/] {r.case.qualified_name:<52} {note}")
        for f in r.failures:
            console.print(f"      [red]{f}[/]")

    console.print(f"\n  {report.tokens:,} tokens  ${report.usd:.4f}")
    if report.flaky:
        console.print(
            f"  [yellow]{len(report.flaky)} unstable[/] [dim]— passed some "
            f"samples and not others; the prompt is not wrong, it is "
            f"underdetermined[/]"
        )
    raise typer.Exit(1 if failed or not report.ok else 0)


@app.command()
def tokens(
    exact: bool = typer.Option(False, help="use the Anthropic count_tokens API"),
    group: str = typer.Option("", "--group", help="one family's artefacts"),
) -> None:
    """Enforce the always-on token budget. Fails if a card is over.

    The total at the bottom is the worst *single session*, not the sum of every
    tenant's artefacts. A session loads one project, its group and the platform
    rows; adding a fiftieth family does not make any existing session larger,
    and a number that grows with the fleet would say it does.
    """
    rows, over = [], False
    per_session: dict[str, int] = {}
    for g, p, d in all_projects():
        if group and g != group:
            continue
        for artefact, path, budget in [
            ("context_card", d / "kg" / "context_card.md", PROJECT_CARD_BUDGET),
            ("project_claude", d / "CLAUDE.md", PROJECT_CLAUDE_BUDGET),
        ]:
            if not path.exists():
                continue
            text = path.read_text(encoding="utf-8")
            n = _count(text, exact)
            obs.record_token_budget(group=g, project=p, artefact=artefact, tokens=n, budget=budget)
            over = over or n > budget
            rows.append((f"{g}/{p}", artefact, n, budget, "OK" if n <= budget else "OVER"))
            per_session[f"{g}/{p}"] = per_session.get(f"{g}/{p}", 0) + n
    group_totals: dict[str, int] = {}
    for g in (root() / "groups").iterdir() if (root() / "groups").exists() else []:
        if group and g.name != group:
            continue
        card = g / "kg" / "group_card.md"
        if card.exists():
            n = _count(card.read_text(encoding="utf-8"), exact)
            obs.record_token_budget(group=g.name, project="", artefact="group_card", tokens=n, budget=GROUP_CARD_BUDGET)
            over = over or n > GROUP_CARD_BUDGET
            rows.append((g.name, "group_card", n, GROUP_CARD_BUDGET, "OK" if n <= GROUP_CARD_BUDGET else "OVER"))
            group_totals[g.name] = group_totals.get(g.name, 0) + n
        claude = g / "CLAUDE.md"
        if claude.exists():
            n = _count(claude.read_text(), exact)
            obs.record_token_budget(
                group=g.name, project="", artefact="group_claude", tokens=n, budget=GROUP_CLAUDE_BUDGET
            )
            over = over or n > GROUP_CLAUDE_BUDGET
            rows.append((g.name, "group_claude", n, GROUP_CLAUDE_BUDGET, "OK" if n <= GROUP_CLAUDE_BUDGET else "OVER"))
            group_totals[g.name] = group_totals.get(g.name, 0) + n

    platform_total = 0
    # The router is loaded by every session in the repo and was the only
    # always-on artefact with no budget — which makes it the one file where a
    # table of every group would grow the preamble for all of them.
    router = root() / "CLAUDE.md"
    if router.exists():
        n = _count(router.read_text(), exact)
        rows.append(("platform", "CLAUDE.md", n, ROUTER_BUDGET, "OK" if n <= ROUTER_BUDGET else "OVER"))
        over = over or n > ROUTER_BUDGET
        platform_total += n

    routing = root() / "platform" / "toolkits" / "ROUTING.md"
    if routing.exists():
        n = _count(routing.read_text(encoding="utf-8"), exact)
        rows.append(("platform", "ROUTING.md", n, ROUTING_BUDGET, "OK" if n <= ROUTING_BUDGET else "OVER"))
        over = over or n > ROUTING_BUDGET
        platform_total += n

    from pf.vendor.card import VENDOR_CARD_BUDGET

    vcard = root() / "docs" / "VENDOR-CARD.md"
    if vcard.exists():
        n = _count(vcard.read_text(encoding="utf-8"), exact)
        rows.append(("platform", "VENDOR-CARD.md", n, VENDOR_CARD_BUDGET, "OK" if n <= VENDOR_CARD_BUDGET else "OVER"))
        over = over or n > VENDOR_CARD_BUDGET

    t = Table("scope", "artefact", "tokens", "budget", "status", title="Always-on token budget")
    for r in rows:
        t.add_row(r[0], r[1], str(r[2]), str(r[3]), f"[green]{r[4]}[/]" if r[4] == "OK" else f"[red]{r[4]}[/]")
    console.print(t)
    if per_session:
        worst, cost = max(
            ((k, v + group_totals.get(k.split("/")[0], 0) + platform_total) for k, v in per_session.items()),
            key=lambda kv: kv[1],
        )
        console.print(
            f"[dim]worst single session ≈ {cost} tokens ({worst}); a further group costs existing sessions nothing[/]"
        )
    else:
        console.print(f"[dim]platform preamble ≈ {platform_total} tokens[/]")
    raise typer.Exit(1 if over else 0)


def _count(text: str, exact: bool) -> int:
    if not exact:
        return estimate_tokens(text)
    try:
        import anthropic

        client = anthropic.Anthropic()
        return client.messages.count_tokens(
            model="claude-opus-5",
            messages=[{"role": "user", "content": text}],
        ).input_tokens
    except Exception as exc:  # noqa: BLE001 — fall back to the estimate
        console.print(f"[yellow]count_tokens unavailable ({exc}); using estimate[/]")
        return estimate_tokens(text)


# ------------------------------------------------------------------ data ----
@app.command("gen-staging")
def cmd_gen_staging(group: str, project: str, overwrite: bool = typer.Option(False, "--overwrite")) -> None:
    """Generate 1:1 staging models with role-driven cleaning from annotations."""
    d = pdir(group, project)
    try:
        written = generate_staging(d, overwrite=overwrite)
    except FileNotFoundError as exc:
        console.print(f"[red]{exc}[/]")
        raise typer.Exit(1)
    if not written:
        console.print("[yellow]nothing written — pass --overwrite to regenerate[/]")
        return
    for p in written:
        console.print(f"  [green]+[/] {p.relative_to(d)}")
    console.print(f"[green]✓[/] {len(written)} file(s)")


@app.command()
def seed(group: str, project: str) -> None:
    """Run the project's pipelines and dbt build, then rebuild graph + card."""
    d = pdir(group, project)
    module = project.replace("-", "_")
    seed_script = d / "src" / module / "seed.py"
    if seed_script.exists():
        console.print(f"[dim]running {seed_script}[/]")
        r = subprocess.run([sys.executable, str(seed_script)], cwd=str(d))
        if r.returncode:
            raise typer.Exit(r.returncode)
    else:
        console.print("[yellow]no seed.py — skipping data load[/]")
    cmd_kg_build(group, project)
    cmd_kg_card(group, project)


@app.command("run-all")
def run_all(group: str) -> None:
    """Run every sister project in parallel, then the roll-up."""
    sisters = [(g, p, d) for g, p, d in all_projects() if g == group and not p.endswith("-rollup")]
    rollups = [(g, p, d) for g, p, d in all_projects() if g == group and p.endswith("-rollup")]
    procs = []
    for g, p, _d in sisters:
        console.print(f"[cyan]▸[/] launching {g}/{p}")
        procs.append((p, subprocess.Popen([sys.executable, "-m", "pf.cli", "seed", g, p], cwd=str(root()))))
    failed = False
    for name, proc in procs:
        rc = proc.wait()
        console.print(f"  {'[green]✓[/]' if rc == 0 else '[red]✗[/]'} {name}")
        failed = failed or rc != 0
    for g, p, _d in rollups:
        console.print(f"[cyan]▸[/] roll-up {g}/{p}")
        seed(g, p)
    raise typer.Exit(1 if failed else 0)


@app.command()
def status() -> None:
    """Show every group and project."""
    t = Table("group", "project", "warehouse", "graph nodes", "card tokens")
    for g, p, d in all_projects():
        wh = d / "data"
        dbs = list(wh.glob("*.duckdb")) if wh.exists() else []
        gp = d / "kg" / "graph.duckdb"
        n = "—"
        if gp.exists():
            from pf.kg.store import open_graph

            with open_graph(gp, read_only=True) as gr:
                n = str(sum(gr.counts().values()))
        card = d / "kg" / "context_card.md"
        ct = str(estimate_tokens(card.read_text(encoding="utf-8"))) if card.exists() else "—"
        t.add_row(g, p, dbs[0].name if dbs else "—", n, ct)
    console.print(t)


@app.command()
def ontology() -> None:
    """Print the platform ontology."""
    o = load_ontology()
    t = Table("class", "parent", "abstract", "description", title=f"Ontology v{o.version}")
    for c in o.classes.values():
        t.add_row(c.name, c.parent or "", "yes" if c.abstract else "", c.description)
    console.print(t)
    console.print(f"[dim]roles: {', '.join(o.roles)}[/]")


@app.command("dagster-workspace")
def cmd_dagster_workspace() -> None:
    """Generate platform/workspace.yaml — one code location per project.

    Paths are absolute: Dagster resolves a relative `working_directory` against
    the process cwd, not against the workspace file, so a relative path silently
    resolves outside the repo. Absolute means machine-local, so the file is
    gitignored and regenerated — by this command, and by every `pf bootstrap` —
    rather than shared. A fresh clone gets it from either.

    The same writer `pf bootstrap` uses, rather than a second copy of it: two
    generators for one file is how the file came to disagree with itself
    depending on which command last touched it.
    """
    from pf.scaffold.bootstrap import _register_code_location

    r = root()
    result = _register_code_location(r, "", "")
    console.print(f"[green]✓[/] {r / 'platform' / 'workspace.yaml'}  ({result.detail})")
    console.print(f"  run: [cyan]DAGSTER_HOME={r}/.dagster uv run dagster dev -w platform/workspace.yaml[/]")


# ------------------------------------------------------------------ stack --
stack_app = typer.Typer(help="The control plane: one Postgres, one origin, one image.")
app.add_typer(stack_app, name="stack")


def _stack_dir() -> Path:
    return root() / "platform" / "stack"


@stack_app.command("render")
def cmd_stack_render(
    listen: int = typer.Option(frontdoor.LISTEN, help="Front-door port."),
    static: str = typer.Option("", help="Path nginx serves /pf/ from. Defaults to the generated www/ in this repo."),
) -> None:
    """Generate nginx, supervisor and the Dagster storage block.

    Everything here is derived from the project roster, so it is regenerated
    rather than edited: adding a sister shifts recce's port assignments, and a
    hand-edited nginx.conf would keep pointing at the old ones.
    """
    r = root()
    out = _stack_dir()
    (out / "www").mkdir(parents=True, exist_ok=True)

    roster = all_projects()
    svcs = frontdoor.services(roster)
    locs = frontdoor.code_locations(roster)
    www = static or str(out / "www")

    files = {
        out / "nginx.conf": frontdoor.nginx_conf(svcs, listen=listen, static=www),
        out / "supervisord.conf": frontdoor.supervisor_conf(
            svcs, locs, repo=r, nginx_conf_path=str(out / "nginx.conf")
        ),
        out / "workspace.yaml": frontdoor.workspace_yaml(locs),
        out / "www" / "index.html": frontdoor.landing_html(svcs, listen=listen),
        out / "www" / "recce-down.html": frontdoor.recce_down_html(),
        out / "www" / "bar.css": frontdoor.bar_css(),
        out / "www" / "bar.js": frontdoor.bar_js(),
    }
    for path, text in files.items():
        path.write_text(text, encoding="utf-8")
        console.print(f"[green]✓[/] {path.relative_to(r)}")

    s = storage.settings()
    # DAGSTER_HOME wins: the container sets it, and writing the storage block
    # into a `.dagster` the instance is not reading is a silent no-op that looks
    # exactly like success.
    home = Path(os.environ.get("DAGSTER_HOME") or (r / ".dagster"))
    path, changed = storage.write(home, s, base=r / ".dagster" / "dagster.yaml")
    where = (
        f"postgres {s.host}:{s.port}/{s.db} schema={s.schema}" if s else f"sqlite (set {storage.ENV_HOST} for postgres)"
    )
    shown = path.relative_to(r) if path.is_relative_to(r) else path
    console.print(f"[green]✓[/] {shown}  {'updated' if changed else 'unchanged'} — {where}")

    ports = {x.project: x.port for x in locs}
    t = Table(
        "project",
        "group",
        "code server",
        "recce",
        "on boot",
        title=f"{len(locs)} code location(s), {len(svcs)} review server(s)",
    )
    for x in svcs:
        t.add_row(
            x.project,
            x.group,
            str(ports.get(x.project, "—")),
            str(x.port),
            "recce" if x.reviewed else "[dim]code only[/]",
        )
    if svcs:
        console.print(t)


@stack_app.command("db-init")
def cmd_stack_db_init() -> None:
    """Create Dagster's role and schema in OpenMetadata's database.

    Run once, as an admin. Dagster's own role cannot do this and should not be
    able to — it has no rights in `public`, which is the entire point of putting
    the two products in one database.
    """
    s = storage.settings()
    if s is None:
        console.print(f"[red]{storage.ENV_HOST} is not set[/] — nothing to initialise. See docs/STACK.md.")
        raise typer.Exit(1)
    admin = storage.admin_settings(s)
    try:
        for line in storage.ensure_schema(s, admin):
            console.print(f"[green]✓[/] {line}")
    except ImportError:
        console.print("[red]psycopg2 is not installed[/] — [cyan]uv sync --extra stack[/]")
        raise typer.Exit(1) from None
    except Exception as exc:  # noqa: BLE001 - the driver raises many types
        console.print(f"[red]✗[/] {type(exc).__name__}: {exc}")
        raise typer.Exit(1) from None


@stack_app.command("token")
def cmd_stack_token() -> None:
    """Print the catalogue's ingestion-bot JWT, for `export`.

    Prints a credential to stdout — that is the whole job:

        export OPENMETADATA_JWT_TOKEN="$(pf stack token)"

    Echoes `OPENMETADATA_JWT_TOKEN` when it is already set, so the command is
    safe to use unconditionally and never overrides a deliberate choice.
    """
    s = storage.settings()
    admin = storage.admin_settings(s) if s else None
    try:
        value, _ = token.resolve(dict(os.environ), admin)
    except token.TokenUnavailable as exc:
        console.print(f"[red]✗[/] {exc}")
        raise typer.Exit(1) from None
    # print, not console.print: rich wraps at the terminal width, and a JWT
    # folded across three lines is a JWT that fails to authenticate.
    print(value)


@stack_app.command("status")
def cmd_stack_status() -> None:
    """What the stack is configured to be, and what is actually answering."""
    import urllib.error
    import urllib.request

    r = root()
    s = storage.settings()
    console.print(
        f"[bold]storage[/]  {'postgres ' + s.host + ':' + str(s.port) + '/' + s.db if s else 'sqlite (local files)'}"
    )
    if s is None:
        # This shell's configuration, not the container's. Saying so matters:
        # the stack can be serving happily off Postgres while the host that
        # asked reads "sqlite", and that is not a disagreement.
        console.print(
            f"  [dim]this shell only — the stack sets "
            f"{storage.ENV_HOST} for itself. Set it here too to "
            f"point host-side `dagster dev` at the same database.[/]"
        )
    if s:
        try:
            counts = storage.table_counts(s)
            for schema, n in sorted(counts.items()):
                mark = "[green]✓[/]" if schema in (s.schema, "public") else " "
                console.print(f"  {mark} schema {schema}: {n} table(s)")
            if counts.get(s.schema, 0) == 0:
                console.print(f"  [yellow]![/] schema {s.schema} is empty — Dagster has not migrated into it yet")
        except ImportError:
            console.print("  [yellow]![/] psycopg2 missing; cannot inspect")
        except Exception as exc:  # noqa: BLE001
            console.print(f"  [red]✗[/] {type(exc).__name__}: {exc}")

    conf = _stack_dir() / "nginx.conf"
    console.print(
        f"[bold]front door[/]  "
        f"{'rendered' if conf.exists() else '[yellow]not rendered[/]'}"
        f" — {conf.relative_to(r) if conf.exists() else 'pf stack render'}"
    )

    # Every probe goes through the front door, including the recce ones. Their
    # own ports are bound to loopback *inside* the container and are not
    # published, so probing them directly reports a connection error for a
    # server that is running perfectly — the cookie is how you address one.
    base = f"http://127.0.0.1:{frontdoor.LISTEN}"

    # The version that is *answering*, not the tag someone meant to build. An
    # upgrade that failed to take leaves a stack running the previous
    # distribution and reporting nothing wrong.
    try:
        with urllib.request.urlopen(  # noqa: S310
            f"{base}/api/v1/system/version", timeout=5
        ) as resp:
            v = json.load(resp)
        console.print(f"[bold]openmetadata[/]  {v.get('version', '?')}  [dim]{str(v.get('revision', ''))[:8]}[/]")
    except Exception:  # noqa: BLE001 - not answering is reported by the table
        console.print("[bold]openmetadata[/]  [dim]not answering[/]")

    # Whether `catalog_sync` can publish, which is the difference between a
    # green Dagster run and 75 rejected writes. Reports where the credential
    # came from and never what it is.
    try:
        _, source = token.resolve(dict(os.environ), storage.admin_settings(s) if s else None)
        console.print(f"[bold]catalogue auth[/]  [green]✓[/] resolved from the {source}")
    except token.TokenUnavailable as exc:
        console.print(f"[bold]catalogue auth[/]  [yellow]![/] {exc}")

    svcs = frontdoor.services(all_projects())
    t = Table("what", "url", "state")
    probes: list[tuple[str, str, str]] = [
        ("catalogue", f"{base}/api/v1/system/version", ""),
        ("dagster", f"{base}/dagster/server_info", ""),
        ("launcher", f"{base}/pf/", ""),
    ]
    probes += [(f"recce/{x.project}", f"{base}/api/health", x.project) for x in svcs]
    for name, url, project in probes:
        req = urllib.request.Request(url)  # noqa: S310
        if project:
            req.add_header("Cookie", f"pf_recce={project}")
        try:
            with urllib.request.urlopen(req, timeout=5) as resp:  # noqa: S310
                # The front door answers a stopped review server with the
                # explanatory page, not an error, so 200 alone is not "up".
                body = resp.read(400)
                state = "[dim]stopped[/]" if b"not running" in body else f"[green]{resp.status}[/]"
        except urllib.error.HTTPError as exc:
            # `^~ /api/` deliberately does not serve the explanatory HTML — a
            # JSON client should get a status, not a page — so a refused
            # upstream arrives here as 502, and for a review server that is the
            # normal resting state rather than a fault.
            state = "[dim]stopped[/]" if project and exc.code == 502 else f"[yellow]{exc.code}[/]"
        except Exception as exc:  # noqa: BLE001
            state = f"[red]{type(exc).__name__}[/]"
        t.add_row(name, url, state)
    console.print(t)


# ------------------------------------------------------------------ loops --
loop_app = typer.Typer(help="Loop engineering: scheduled, gated, budgeted agent work.")
app.add_typer(loop_app, name="loop")


def _loop_config_or_exit(fn, *args):
    """Run one `pf.loops.config` reader, or exit 1 with the yaml's mistake.

    A loops.yaml with a typo in it must stop the command, not fall back to the
    registry: the person who wrote `pii-audt:` believes the audit is waived.
    """
    try:
        return fn(root(), *args)
    except loop_config.LoopConfigError as exc:
        console.print(f"[red]{exc}[/]")
        raise typer.Exit(1) from None


def _spec_or_exit(loop: str, group: str = ""):
    """A loop's spec: as `group` configured it when a group is given, else as born."""
    specs = _loop_config_or_exit(loop_config.resolve, group) if group else all_specs()
    spec = specs.get(loop)
    if spec is None:
        console.print(f"[red]unknown loop '{loop}'[/]. Try: {', '.join(all_specs())}")
        raise typer.Exit(1)
    return spec


def _print_run(run, loop: str, group: str, project: str) -> None:
    colour = {
        "ok": "yellow",
        "noop": "green",
        "proposed": "cyan",
        "circuit_open": "red",
        "error": "red",
        "escalated": "red",
        "gate_blocked": "red",
        "paused": "yellow",
    }.get(run.outcome, "white")
    console.print(
        f"[{colour}]{run.outcome}[/] {loop} · {group}/{project} · {run.level} "
        f"· {run.duration_ms}ms · attempt {run.attempt}"
    )
    if run.message:
        console.print(f"  [dim]{run.message}[/]")
    for f in run.findings:
        console.print(f"  • {f}")
    for pr in run.proposals:
        where = pr.get("pr_url") or (f"branch {pr['branch']}" if pr.get("branch") else pr.get("path", ""))
        console.print(f"  [cyan]↗[/] proposal {pr['proposal_id']} [{pr['status']}] {where}")
        if pr.get("impact_severity"):
            console.print(f"     impact {pr['impact_severity']} ({pr['impact_total']}) · {pr.get('review', '')}")
        if pr.get("message"):
            console.print(f"     [dim]{pr['message']}[/]")
    if run.suppressed:
        console.print(f"  [dim]{len(run.suppressed)} finding(s) suppressed by memory[/]")
    if not run.findings and run.outcome == "noop":
        console.print("  [dim]nothing to report[/]")


@loop_app.command("list")
def cmd_loop_list(
    group: str = typer.Argument("", help="with a group: its loops.yaml applied"),
    project: str = typer.Argument("", help="with a project: the level each loop has earned"),
    group_opt: str = typer.Option("", "--group", help="the same as the group argument"),
) -> None:
    """Every loop, with its born and (if a project is given) earned autonomy.

    With a group, what that group actually runs: the registry with its
    `loops.yaml` applied, where each setting came from, and the loops it turned
    off with their reasons.
    """
    from pf.loops import levels

    group = group or group_opt
    r = root()
    if not group:
        t = Table("loop", "born", "earned", "cadence", "budget", "writes", "description")
        for s in all_specs().values():
            earned = levels.effective(r, s, project) if project else "—"
            t.add_row(
                s.name,
                s.autonomy,
                earned,
                s.cadence,
                f"{s.token_budget:,}" if s.token_budget else "—",
                "yes" if s.writes else "no",
                s.description,
            )
        console.print(t)
        console.print(
            "[dim]L1 report-only · L2 gated PRs · L3 unattended. A level is earned "
            "from the ledger (`pf loop ladder`), never declared.[/]"
        )
        return

    specs = _loop_config_or_exit(loop_config.resolve, group)
    overrides = _loop_config_or_exit(loop_config.overrides, group)
    off = _loop_config_or_exit(loop_config.disabled, group)
    t = Table(
        "loop",
        "born",
        "earned",
        "cadence",
        "budget",
        "writes",
        "source",
        "waivers",
        "description",
        title=f"loops · {group}",
    )
    for s in specs.values():
        o = overrides.get(s.name)
        earned = levels.effective(r, s, project) if project else "—"
        t.add_row(
            s.name,
            s.autonomy,
            earned,
            s.cadence,
            f"{s.token_budget:,}" if s.token_budget else "—",
            "yes" if s.writes else "no",
            "group" if o and o.touches_spec else "registry",
            str(len(o.waivers)) if o and o.waivers else "—",
            s.description,
        )
    console.print(t)
    for name, reason in off.items():
        console.print(f"  [dim]off[/] {name}: {reason}")
    console.print(
        f"[dim]Overrides live in groups/{group}/{loop_config.CONFIG_NAME}. "
        "They may lower autonomy or waive a finding; never raise. A level "
        "earned in the ledger is capped by what the group allows.[/]"
    )


@loop_app.command("run")
def cmd_loop_run(
    loop: str,
    group: str,
    project: str,
    dry_run: bool = typer.Option(False, "--dry-run"),
    notify: bool = typer.Option(False, "--notify", help="post the result to the group channel"),
) -> None:
    """Run one loop against one project, as the group configured it."""
    pdir(group, project)
    r = root()
    off = _loop_config_or_exit(loop_config.disabled, group)
    if loop in off:
        # An explicit request refused with a reason beats a silent no-op: the
        # person asked for this loop and needs to know the group turned it off.
        console.print(f"[red]{loop} is disabled for {group}[/]: {off[loop]}")
        raise typer.Exit(1)
    spec = _spec_or_exit(loop, group)
    body = all_bodies()[loop]
    run = run_loop(
        spec, lambda run: body(r, group, project, run), root=r, group=group, project=project, dry_run=dry_run
    )
    _print_run(run, loop, group, project)
    if notify and (run.findings or run.proposals or run.outcome in ("error", "circuit_open")):
        from pf.notify import notify as _notify
        from pf.notify import render_run

        ok, detail = _notify(r, group, render_run(run), channel="loops")
        console.print(f"  [{'green' if ok else 'yellow'}]notify[/] {detail}")


@loop_app.command("run-all")
def cmd_loop_run_all(group: str, project: str, notify: bool = typer.Option(False, "--notify")) -> None:
    """Run every loop the group has on, at its earned level, and refresh this
    project's section of STATE.md."""
    from pf.loops import levels

    pdir(group, project)
    r, findings, posted = root(), [], []
    bodies = all_bodies()
    specs = _loop_config_or_exit(loop_config.resolve, group)
    for name, spec in specs.items():
        run = run_loop(
            spec, lambda run, n=name: bodies[n](r, group, project, run), root=r, group=group, project=project
        )
        for f in run.findings:
            findings.append(f"[{name}] {f}")
        if run.outcome not in ("ok", "noop", "proposed"):
            # A latched breaker or a crashed body has no findings, and keyed on
            # findings alone it printed a green tick and left STATE.md clean:
            # the harvester sat tripped for five sweeps that way. It stays on
            # the spine until a human resets it.
            findings.append(f"[{name}] {run.outcome}: {run.message}")
            console.print(f"  [red]✗[/] {name}: {run.outcome} ({run.message})")
            continue
        for pr in run.proposals:
            findings.append(
                f"[{name}] proposal {pr['proposal_id']} {pr['status']}: "
                f"{pr.get('pr_url') or pr.get('branch') or pr.get('path')}"
            )
        mark = "[cyan]↗[/]" if run.proposals else "[yellow]•[/]" if run.findings else "[green]✓[/]"
        console.print(
            f"  {mark} {name} [{run.level}]: {len(run.findings)} finding(s)"
            + (f", {len(run.suppressed)} suppressed" if run.suppressed else "")
        )
        if run.message:
            # An ok run can still carry a note — over budget, or the model was
            # not asked because its key was refused. Say so where it ran.
            console.print(f"    [dim]{run.message}[/]")
        if run.findings or run.proposals:
            posted.append(run)
    # The watch list reads every loop, not this group's resolved set: it is one
    # slot per project, and a group that switched a loop off must not blank it.
    watch = [
        f"{s.name} at {levels.effective(r, s, project)}"
        for s in all_specs().values()
        if levels.effective(r, s, project) != "L1"
    ]
    p = update_state(r, findings, watch=watch, group=group, project=project, writer="loops")
    console.print(f"[green]✓[/] {p} updated ({len(findings)} open item(s))")
    if notify and posted:
        from pf.notify import notify as _notify
        from pf.notify import render_run

        text = "\n\n".join(render_run(x) for x in posted)
        ok, detail = _notify(r, group, text, channel="loops")
        console.print(f"  [{'green' if ok else 'yellow'}]notify[/] {detail}")


@loop_app.command("audit")
def cmd_loop_audit(
    group: str = typer.Option("", "--group", help="score one family instead of the fleet"),
    per_group: bool = typer.Option(False, "--per-group", help="a score for every family"),
) -> None:
    """Loop Readiness Score — is this repo safe to give a loop more autonomy?

    With `--group`, the score is that family's own. The fleet number answers
    "all projects, not any project", which is the right question for the
    platform and the wrong one for a tenant: the newest group drags it down and
    holds every mature family at report-only autonomy.
    """
    from pf import groups as groups_mod

    if per_group:
        gt = Table("group", "lifecycle", "score", "level", box=None, pad_edge=False)
        worst = 100
        for name in groups_mod.group_names(root()):
            gscore, _ = loop_audit(root(), name)
            worst = min(worst, gscore)
            try:
                life = groups_mod.load(root(), name).lifecycle
            except groups_mod.GroupError:
                life = "unmanaged"
            colour = "green" if gscore >= 80 else "yellow" if gscore >= 55 else "red"
            gt.add_row(
                name, _state(life), f"[{colour}]{gscore}/100[/]", recommended_level(gscore, root()).split(".")[0]
            )
        console.print(gt)
        raise typer.Exit(0 if worst >= 55 else 1)

    score, checks = loop_audit(root(), group)
    title = f"Loop Readiness — {group}" if group else "Loop Readiness"
    t = Table("check", "weight", "status", "detail", title=title)
    for c in checks:
        t.add_row(c.name, str(c.weight), "[green]PASS[/]" if c.passed else "[red]FAIL[/]", c.detail)
    console.print(t)

    rows = [r for r in project_readiness(root()) if not group or r.group == group]
    pt = Table("group/project", "hook", "graph", "card", "CLAUDE.md", "state", title="Per-project governance")
    tick = {True: "[green]✓[/]", False: "[red]✗[/]"}
    for r in rows:
        pt.add_row(
            f"{r.group}/{r.project}",
            tick[r.hook],
            tick[r.graph],
            tick[r.card],
            tick[r.claude_md],
            "[green]ready[/]" if r.ready else f"[red]missing: {', '.join(r.missing)}[/]",
        )
    console.print(pt)
    if any(not r.ready for r in rows):
        console.print(
            "[yellow]A project without a graph is ungoverned: its edits get a "
            "warning, never a blast radius. Run `pf kg build <group> <project>`.[/]"
        )
    colour = "green" if score >= 80 else "yellow" if score >= 55 else "red"
    console.print(f"[{colour}]Score: {score}/100[/] — {recommended_level(score, root())}")
    raise typer.Exit(0 if score >= 55 else 1)


@loop_app.command("status")
def cmd_loop_status(limit: int = 15, group: str = typer.Option("", "--group", help="one family's history")) -> None:
    """Recent loop runs. Every group's, or one family's with --group."""
    from pf.loops.runner import all_entries

    entries = (Ledger(root(), group).read() if group else all_entries(root()))[-limit:]
    if not entries:
        console.print("[yellow]no runs yet[/]")
        return
    t = Table("when", "group", "loop", "project", "level", "outcome", "findings", "proposals", "ms")
    for e in entries:
        t.add_row(
            e["started_at"][:19],
            e.get("group", "-"),
            e["loop"],
            e["project"],
            e.get("level", ""),
            e["outcome"],
            str(len(e.get("findings") or [])),
            str(len(e.get("proposals") or [])),
            str(e.get("duration_ms", 0)),
        )
    console.print(t)


@loop_app.command("sync")
def cmd_loop_sync(
    max_age_days: int = typer.Option(7, "--max-age-days", help="how old STATE.md may be before it is stale"),
    strict: bool = typer.Option(False, "--strict", help="fail on warnings too, not only on drift"),
    as_json: bool = typer.Option(False, "--json", help="the report as JSON"),
) -> None:
    """Drift between the loop registry and LOOP.md, loop-budget.md and STATE.md.

    Exits 1 when a document restates a loop differently from the code. A stale
    or orphaned STATE.md is a warning, and fails only with `--strict`: it says
    the loops stopped running, not that a document is wrong.
    """
    from pf.loops import sync as loop_sync

    report = loop_sync.check(root(), max_age_days=max_age_days)
    if as_json:
        typer.echo(json.dumps(report.to_dict(), indent=2))
        raise typer.Exit(0 if report.ok(strict) else 1)
    for issue in report.issues:
        colour = "red" if issue.severity == "error" else "yellow"
        console.print(f"[{colour}]{issue.severity}[/] {issue.line()}")
    for row in report.unverified:
        console.print(f"[dim]not checked: {row}[/]")
    if not report.issues:
        console.print("[green]✓[/] LOOP.md, loop-budget.md and STATE.md agree with the registry")
    raise typer.Exit(0 if report.ok(strict) else 1)


@loop_app.command("cost")
def cmd_loop_cost(
    group: str = typer.Option("", "--group", help="one family, loop by loop"),
    events_per_day: float = typer.Option(1.0, "--events-per-day", help="runs/day assumed for an event-driven loop"),
    input_share: float = typer.Option(0.8, "--input-share", min=0.0, max=1.0, help="input share of a run's tokens"),
    days: int = typer.Option(7, "--days", min=1, help="ledger window for actual spend"),
    check: bool = typer.Option(False, "--check", help="exit 1 when a running family cannot afford its schedule"),
    as_json: bool = typer.Option(False, "--json", help="the estimate as JSON"),
) -> None:
    """What each family's loops can spend in a day, against its budget.

    A ceiling, not a forecast: every scheduled run spends its whole budget,
    priced at the routed model. Above the family's `budget.daily_tokens` the
    circuit breaker opens on spend part-way through the day, and the loops
    scheduled after that are refused.
    """
    from pf.loops import cost as loop_cost

    try:
        costs = loop_cost.estimate(root(), group=group, events_per_day=events_per_day,
                                   input_share=input_share, window_days=days)
    except loop_config.LoopConfigError as exc:
        console.print(f"[red]{exc}[/]")
        raise typer.Exit(1) from None
    failing = [c for c in costs if c.runs_loops and c.over_budget]
    if as_json:
        typer.echo(json.dumps([c.to_dict() for c in costs], indent=2))
        raise typer.Exit(1 if check and failing else 0)

    def verdict(c) -> str:
        if not c.over_budget:
            return "[green]fits[/]"
        when = f"breaker opens ~{c.hours_until_breaker:.1f}h into the day"
        return f"[red]{when}[/]" if c.runs_loops else f"[yellow]{when}, once active[/]"

    if group:
        c = costs[0]
        t = Table("loop", "model", "cadence", "runs/day", "×", "budget/run", "ceiling/day", "$/day",
                  f"actual/day ({days}d)", title=f"loop cost · {group}")
        for lc in c.loops:
            if not lc.token_budget:
                continue
            t.add_row(lc.loop, lc.model.removeprefix("claude-"), lc.cadence,
                      f"{lc.runs_per_day:g}" + (" (assumed)" if lc.assumed else ""), str(lc.units),
                      f"{lc.token_budget:,}", f"{lc.tokens_per_day:,}", f"{lc.usd_per_day:.2f}",
                      f"{lc.actual_tokens_per_day:,.0f}")
        console.print(t)
        free = [lc.loop for lc in c.loops if not lc.token_budget]
        if free:
            console.print(f"[dim]{len(free)} loop(s) call no model: {', '.join(free)}[/]")
        console.print(f"{c.tokens_per_day:,} tokens/day ceiling vs a {c.daily_budget:,} budget "
                      f"(${c.usd_per_day:.2f}/day) — {verdict(c)}")
    else:
        t = Table("group", "lifecycle", "projects", "ceiling/day", "budget", "$/day", "$/30d",
                  f"actual/day ({days}d)", "verdict", title="loop cost")
        for c in costs:
            t.add_row(c.group, _state(c.lifecycle), str(c.projects), f"{c.tokens_per_day:,}",
                      f"{c.daily_budget:,}" if c.daily_budget else "none", f"{c.usd_per_day:.2f}",
                      f"{c.usd_per_day * 30:.2f}", f"{c.actual_tokens_per_day:,.0f}", verdict(c))
        console.print(t)
    console.print(f"[dim]Assumes {input_share:.0%} input tokens, uncached, and "
                  f"{events_per_day:g} run/day per project for an event-driven loop. Raise a family's "
                  "`budget.daily_tokens` in group.yaml, or slow a loop in its loops.yaml.[/]")
    raise typer.Exit(1 if check and failing else 0)


@loop_app.command("metrics")
def cmd_loop_metrics(
    group: str = typer.Option("", "--group", help="one family's ledger"),
    project: str = typer.Option("", "--project", help="one project's runs"),
    days: int = typer.Option(30, "--days", min=1, help="how far back to read"),
    as_json: bool = typer.Option(False, "--json", help="the metrics as JSON"),
) -> None:
    """What each loop did for what it cost: runs, failures, findings,
    proposals a person accepted or reverted, tokens, and tokens per accepted
    proposal. Read from the ledger; dollars are estimated at the routed model."""
    from pf.loops import metrics as loop_metrics

    found = loop_metrics.collect(root(), group=group, project=project, days=days)
    if as_json:
        typer.echo(json.dumps({n: m.to_dict() for n, m in found.items()}, indent=2))
        return
    if not found:
        console.print(f"[yellow]no ledger rows in the last {days} days[/]")
        return

    def num(v: float | None, fmt: str = ",.0f") -> str:
        return "—" if v is None else format(v, fmt)

    scope = "/".join(x for x in (group, project) if x) or "every family"
    t = Table("loop", "runs", "ran ok", "failed", "refused", "paused", "findings", "proposals ✓ ↺", "tokens",
              "tok/accepted", "$ (est.)", "last run", title=f"loop metrics · {scope} · {days}d")
    for m in found.values():
        t.add_row(m.loop, str(m.executions), num(m.success_rate, ".0%"), str(m.failed), str(m.refused),
                  str(m.paused), str(m.findings), f"{m.proposals} {m.accepted} {m.reverted}", f"{m.tokens:,}",
                  num(m.tokens_per_accepted), f"{m.usd:.2f}", m.last_run[:10] or "—")
    console.print(t)
    paused = sum(m.paused for m in found.values())
    if paused and not any(m.executions for m in found.values()):
        console.print("[yellow]Every row is `paused`: no family in scope is active, so no loop body has "
                      "run. `pf group` shows lifecycles.[/]")
    console.print("[dim]`refused` is the breaker; `paused` is a family that is not active; neither ran the "
                  "body. Proposals are queued, then accepted ✓ and reverted ↺ by a person. tok/accepted "
                  "is the return: spend per proposal a person accepted.[/]")


@loop_app.command("reset")
def cmd_loop_reset(
    loop: str, group: str, project: str, note: str = typer.Option("", help="why it is safe to resume")
) -> None:
    """Clear a latched circuit breaker after resolving the underlying finding."""
    _spec_or_exit(loop)
    pdir(group, project)
    ledger = Ledger(root(), group)
    fails = ledger.consecutive_failures(loop, project)
    if not fails:
        console.print(f"[green]✓[/] {loop} · {group}/{project} is not tripped")
        return
    ledger.reset(loop, group, project, note)
    console.print(f"[green]✓[/] {loop} · {group}/{project} reset ({fails} failure(s) cleared)")


# ------------------------------------------------------------- ladder ----
@loop_app.command("ladder")
def cmd_loop_ladder(group: str, project: str, loop: str = typer.Argument("", help="one loop, or every loop")) -> None:
    """What each loop has earned, and what still blocks the next rung."""
    from pf.loops import levels

    r = root()
    pdir(group, project)
    specs = {loop: _spec_or_exit(loop)} if loop else all_specs()
    t = Table("loop", "level", "next", "clean runs", "reverts", "evals", "blockers")
    for s in specs.values():
        ev = levels.eligibility(r, s, project)
        evals = "—" if ev.evals_ok is None else ("pass" if ev.evals_ok else "FAIL")
        if ev.evals_pass_rate is not None:
            evals += f" {ev.evals_pass_rate:.2f}"
        state = (
            "[green]eligible[/]" if ev.eligible else ("[dim]top[/]" if ev.target is None else "\n".join(ev.blockers))
        )
        t.add_row(
            s.name,
            ev.current,
            ev.target or "—",
            f"{ev.clean_runs}/{ev.window_days}d" if ev.target else "—",
            str(ev.reverts),
            evals,
            state,
        )
    console.print(t)
    console.print(
        "[dim]Promotion needs a human: `pf loop promote <loop> <group> <project>`. "
        "Demotion is automatic on `pf loop revert`.[/]"
    )


@loop_app.command("promote")
def cmd_loop_promote(
    loop: str,
    group: str,
    project: str,
    force: bool = typer.Option(False, "--force", help="promote without the evidence (recorded as forced)"),
    actor: str = typer.Option("", help="who is approving; defaults to git user"),
) -> None:
    """Move a loop one rung up, on the ledger's evidence."""
    from pf.loops import levels

    spec = _spec_or_exit(loop)
    pdir(group, project)
    who = actor or _git_user()
    ev, rec = levels.promote(root(), spec, project, actor=who, force=force)
    if ev.target is None:
        console.print(f"[green]✓[/] {loop} is already at the top rung ({ev.current})")
        return
    if rec is None:
        from pf import trace

        trace.decision(
            root(),
            f"promote-refused:{loop}",
            group=group,
            project=project,
            loop=loop,
            target=ev.target,
            actor=who,
            blockers=ev.blockers,
        )
        console.print(f"[red]✗[/] {loop} · {group}/{project} is not eligible for {ev.target}:")
        for b in ev.blockers:
            console.print(f"    • {b}")
        console.print("[dim]--force records a promotion without the evidence; the ledger will say who did it.[/]")
        raise typer.Exit(1)
    console.print(f"[green]✓[/] {loop} · {group}/{project}: {ev.current} → {rec['level']} by {who} ({rec['reason']})")


@loop_app.command("demote")
def cmd_loop_demote(
    loop: str, group: str, project: str, reason: str = typer.Option(..., help="why"), actor: str = typer.Option("")
) -> None:
    """Move a loop one rung down. Never below L1."""
    from pf.loops import levels

    spec = _spec_or_exit(loop)
    rec = levels.demote(root(), spec, project, actor=actor or _git_user(), reason=reason)
    if rec is None:
        console.print(f"[green]✓[/] {loop} is already L1")
        return
    console.print(f"[yellow]↓[/] {loop} · {group}/{project} → {rec['level']}")


@loop_app.command("revert")
def cmd_loop_revert(
    loop: str,
    group: str,
    project: str,
    note: str = typer.Option(..., help="what was wrong with the patch"),
    proposal: str = typer.Option("", help="proposal id, if known"),
    actor: str = typer.Option(""),
) -> None:
    """Record that a human reverted something this loop wrote. Demotes it."""
    from pf.loops import actions, levels

    spec = _spec_or_exit(loop)
    who = actor or _git_user()
    run, rec = levels.record_revert(root(), spec, group, project, actor=who, note=note)
    if proposal:
        actions.mark(root(), proposal, "reverted", actor=who, note=note)
    console.print(f"[red]↺[/] revert recorded for {loop} · {group}/{project} ({run.run_id})")
    if rec:
        console.print(f"[yellow]↓[/] demoted to {rec['level']} — it earns the level back from zero")
    else:
        console.print("[dim]already L1; the revert is on the ledger[/]")


def _git_user() -> str:
    proc = subprocess.run(["git", "config", "user.name"], capture_output=True, text=True)
    return proc.stdout.strip() or os.environ.get("USER") or os.environ.get("USERNAME") or "unknown"


# ---------------------------------------------------------- proposals ----
proposals_app = typer.Typer(help="What loops proposed, and what people decided.")
loop_app.add_typer(proposals_app, name="proposals")


@proposals_app.command("list")
def cmd_proposals_list(limit: int = 20) -> None:
    from pf.loops import actions

    rows = actions.load_all(root())[-limit:]
    if not rows:
        console.print("[dim]no proposals yet[/]")
        return
    t = Table("id", "loop", "level", "status", "resolution", "impact", "where", "title")
    for d in rows:
        p, o, res = d["proposal"], d["outcome"], d.get("resolution") or {}
        t.add_row(
            p["id"],
            p["loop"],
            o["level"],
            o["status"],
            res.get("status", "—"),
            f"{o.get('impact_severity') or '—'}",
            o.get("pr_url") or o.get("branch") or "",
            p["title"][:50],
        )
    console.print(t)


@proposals_app.command("accept")
def cmd_proposals_accept(proposal: str, note: str = typer.Option(""), actor: str = typer.Option("")) -> None:
    """A human merged or applied it. Counts toward promotion."""
    import uuid

    from pf.loops import actions
    from pf.loops.runner import LoopRun, _now

    r = root()
    rows = {d["proposal"]["id"]: d for d in actions.load_all(r)}
    if proposal not in rows:
        console.print(f"[red]unknown proposal {proposal}[/]")
        raise typer.Exit(1)
    d = rows[proposal]
    who = actor or _git_user()
    actions.mark(r, proposal, "accepted", actor=who, note=note)
    # The ledger is what promotion reads, so acceptance goes there too.
    g, pj = _owner_of(d)
    Ledger(r, g).append(
        LoopRun(
            run_id=str(uuid.uuid4())[:8],
            loop=d["proposal"]["loop"],
            group=g,
            project=pj,
            started_at=_now(),
            outcome="accepted",
            message=f"proposal {proposal} accepted by {who}",
        )
    )
    console.print(f"[green]✓[/] {proposal} accepted")


@proposals_app.command("reject")
def cmd_proposals_reject(
    proposal: str, note: str = typer.Option(..., help="why"), actor: str = typer.Option("")
) -> None:
    from pf.loops import actions

    if not actions.mark(root(), proposal, "rejected", actor=actor or _git_user(), note=note):
        console.print(f"[red]unknown proposal {proposal}[/]")
        raise typer.Exit(1)
    console.print(
        f"[yellow]✗[/] {proposal} rejected — if the loop wrote a branch, `pf loop revert` is the stronger signal"
    )


def _owner_of(doc: dict) -> tuple[str, str]:
    for g in doc["outcome"].get("gate") or []:
        parts = g["path"].replace("\\", "/").split("/")
        if len(parts) > 3 and parts[0] == "groups" and parts[2] == "projects":
            return parts[1], parts[3]
    return "", ""


# ------------------------------------------------------------- memory ----
memory_app = typer.Typer(help="What a project has decided about its own findings.")
loop_app.add_typer(memory_app, name="memory")


@memory_app.command("add")
def cmd_memory_add(
    group: str,
    project: str,
    pattern: str,
    note: str = typer.Option(..., help="why — required"),
    loop: str = typer.Option("*", help="loop name, or * for all"),
    annotate: bool = typer.Option(False, "--annotate", help="keep the finding, append the note"),
    expires: str = typer.Option("", help="ISO date; suppressions should have one"),
    actor: str = typer.Option(""),
) -> None:
    """Suppress (or annotate) findings matching a pattern. Reviewed like any decision."""
    from pf.loops import memory

    if loop != "*":
        _spec_or_exit(loop)
    e = memory.remember(
        pdir(group, project),
        loop=loop,
        pattern=pattern,
        note=note,
        verb="annotate" if annotate else "suppress",
        actor=actor or _git_user(),
        expires=expires,
    )
    console.print(
        f"[green]✓[/] {e.id} {e.verb} `{e.pattern}` for {e.loop}"
        + (f" until {e.expires}" if e.expires else " [yellow](no expiry)[/]")
    )


@memory_app.command("list")
def cmd_memory_list(group: str, project: str) -> None:
    from pf.loops import memory

    entries = memory.load(pdir(group, project))
    if not entries:
        console.print("[dim]no memory yet — `pf loop memory add`[/]")
        return
    t = Table("id", "loop", "verb", "pattern", "hits", "expires", "note")
    for e in entries:
        t.add_row(e.id, e.loop, e.verb, e.pattern, str(e.hits), e.expires or "[yellow]never[/]", e.note)
    console.print(t)


@memory_app.command("forget")
def cmd_memory_forget(group: str, project: str, entry: str) -> None:
    from pf.loops import memory

    if memory.forget(pdir(group, project), entry):
        console.print(f"[green]✓[/] {entry} removed")
    else:
        console.print(f"[red]no entry {entry}[/]")
        raise typer.Exit(1)


@memory_app.command("audit")
def cmd_memory_audit(group: str, project: str) -> None:
    """Entries a person should look at: expired, never-hit, open-ended."""
    from pf.loops import memory

    issues = memory.audit(pdir(group, project))
    for i in issues:
        console.print(f"  [yellow]![/] {i}")
    if not issues:
        console.print("[green]✓[/] memory is tidy")


@app.command("install-hook")
def cmd_install_hook(
    force: bool = typer.Option(False, "--force", help="replace a hook that is not ours"),
) -> None:
    """Install the gate's hooks, so gate.yaml is enforced before a commit lands.

    Two of them. `pre-commit` judges the staged set — the denylist, the evidence
    and harness pairs, `maxFiles`, impact analysis. `pre-push` re-measures every
    commit on its way out, which is the only local answer to `git commit
    --no-verify` and to a clone that was never gated at all.

    Neither is the last word: `agent-context.yml` re-applies the same file cap
    to a pull request's commits, because `git push --no-verify` skips this half
    as easily as `--no-verify` skips the other.
    """
    from pf.loops.gate import hook_status, install_hooks

    failed = False
    for hook, _, detail in install_hooks(root(), force=force):
        state, _ = hook_status(root(), hook)
        if state == "ok":
            console.print(f"[green]✓[/] {hook}  {detail}")
            continue
        console.print(f"[red]✗[/] {hook}  {detail}")
        failed = True
    if failed:
        raise typer.Exit(1)


def _report_commit_cap(r: Path, shown: str, spec: list[str]) -> None:
    """Print the per-commit verdicts for a range, and exit 1 if any denies.

    Exits rather than returning a flag: a range that cannot be resolved must
    fail loudly. An unfetched base or a shallow clone selects no commits, which
    is indistinguishable from a branch where every commit is within the cap —
    the one answer this check must never give by accident.
    """
    from pf.loops.gate import GitError, check_commits

    try:
        results = check_commits(r, spec)
    except GitError as exc:
        console.print(f"[red]✗[/] {exc}")
        raise typer.Exit(1) from exc

    for x in results:
        tag = "[red]DENY[/]" if x.blocked else "[yellow]WARN[/]"
        console.print(f"{tag} {x.path}  [{x.rule}]  {x.message}")
    if any(x.blocked for x in results):
        raise typer.Exit(1)
    # "within the cap" would contradict a WARN printed two lines above it: an
    # exempt commit is over the cap and passing, and the line has to say so.
    console.print(f"[green]✓[/] no commit in {shown} exceeds the file cap without a reason")


@app.command()
def gate(
    paths: str | None = typer.Option(None, help="comma-separated paths"),
    added: str | None = typer.Option(
        None,
        "--added",
        help="comma-separated subset of --paths that are new files; the rest count as modified. "
        "Omitted means unknown, and unknown is judged as new.",
    ),
    commits: str | None = typer.Option(
        None,
        "--commits",
        help="a git rev-list range, e.g. 'origin/main..HEAD'. Re-applies maxFiles to each commit "
        "it selects, merges excluded. Used by the pre-push hook and by CI.",
    ),
) -> None:
    """Enforce gate.yaml over a set of paths, or over a range of commits.

    `--paths` is one run's staged set, which is what the pre-commit hook asks
    about. `--commits` is the same `maxFiles` cap re-applied to each commit a
    rev-list range selects, which is what the pre-push hook and CI ask about —
    the cap has always been per-run, and until both of those existed, skipping
    the hook skipped the cap with no record that it had been skipped.
    """
    import shlex

    from pf.kg.impact import impact_of_many

    r = root()
    if commits:
        _report_commit_cap(r, commits, shlex.split(commits))
        if paths is None:
            return
    if paths is None:
        console.print("[red]✗[/] pass --paths, --commits, or both")
        raise typer.Exit(2)
    plist = [p.strip() for p in paths.split(",") if p.strip()]
    alist = None if added is None else [p.strip() for p in added.split(",") if p.strip()]
    results = check_paths(plist, r, in_project=False, added=alist)
    blocked = [x for x in results if x.blocked]
    warned = [x for x in results if x.verdict == "warn"]

    for x in blocked:
        console.print(f"[red]DENY[/] {x.path}  [{x.rule}]  {x.message}")
    # Evidence warnings are for platform paths, which have no project and so no
    # blast radius to fold them into below; print them, or a warning is silent.
    for x in warned:
        if x.rule.startswith("tests_required"):
            console.print(f"[yellow]WARN[/] {x.path}  [{x.rule}]  {x.message}")

    by_project: dict[tuple[str, str, Path], list[str]] = {}
    for x in warned:
        proj = project_for(x.path, r)
        if proj:
            by_project.setdefault(proj, []).extend(nodes_for(x.path))
    for (g, p, d), nodes in by_project.items():
        gp = d / "kg" / "graph.duckdb"
        if not gp.exists() or not nodes:
            continue
        rep = impact_of_many(gp, sorted(set(nodes)))
        if rep.total:
            console.print(f"[yellow]IMPACT[/] {g}/{p}")
            for line in rep.render().splitlines():
                console.print(f"  {line}")
            if rep.severity == "breaking":
                blocked.append(GateResult("deny", "impact:breaking", f"{g}/{p}", f"{rep.total} downstream object(s)"))

    # The other half of the gate: a change to what the agent *is* must pass
    # the contract evals, the same way a change to a model must pass impact.
    from pf.evals import gate as eval_gate

    surface = eval_gate.touches_agent_surface(plist)
    if surface:
        rep = eval_gate.run_gate(r, "", "", changed=plist)
        failed = [c["name"] for c in rep.contract if c["outcome"] == "fail"]
        if failed:
            console.print(
                f"[red]EVALS[/] agent surface changed ({len(surface)} file(s)); "
                f"contract checks failing: {', '.join(failed)}"
            )
            blocked.append(GateResult("deny", "evals:contract", ", ".join(surface[:3]), "contract evals fail"))
        else:
            console.print(f"[green]✓[/] evals: contract passed for {len(surface)} agent-surface file(s)")
        if rep.live_required:
            console.print(
                "[yellow]EVALS[/] prompt/skill changed — run `pf evals-gate <group> <project> --live` before merging"
            )

    if blocked:
        console.print("\n[red]blocked[/] — resolve, or commit with --no-verify and say why in the message")
        raise typer.Exit(1)
    console.print(f"[green]✓[/] gate passed ({len(plist)} path(s))")


@app.command("evals-gate")
def cmd_evals_gate(
    group: str = typer.Argument(""),
    project: str = typer.Argument(""),
    live: bool = typer.Option(False, "--live", help="grade against the real models"),
    samples: int = typer.Option(1),
    base: str = typer.Option("", help="git ref to diff against"),
    force: bool = typer.Option(False, "--force", help="run even if no agent-surface file changed"),
) -> None:
    """Evals as a merge gate: required when the diff changes the agent.

    Records whatever ran to data/evals/latest.json — the same file
    `pf loop promote` reads, so a loop cannot climb on evidence a merge
    would have refused.
    """
    from pf import pr as pr_mod
    from pf.evals import gate as eval_gate

    r = root()
    changed = pr_mod.changed_files(r, base=base)
    rep = eval_gate.run_gate(r, group, project, changed=changed, live=live, samples=samples, force=force)
    if not rep.required and not force:
        console.print(f"[green]✓[/] no agent-surface file in {len(changed)} changed — evals not required")
        return
    console.print(f"[bold]agent surface[/] {len(rep.surface)} file(s)")
    for f in rep.surface[:10]:
        console.print(f"  {f}" + ("  [yellow](live)[/]" if f in rep.live_required else ""))
    for c in rep.contract:
        mark = {"pass": "[green]✓[/]", "warn": "[yellow]![/]", "fail": "[red]✗[/]"}[c["outcome"]]
        console.print(f"  {mark} {c['name']:<44} [dim]{c['detail']}[/]")
    if rep.live_ran:
        colour = "green" if rep.live_ok else "red"
        console.print(
            f"[{colour}]live[/] {rep.live_cases} case(s) · pass rate "
            f"{rep.live_pass_rate:.2f} · {rep.live_tokens:,} tokens"
        )
    if rep.message:
        console.print(f"[yellow]![/] {rep.message}")
    console.print(f"[dim]recorded → {eval_gate.latest_path(r)}[/]")
    raise typer.Exit(0 if rep.ok else 1)


# ------------------------------------------------------------------ logs --
logs_app = typer.Typer(help="Trace logs: what every agent understood, asked, called and got.")
app.add_typer(logs_app, name="logs")


@logs_app.command("list")
def cmd_logs_list(
    group: str = typer.Argument(""),
    project: str = typer.Argument(""),
    kind: str = typer.Option("", help="command | loop | ask | proposal"),
    limit: int = 30,
) -> None:
    """Recent runs, newest last. `pf logs show <run>` for one."""
    from pf import trace

    rows = trace.index(root(), limit=limit, group=group, project=project, kind=kind)
    if not rows:
        console.print(f"[dim]no traces yet in {trace.trace_dir(root())}[/]")
        return
    t = Table("when", "run", "kind", "name", "group/project", "outcome", "events")
    for r in rows:
        t.add_row(
            r["ts"][:19],
            r["run"],
            r["kind"],
            r["name"][:40],
            f"{r.get('group', '')}/{r.get('project', '')}",
            r["outcome"],
            str(r["events"]),
        )
    console.print(t)
    console.print(f"[dim]{trace.trace_dir(root())}[/]")


@logs_app.command("show")
def cmd_logs_show(run: str, raw: bool = typer.Option(False, "--raw", help="JSONL, not a transcript")) -> None:
    """One run as a readable transcript: intent, understanding, requests, tools, steps."""
    from rich.markup import escape

    from pf import trace

    events = trace.read(root(), run)
    if not events:
        console.print(f"[red]no trace for run {run}[/]")
        raise typer.Exit(1)
    if raw:
        for e in events:
            console.print_json(json.dumps(e))
        return
    console.print(escape(trace.render(events)))


@logs_app.command("tail")
def cmd_logs_tail(n: int = 1) -> None:
    """The last n runs, rendered."""
    from rich.markup import escape

    from pf import trace

    for r in trace.index(root(), limit=n):
        console.print(f"[bold]{r['run']}[/] {r['kind']} {r['name']}")
        console.print(escape(trace.render(trace.read(root(), r["run"]))))
        console.print()


# ------------------------------------------------------------------- ask --
@app.command()
def ask(
    group: str,
    project: str,
    question: str,
    direct: bool = typer.Option(False, "--direct", help="no model: `<metric> [by <dim>]`"),
    notify: bool = typer.Option(False, "--notify", help="post the answer to the group channel"),
    as_json: bool = typer.Option(False, "--json"),
) -> None:
    """A business question, answered from governed metrics only. No SQL."""
    from pf.agents.ask import ask as _ask
    from pf.agents.base import NoCredentials

    pdir(group, project)
    try:
        res = _ask(root(), group, project, question, direct=direct)
    except NoCredentials as exc:
        console.print(f"[red]✗[/] {exc}")
        raise typer.Exit(1) from exc
    if as_json:
        console.print_json(json.dumps(res.to_dict()))
    else:
        from rich.markup import escape

        console.print(escape(res.render()))
        if res.path == "live":
            console.print(f"[dim]{res.turns} turn(s) · {res.tokens:,} tokens[/]")
    if notify:
        from pf.notify import notify as _notify
        from pf.notify import render_answer

        ok, detail = _notify(root(), group, render_answer(res, group, project), channel="ask")
        console.print(f"[{'green' if ok else 'yellow'}]notify[/] {detail}")


# ------------------------------------------------------- semantic layer --
sem_app = typer.Typer(help="Ontology, topology and their projections.")
app.add_typer(sem_app, name="semantic")


@sem_app.command("scan")
def cmd_onto_scan(
    group: str,
    project: str,
    schema: str = typer.Option("", help="warehouse schema (default: the dlt dataset)"),
    source: str = typer.Option("", help="label for the proposal"),
) -> None:
    """Scan what a source actually landed and induce an ontology proposal."""
    from pf.ontology import induct, proposal
    from pf.ontology.model import load_group_ontology

    d = pdir(group, project)
    wh = d / "data" / f"{project.replace('-', '_')}.duckdb"
    if not wh.exists():
        console.print(f"[red]no warehouse at {wh}[/] — run `pf seed {group} {project}` first")
        raise typer.Exit(1)

    schemas = [schema] if schema else _dlt_schemas(wh)
    if not schemas:
        console.print("[yellow]no source schemas found[/]")
        raise typer.Exit(1)

    tables = []
    for s in schemas:
        tables.extend(induct.scan(wh, s))
    if not tables:
        console.print("[yellow]nothing to scan[/]")
        raise typer.Exit(1)

    onto = load_group_ontology(root(), group)
    axioms = induct.induce(tables, set(onto.classes))
    p = proposal.create(root(), group, project, source or schemas[0], axioms)

    t = Table("kind", "proposed", "pre-accepted")
    for kind in ("class", "identity", "property", "relation"):
        total = sum(1 for a in p.axioms if a["kind"] == kind)
        acc = sum(1 for a in p.axioms if a["kind"] == kind and a["accept"])
        t.add_row(kind, str(total), str(acc))
    console.print(t)
    console.print(f"[green]✓[/] proposal [bold]{p.pid}[/] ({len(tables)} table(s) scanned across {', '.join(schemas)})")
    console.print(f"  [dim]{proposal.path_for(root(), group, p.pid)}[/]")
    console.print("  Nothing is in effect yet. Review, edit, then approve:")
    console.print(f"    [cyan]pf semantic review {group} {p.pid}[/]")
    console.print(f"    [cyan]pf semantic approve {group} {p.pid}[/]")


def _dlt_schemas(warehouse: Path) -> list[str]:
    """Schemas that look like dlt datasets, not dbt output."""
    import duckdb

    con = duckdb.connect(str(warehouse), read_only=True)
    try:
        rows = con.execute(
            "SELECT DISTINCT table_schema FROM information_schema.tables "
            "WHERE table_schema NOT IN ('information_schema','pg_catalog','main') "
            "AND table_schema NOT LIKE 'main_%' "
            # dlt writes a parallel <dataset>_staging schema during merge loads.
            # Scanning it duplicates every class with an identical, meaningless twin.
            "AND table_schema NOT LIKE '%_staging' ORDER BY 1"
        ).fetchall()
    finally:
        con.close()
    return [r[0] for r in rows]


@sem_app.command("proposals")
def cmd_onto_proposals(group: str) -> None:
    """Every ontology proposal for a group."""
    from pf.ontology import proposal

    items = proposal.listing(root(), group)
    if not items:
        console.print("[yellow]none[/] — run `pf semantic scan <group> <project>`")
        return
    t = Table("id", "status", "source", "axioms", "accepted", "approved by")
    for p in items:
        t.add_row(p.pid, p.status, p.source, str(len(p.axioms)), str(len(p.accepted)), p.approved_by or "—")
    console.print(t)


@sem_app.command("review")
def cmd_onto_review(
    group: str, pid: str, show: str = typer.Option("accepted", help="accepted | all | rejected")
) -> None:
    """What a proposal would change, and what it unlocks."""
    from pf.ontology import proposal

    p = proposal.read(root(), group, pid)
    d = proposal.diff_against(root(), group, p)

    console.print(f"[bold]{p.pid}[/]  status={p.status}  source={p.source}  {len(p.accepted)}/{len(p.axioms)} accepted")
    console.print()
    for label, items in (
        ("new classes", d["new_classes"]),
        ("reused existing classes", d["reused_classes"]),
        ("new properties", d["new_properties"]),
        ("new relations", d["new_relations"]),
    ):
        if items:
            console.print(f"  [bold]{label}[/] ({len(items)})")
            for i in items[:12]:
                console.print(f"    • {i}")
            if len(items) > 12:
                console.print(f"    … {len(items) - 12} more")
    console.print()

    rows = (
        p.accepted
        if show == "accepted"
        else (p.axioms if show == "all" else [a for a in p.axioms if not a.get("accept")])
    )
    t = Table("✓", "kind", "subject", "conf", "evidence", "rationale")
    for a in rows[:40]:
        t.add_row(
            "✓" if a.get("accept") else "·",
            a["kind"],
            a["subject"],
            a.get("confidence", ""),
            (a.get("evidence") or "")[:44],
            (a.get("rationale") or "")[:60],
        )
    console.print(t)
    if len(rows) > 40:
        console.print(f"  [dim]… {len(rows) - 40} more — read the YAML[/]")
    console.print(f"\n  Edit: [cyan]{proposal.path_for(root(), group, pid)}[/]")
    console.print(f"  Then: [cyan]pf semantic approve {group} {pid}[/]")


@sem_app.command("approve")
def cmd_onto_approve(
    group: str,
    pid: str,
    by: str = typer.Option("", help="steward name for the audit trail"),
    yes: bool = typer.Option(False, "--yes", help="skip confirmation"),
) -> None:
    """Merge accepted axioms into the group extension, then rebuild everything."""
    from pf.ontology import proposal

    p = proposal.read(root(), group, pid)
    d = proposal.diff_against(root(), group, p)
    console.print(
        f"About to add: {len(d['new_classes'])} class(es), "
        f"{len(d['new_properties'])} property(ies), "
        f"{len(d['new_relations'])} relation(s) to "
        f"[bold]groups/{group}/ontology/extension.yaml[/]"
    )
    if not yes and not typer.confirm("Approve?"):
        console.print("[yellow]not approved[/]")
        raise typer.Exit(1)

    try:
        p, ext_path, applied = proposal.approve(root(), group, pid, by=by)
    except ValueError as exc:
        console.print(f"[red]{exc}[/]")
        raise typer.Exit(1)

    console.print(f"[green]✓[/] approved by {p.approved_by} at {p.approved_at}")
    console.print(f"  {ext_path}: " + ", ".join(f"{v} {k}" for k, v in applied.items() if v))

    # An approved term that has not reached the graph is not yet usable by dbt,
    # Wren, the BI layer or an agent. Propagation is part of approval.
    for g, proj, _ in all_projects():
        if g == group:
            console.print(f"  [dim]propagating → {g}/{proj}[/]")
            _print_bootstrap(bootstrap(root(), g, proj))


@sem_app.command("annotate")
def cmd_onto_annotate(
    group: str,
    project: str,
    pid: str,
    apply_: bool = typer.Option(False, "--apply", help="write contracts/annotations.yaml"),
    currency: str = typer.Option(
        "", "--currency", help="ISO 4217 code for sources with money columns and no currency column"
    ),
) -> None:
    """Draft a project's annotations from an ontology proposal's accepted axioms.

    The scan already established which table instantiates which class, what
    identifies it and what role each column plays. Retyping that by hand is not
    review, it is transcription, and on fifty raw tables it is where an
    onboarding quietly stops being done properly.

    Only accepted axioms are read. `links` stays empty until the relations are
    named and approved — a relation still called `refers_to` is a placeholder,
    and an annotation must not assert a link the ontology has not accepted.

    Existing entries are never overwritten, so this is safe to re-run as more of
    a proposal is approved.
    """
    from pf.ontology import proposal
    from pf.ontology.annotate import from_proposal, merge_annotations

    p = proposal.read(root(), group, pid)
    drafted = from_proposal(p, source=p.source, currency=currency.upper())
    if not drafted:
        console.print(
            f"[yellow]![/] nothing accepted in {pid} that implies an annotation — approve the class axioms first"
        )
        raise typer.Exit(1)

    target = pdir(group, project) / "contracts" / "annotations.yaml"
    linked = sum(1 for a in drafted if a.links)
    console.print(
        f"[bold]{pid}[/] → {len(drafted)} annotation(s), "
        f"{sum(len(a.roles) for a in drafted)} role(s), "
        f"{linked} with links"
    )
    if not apply_:
        for a in drafted[:5]:
            console.print(f"  [cyan]{a.resource}[/] → {a.concept} [dim]({len(a.roles)} role(s))[/]")
        console.print(f"  [dim]…and {max(0, len(drafted) - 5)} more[/]")
        console.print(f"\n[dim]draft only — re-run with --apply to write {target.relative_to(root())}[/]")
        raise typer.Exit(0)

    added, kept = merge_annotations(target, drafted)
    console.print(f"[green]✓[/] {target.relative_to(root())}: +{added} new, {kept} existing left untouched")
    if not linked:
        console.print(
            "[yellow]![/] no links — the proposal's relations are still "
            "placeholders. Name them after the business verb in the "
            "proposal, approve, then re-run."
        )


@sem_app.command("topology")
def cmd_topology() -> None:
    """The named relations between ontology classes."""
    o = load_ontology()
    t = Table("relation", "domain", "→", "range", "cardinality", "inverse", title=f"Topology v{o.version}")
    for r in o.relations:
        t.add_row(r.name, r.domain, r.label or "→", r.range, r.cardinality, r.inverse or "—")
    console.print(t)


@sem_app.command("policy")
def cmd_policy(
    group: str = typer.Argument("", help="resolve at this group's scope"),
    project: str = typer.Argument("", help="resolve at this project's scope"),
) -> None:
    """Policy chain: intent → constraint → artifact → evidence.

    With no argument this prints the platform floor. Naming a group, or a group
    and a project, resolves the layers over it — which is the only way to answer
    "what actually binds acme-eu", since a layer may tighten a policy the
    platform set and the platform file will not show it.
    """
    from pf.ontology.model import load_group_ontology, load_project_ontology

    if group and project:
        o, scope = load_project_ontology(root(), group, project), f"{group}/{project}"
    elif group:
        o, scope = load_group_ontology(root(), group), group
    else:
        o, scope = load_ontology(), "platform"
    console.print(f"[dim]scope:[/] {scope}")

    t = Table("policy", "severity", "set by", "constraint", "enforced by", "evidence")
    for p in o.policies:
        # Anything the local layers moved is the interesting row on this table.
        sev = p.severity if p.scope == "platform" else f"[yellow]{p.severity}[/]"
        t.add_row(
            p.id,
            sev,
            p.scope,
            p.constraint,
            "\n".join(p.enforced_by) or "[red]NOTHING[/]",
            "\n".join(p.evidence) or "—",
        )
    console.print(t)
    un = o.unenforced_policies()
    if un:
        console.print(f"[red]{len(un)} unenforced policy(ies):[/] " + ", ".join(p.id for p in un))
    else:
        console.print("[green]every policy names an enforcing artifact[/]")


@sem_app.command("mdl")
def cmd_mdl(
    group: str = typer.Argument("", help="omit with --all"),
    project: str = typer.Argument("", help="omit with --all"),
    out: str = typer.Option("", help="output path (default <project>/mdl/mdl.json)"),
    check: bool = typer.Option(False, "--check", help="is the committed manifest what the committed graph projects?"),
    all_: bool = typer.Option(False, "--all", help="every project"),
    strict: bool = typer.Option(False, "--strict", help="with --check, a project that cannot be judged fails too"),
) -> None:
    """Export a WrenAI MDL manifest from the graph, or check the committed one.

    `--check` compares `mdl/mdl.json` against a projection of the *committed*
    `kg/graph.json`, rebuilding neither and reading no warehouse. Without it the
    manifest was the one artefact in the chain nothing compared: it is excluded
    from the converged gate, because a bare runner regenerates it from a graph
    it cannot build — so two of them aged past the whole reporting layer before
    an end-to-end run noticed.
    """
    if not (all_ or (group and project)):
        console.print("[red]give a group and project, or --all[/]")
        raise typer.Exit(1)
    targets = _targets(group, project) if all_ else [(group, project, pdir(group, project))]

    if check:
        from pf.projections.mdl import check_manifest

        drifted = unexercised = 0
        for g, p, d in targets:
            report = check_manifest(d, g, p)
            console.print(report.render())
            if not report.exercised:
                unexercised += 1
            elif report.total:
                drifted += 1
        if drifted:
            console.print(f"[red]{drifted} stale manifest(s)[/] — run `pf semantic mdl` and commit mdl/mdl.json")
        if unexercised and strict:
            console.print(f"[red]{unexercised} manifest(s) could not be checked[/]")
        raise typer.Exit(1 if drifted or (unexercised and strict) else 0)

    from pf.projections.mdl import export as export_mdl

    for g, p, d in targets:
        path = export_mdl(d, g, p, out or None)
        payload = json.loads(path.read_text(encoding="utf-8"))
        console.print(f"[green]✓[/] {path}")
        if not out:
            # The Wren workspace is a projection of this manifest; a manifest
            # that moved without it fails `pf tool wren check`.
            from pf.tools import wren_context

            wren_context.refresh(root(), g, p, d, manifest=payload,
                                 hide_roles=wren_context.hide_roles_for(root(), g, p))
        console.print(
            f"  models={len(payload['models'])} relationships={len(payload['relationships'])} "
            f"cubes={len(payload['cubes'])}"
        )
        if len(targets) == 1:
            for r in payload["relationships"]:
                console.print(f"  [dim]{r['joinType']}[/] {r['condition']}")


@sem_app.command("owl")
def cmd_owl(out: str = typer.Option("", help="output path")) -> None:
    """Export the ontology as OWL / RDF-XML."""
    from pf.projections.owl import export as export_owl
    from pf.projections.owl import stats

    path = export_owl(out or (root() / "platform" / "src" / "pf" / "ontology" / "ontology.owl"))
    s = stats()
    console.print(f"[green]✓[/] {path}")
    console.print(
        f"  classes={s['classes']} datatypeProperties={s['datatype_properties']} "
        f"objectProperties={s['object_properties']}"
    )


@sem_app.command("otop")
def cmd_otop(
    group: str = typer.Argument("", help="omit for a platform-wide export"),
    project: str = typer.Argument(""),
    out: str = typer.Option("", help="output path"),
) -> None:
    """Export the policy layer as an OpenTopology (otop-core 0.2) manifest."""
    from pf.projections.otop import build_manifest, stats
    from pf.projections.otop import export as export_otop

    d = pdir(group, project) if group and project else None
    path = export_otop(root(), group, project, d, out or None)
    s = stats(build_manifest(root(), group, project, d))
    console.print(f"[green]✓[/] {path}")
    console.print(
        f"  intents={s.get('intent', 0)} constraints={s.get('constraint', 0)} "
        f"artifacts={s.get('artifact', 0)} evidence={s.get('evidence', 0)} "
        f"relationships={s['relationships']}"
    )
    for k in ("pass", "fail", "unknown", "not_applicable"):
        if s.get(f"evidence_{k}"):
            colour = {"pass": "green", "fail": "red"}.get(k, "yellow")
            console.print(f"  [{colour}]{k}[/]: {s[f'evidence_{k}']}")


# ---------------------------------------------------------------- vendor --
vendor_app = typer.Typer(help="Vendored upstreams: provenance, drift and contracts.")
app.add_typer(vendor_app, name="vendor")

_SEV_COLOUR = {"error": "red", "warning": "yellow", "info": "dim", "none": "green"}


@vendor_app.command("list")
def cmd_vendor_list(verbose: bool = typer.Option(False, "--verbose", "-v", help="show every adopted path")) -> None:
    """Every upstream, what it gave us, and whether we are on the reviewed commit."""
    from pf.vendor.model import drift, load_registry

    ups = load_registry()
    by_id = {d.upstream_id: d for d in drift(root(), ups)}
    t = Table(box=None, pad_edge=False)
    for c in ("upstream", "role", "licence", "adopted", "declined", "state"):
        t.add_column(c)
    for u in ups:
        d = by_id.get(u.id)
        if d is None or not d.current:
            state = "[red]missing[/]"
        elif not d.locked:
            state = "[yellow]never reviewed[/]"
        elif not d.moved:
            state = "[green]reviewed[/]"
        elif d.needs_review:
            state = f"[{_SEV_COLOUR[d.severity]}]drift ({len(d.paths)})[/]"
        else:
            state = "[dim]moved, nothing adopted[/]"
        lic = u.licence if not u.needs_licence_review else f"[yellow]{u.licence} ![/]"
        t.add_row(u.id, u.role, lic, str(len(u.adopted)), str(len(u.declined)), state)
    console.print(t)
    flagged = [u for u in ups if u.needs_licence_review]
    if flagged:
        console.print(
            "\n[yellow]![/] licence review outstanding: "
            + ", ".join(u.id for u in flagged)
            + "  →  `pf vendor licences`"
        )
    if verbose:
        for u in ups:
            console.print(f"\n[bold]{u.id}[/] {u.url}")
            for a in u.adopted:
                colour = _SEV_COLOUR[a.severity]
                console.print(f"  [{colour}]{a.kind:<7}[/] {a.upstream}")
                for o in a.ours:
                    console.print(f"          [dim]→ {o}[/]")


@vendor_app.command("licences")
def cmd_vendor_licences() -> None:
    """Licences, and the ones that constrain how this platform may be used."""
    from pf.vendor.model import load_registry

    for u in load_registry():
        console.print(f"[bold]{u.id}[/]  {u.licence}")
        if u.licence_review:
            console.print(f"  [yellow]{u.licence_review}[/]")


@vendor_app.command("why")
def cmd_vendor_why(path: str) -> None:
    """Where a file of ours came from, and what we changed."""
    from pf.vendor.model import why as vendor_why

    hits = vendor_why(root(), path)
    if not hits:
        console.print(f"[dim]{path} has no recorded upstream — it is ours.[/]")
        return
    for u, a in hits:
        console.print(f"[bold]{u.name}[/] [dim]{u.url}[/]")
        console.print(f"  {a.kind}: [cyan]{a.upstream}[/]")
        if a.note:
            console.print(f"  [dim]{' '.join(a.note.split())}[/]")


@vendor_app.command("drift")
def cmd_vendor_drift(fail: bool = typer.Option(False, "--fail", help="exit 1 when review is needed")) -> None:
    """What moved since a human last reviewed it. Local only — never fetches."""
    from pf.vendor.model import drift

    reports = drift(root())
    _render_drift(reports)
    if fail and any(d.needs_review for d in reports):
        raise typer.Exit(1)


@vendor_app.command("sync")
def cmd_vendor_sync(
    only: str = typer.Option("", help="one upstream id"),
    approve: bool = typer.Option(
        False, "--approve", help="record the new state as reviewed (only when nothing adopted changed)"
    ),
) -> None:
    """Fetch each upstream's tracking branch, then report what it means for us."""
    from pf.vendor.model import approve as approve_lock
    from pf.vendor.model import sync as vendor_sync

    reports, errors = vendor_sync(root(), only=only)
    for e in errors:
        console.print(f"[red]fetch failed[/] {e}")
    _render_drift(reports)
    clean = [d.upstream_id for d in reports if d.moved and not d.needs_review]
    if approve and clean:
        approve_lock(root(), clean)
        console.print(f"[green]✓[/] recorded as reviewed: {', '.join(clean)}")
    elif clean:
        console.print(f"[dim]fast-forwardable (nothing adopted changed): {', '.join(clean)} — re-run with --approve[/]")
    if any(d.needs_review for d in reports):
        console.print("[yellow]![/] review the affected files, then `pf vendor approve <id>`")


@vendor_app.command("approve")
def cmd_vendor_approve(ids: list[str] = typer.Argument(None)) -> None:
    """Record the current checkout as the reviewed state."""
    from pf.vendor.model import approve as approve_lock

    path, done = approve_lock(root(), list(ids) if ids else None)
    console.print(f"[green]✓[/] {path}")
    console.print(f"  reviewed: {', '.join(done)}")


@vendor_app.command("docs")
def cmd_vendor_docs() -> None:
    """Regenerate docs/VENDOR.md and the token-budgeted docs/VENDOR-CARD.md."""
    from pf.kg.card import estimate_tokens
    from pf.vendor.card import VENDOR_CARD_BUDGET, render_card, render_doc

    doc = render_doc(root())
    card = render_card(root())
    n = estimate_tokens(card.read_text(encoding="utf-8"))
    console.print(f"[green]✓[/] {doc}  [dim]{len(doc.read_text(encoding='utf-8').splitlines())} lines[/]")
    colour = "green" if n <= VENDOR_CARD_BUDGET else "red"
    console.print(f"[green]✓[/] {card}  [{colour}]~{n} / {VENDOR_CARD_BUDGET} tokens[/]")
    raise typer.Exit(1 if n > VENDOR_CARD_BUDGET else 0)


@vendor_app.command("verify")
def cmd_vendor_verify(group: str = typer.Argument(""), project: str = typer.Argument("")) -> None:
    """Do the declared paths still exist, and do the schema contracts still hold?"""
    from pf.vendor.verify import verify

    target = (group, project, pdir(group, project)) if group and project else None
    if target is None:
        for g, p, d in all_projects():
            if (d / "kg" / "graph.duckdb").exists():
                target = (g, p, d)
                break
    res = verify(root(), target)
    for f in res.findings:
        console.print(f"  [{_SEV_COLOUR[f.severity]}]{f}[/]")
    n_err = len(res.errors)
    colour = "red" if n_err else "green"
    console.print(f"[{colour}]{res.checked} contract(s) checked, {n_err} error(s)[/]")
    raise typer.Exit(1 if n_err else 0)


def _render_drift(reports: list) -> None:
    any_drift = False
    for d in reports:
        if not d.current:
            console.print(f"[red]{d.upstream_id}[/] not checked out")
            continue
        if not d.locked:
            console.print(
                f"[yellow]{d.upstream_id}[/] never reviewed ({d.current[:8]}) — `pf vendor approve {d.upstream_id}`"
            )
            any_drift = True
            continue
        # Paths are rendered even when the commit matches: same commit, different
        # path OID means the lock was edited by hand or the branch was force-pushed,
        # and silently passing that would defeat the point of locking at all.
        if not d.moved and not d.paths:
            continue
        any_drift = True
        behind = f"{d.commits_behind} commit(s)" if d.commits_behind >= 0 else "shallow"
        head = f"[{_SEV_COLOUR[d.severity]}]{d.upstream_id}[/] " + (
            f"{d.locked[:8]} → {d.current[:8]} ({behind})" if d.moved else f"{d.current[:8]} [red]lock inconsistent[/]"
        )
        if not d.paths:
            console.print(f"{head} [dim]— nothing we adopted changed[/]")
            continue
        console.print(head)
        for p in d.paths:
            console.print(f"    [{_SEV_COLOUR[p.severity]}]{p.state:<8}[/] {p.path}")
            for o in p.ours:
                console.print(f"             [cyan]review → {o}[/]")
    if not any_drift:
        console.print("[green]every upstream is on its reviewed commit[/]")


# ---------------------------------------------------------------- report --
report_app = typer.Typer(help="Evidence BI reporting layer.")
app.add_typer(report_app, name="report")


@report_app.command("build")
def cmd_report_build(group: str, project: str) -> None:
    """Regenerate the Evidence project from the semantic layer."""
    from pf.projections.evidence import build as build_evidence

    d = pdir(group, project)
    r = build_evidence(d, group, project)
    console.print(f"[green]✓[/] {r['path']}")
    console.print(f"  {r['metrics']} metric(s) compiled · {r['pages']} page(s) · {r['sources']} source extract(s)")
    if r["unbacked"]:
        console.print(f"  [yellow]![/] no time dimension: {', '.join(r['unbacked'])}")
    if r["skipped"]:
        console.print(f"  [yellow]![/] MetricFlow only, no page: {', '.join(r['skipped'])}")
    if r["removed"]:
        console.print(f"  stale page(s) removed: {', '.join(r['removed'])}")
    if r.get("skipped_empty"):
        console.print(f"  [yellow]![/] empty relation, no extract: {', '.join(r['skipped_empty'])}")
    if not r["metrics"]:
        console.print(
            "  [yellow]![/] no metrics in the semantic layer yet — "
            "add them in transform/models/semantic/, then `pf seed`"
        )


@report_app.command("audit")
def cmd_report_audit(group: str, project: str) -> None:
    """Mechanical quality score for the reporting layer."""
    from pf.projections.report_audit import audit as audit_report

    score, findings = audit_report(pdir(group, project))
    for f in findings:
        colour = {"error": "red", "warning": "yellow", "info": "dim"}[f.severity]
        console.print(f"  [{colour}]{f}[/]")
    colour = "green" if score >= 90 else "yellow" if score >= 70 else "red"
    console.print(
        f"[{colour}]Report score: {score}/100[/] "
        f"({sum(1 for f in findings if f.severity == 'error')} error(s), "
        f"{sum(1 for f in findings if f.severity == 'warning')} warning(s))"
    )
    raise typer.Exit(1 if any(f.severity == "error" for f in findings) else 0)


@report_app.command("equivalence")
def cmd_report_equivalence(
    group: str,
    project: str,
    metric: list[str] = typer.Option([], "--metric", "-m", help="only these metrics (repeatable)"),
    strict: bool = typer.Option(False, "--strict", help="fail on a metric that could not be compared, too"),
    as_json: bool = typer.Option(False, "--json", help="machine-readable report"),
) -> None:
    """Check every compiled report query returns what MetricFlow returns.

    The report compiles metrics to SQL itself; MetricFlow reads the definition.
    Each rendered metric is rolled to day grain the way its pages roll it and
    compared day by day. Exits 1 on any mismatch (and, with --strict, on any
    metric neither side could compute).
    """
    from pf.projections import equivalence

    try:
        r = equivalence.check(pdir(group, project), group, project, metrics=metric)
    except equivalence.EquivalenceError as exc:
        console.print(f"[red]✗[/] {exc}")
        raise typer.Exit(2) from exc
    if as_json:
        typer.echo(equivalence.dumps(r))
        raise typer.Exit(0 if r.ok(strict) else 1)
    colour = {"✓": "green", "✗": "red", "?": "yellow"}
    for line in equivalence.render(r):
        mark = line[:1]
        styled = f"[{colour[mark]}]{mark}[/]{escape(line[1:])}" if mark in colour else escape(line)
        console.print(styled, highlight=False)
    if r.skipped:
        console.print(f"  MetricFlow only, not compiled: {', '.join(r.skipped)}", highlight=False)
    counts = r.to_dict()["counts"]
    verdict = "[green]equivalent[/]" if r.ok(strict) else "[red]not equivalent[/]"
    console.print(f"{verdict}: {counts['match']} match · {counts['mismatch']} mismatch · "
                  f"{counts['unverified']} unverified")
    raise typer.Exit(0 if r.ok(strict) else 1)


@report_app.command("dev")
def cmd_report_dev(group: str, project: str) -> None:
    """Run the Evidence dev server for this project."""
    d = pdir(group, project) / "reporting"
    if not (d / "node_modules").exists():
        console.print("[yellow]installing dependencies (first run)…[/]")
        subprocess.run(["npm", "install"], cwd=str(d), check=False)
    console.print("[green]→[/] http://localhost:3000")
    subprocess.run(["npm", "run", "dev"], cwd=str(d), check=False)


# -------------------------------------------------------------------- pr --
pr_app = typer.Typer(help="Per-pull-request platform impact report.")
app.add_typer(pr_app, name="pr")


@pr_app.command("report")
def cmd_pr_report(
    number: int = typer.Option(0, help="PR number (defaults to $GITHUB_REF)"),
    base: str = typer.Option("", help="base ref to diff against"),
    title: str = typer.Option(""),
    markdown_out: str = typer.Option("", "--markdown", help="also write the comment body here"),
    fail: bool = typer.Option(False, "--fail", help="exit 1 when the verdict is `block`"),
) -> None:
    """Blast radius, conformance, readiness and vendor drift for this change."""
    from pf.pr import build as build_pr
    from pf.pr import markdown as pr_markdown
    from pf.pr import pr_number_from_env, save

    r = build_pr(root(), number or pr_number_from_env(), base, title)
    body = pr_markdown(r)
    path = save(root(), r)
    if markdown_out:
        Path(markdown_out).write_text(body + "\n", encoding="utf-8")
    console.print(body)
    console.print(f"\n[dim]{path}[/]")
    if fail and r.verdict == "block":
        raise typer.Exit(1)


@pr_app.command("list")
def cmd_pr_list() -> None:
    """Reports recorded so far — what the UI's PR view shows."""
    from pf.pr import load_all

    rows = load_all(root())
    if not rows:
        console.print("[dim]no reports yet — run `pf pr report`[/]")
        return
    t = Table(box=None, pad_edge=False)
    for c in ("pr", "verdict", "branch", "projects", "files", "generated"):
        t.add_column(c)
    for r in rows:
        colour = {"block": "red", "review": "yellow", "clear": "green"}[r["verdict"]]
        t.add_row(
            str(r["number"] or "-"),
            f"[{colour}]{r['verdict']}[/]",
            r["branch"],
            ", ".join(f"{p['group']}/{p['project']}" for p in r["projects"]) or "-",
            str(len(r["files"])),
            r["generated_at"][:19],
        )
    console.print(t)


@app.command()
def ui(host: str = "127.0.0.1", port: int = 8787) -> None:
    """Serve the control-plane dashboard."""
    from pf.ui.app import serve

    console.print(f"[green]Control plane →[/] http://{host}:{port}")
    serve(host, port)


@app.command()
def mcp() -> None:
    """Run the MCP server over stdio."""
    from pf.mcp.server import main

    main()


# -------------------------------------------------------------- artefacts --
# Build output that is too big, too binary or too churn-heavy for git, in an
# S3-compatible bucket instead. See pf/artifacts.py for the layout and why, and
# docs/ARTIFACTS.md for the operator's side.
#
# The commands here are recce-shaped because recce is the only producer today.
# They are not recce-specific by accident of naming: `pf.artifacts` knows
# nothing about baselines, and a second producer adds its own key semantics
# there the same way `pf.tools.recce` did.
artifacts_app = typer.Typer(help="Publish and fetch build artefacts (R2/S3).")
app.add_typer(artifacts_app, name="artifacts")


def _recce_or_exit():  # the pf.tools.recce module, for its key semantics
    try:
        from pf.tools import recce
    except ImportError as exc:  # pragma: no cover - recce ships with pf
        console.print(f"[red]recce tool unavailable: {exc}[/]")
        raise typer.Exit(1)
    return recce


def _targets(group: str, project: str) -> list[tuple[str, str, Path]]:
    """One project, one group, or every project when nothing is given.

    The widening from "both or neither" is what lets the graph commands be run
    the way they are actually needed — `pf kg build` after adding a project
    anywhere, `pf kg build acme` after changing something a family shares. A
    command that can only be pointed at one project at a time gets run for the
    project you remembered, which is how seven graphs end up a month stale.
    """
    if group and project:
        return [(group, project, pdir(group, project))]
    if project:
        console.print("[red]a project needs its group[/]")
        raise typer.Exit(1)
    if group:
        hits = [(g, p, d) for g, p, d in all_projects() if g == group]
        if not hits:
            console.print(f"[red]group {group} has no projects[/]")
            raise typer.Exit(1)
        return hits
    return all_projects()


def _store_or_exit(art):  # `art` is the pf.artifacts module
    """A configured store, or a one-line exit.

    Unconfigured is the *expected* first state of these commands, not a bug, so
    it gets the setup hint rather than a NotConfigured traceback with the
    hint buried at the bottom of it.
    """
    store = art.Store.from_env()
    if store is None:
        console.print(f"[yellow]{art.SETUP_HINT}[/]")
        raise typer.Exit(1)
    return store


@artifacts_app.command("env")
def cmd_artifacts_env(
    local: bool = typer.Option(False, "--local", help="point at the floci emulator on :4566"),
) -> None:
    """Print the export block for a store, for `eval "$(pf artifacts env --local)"`.

    Only `--local` is generated. A real store's credentials are not this
    command's to invent, and printing a half-filled block for one would produce
    a shell that is configured and cannot connect — which is harder to diagnose
    than a shell that is plainly not configured.

    The region is emitted explicitly rather than left to default. It has to
    match `FLOCI_DEFAULT_REGION` in `compose.floci.yaml`, SigV4 signs it, and a
    mismatch surfaces as a signature error that reads like a bad credential.
    """
    if not local:
        console.print("[yellow]only --local is generated[/] [dim]— see docs/ARTIFACTS.md for a real store[/]")
        raise typer.Exit(1)

    from pf import artifacts as art

    endpoint = os.environ.get("PF_FLOCI_ENDPOINT", "http://localhost:4566")
    region = os.environ.get("PF_FLOCI_REGION", "us-east-1")
    # Any non-empty pair signs against the emulator; these are deliberately
    # named so that a leaked shell history shows what they are.
    for line in (
        f"export PF_ARTIFACTS_ENDPOINT={endpoint}",
        f"export PF_ARTIFACTS_REGION={region}",
        f"export PF_ARTIFACTS_BUCKET={art.DEFAULT_BUCKET}",
        "export PF_ARTIFACTS_ACCESS_KEY_ID=floci-local",
        "export PF_ARTIFACTS_SECRET_ACCESS_KEY=floci-local",
    ):
        print(line)


@artifacts_app.command("status")
def cmd_artifacts_status() -> None:
    """Is a store configured, and can we reach it?"""
    from pf import artifacts as art

    store = art.Store.from_env()
    if store is None:
        console.print("[yellow]not configured[/]")
        console.print(f"  {art.SETUP_HINT}")
        console.print(
            "  [dim]endpoint comes from PF_ARTIFACTS_ENDPOINT — https://<account-id>.r2.cloudflarestorage.com[/]"
        )
        console.print(f"  [dim]bucket   would be {art.DEFAULT_BUCKET}[/]")
        raise typer.Exit(1)

    d = store.describe()
    t = Table("field", "value", title="artefact store")
    for k in ("endpoint", "bucket", "backend", "region", "key_id", "source"):
        t.add_row(k, d[k])
    t.add_row("base ref", art.base_ref())
    t.add_row("head ref", art.head_ref(root()))
    console.print(t)

    why = store.check()
    if why:
        console.print(f"[red]unreachable:[/] {why}")
        raise typer.Exit(1)
    console.print("[green]✓[/] reachable")


@artifacts_app.command("push")
def cmd_artifacts_push(
    group: str = typer.Argument(""),
    project: str = typer.Argument(""),
    ref: str = typer.Option("", "--ref", help="override the ref key segment"),
    baseline: bool = typer.Option(True, "--baseline/--no-baseline"),
    review: bool = typer.Option(True, "--review/--no-review"),
) -> None:
    """Upload a project's recce artefacts. No arguments → every project."""
    from pf import artifacts as art

    store = _store_or_exit(art)
    recce = _recce_or_exit()
    moved = 0
    for g, p, d in _targets(group, project):
        rows = []
        if baseline:
            rows += art.push_files(store, recce.baseline_pairs(d, g, p, ref))
        if review:
            rows += art.push_files(store, recce.review_pairs(d, g, p, ref))
        if not rows:
            console.print(f"[dim]{g}/{p} — nothing on disk to publish[/]")
            continue
        console.print(f"[green]✓[/] {g}/{p}")
        for t in rows:
            console.print(f"  ↑ {t.key} [dim]({art.human(t.size)})[/]")
        moved += len(rows)
    console.print(f"[dim]{moved} object(s)[/]")


@artifacts_app.command("pull")
def cmd_artifacts_pull(
    group: str = typer.Argument(""),
    project: str = typer.Argument(""),
    ref: str = typer.Option("", "--ref", help="override the ref key segment"),
    baseline: bool = typer.Option(True, "--baseline/--no-baseline"),
    review: bool = typer.Option(True, "--review/--no-review"),
) -> None:
    """Download a project's recce artefacts. No arguments → every project.

    Overwrites what is on disk. That is the point — this is how a fresh clone
    gets a baseline — but it means a locally captured baseline you have not
    published is replaced by whatever the trunk published. `--no-baseline` when
    you only want the review.
    """
    from pf import artifacts as art

    store = _store_or_exit(art)
    recce = _recce_or_exit()
    got = missed = 0
    for g, p, d in _targets(group, project):
        pairs = []
        if baseline:
            pairs += recce.baseline_pairs(d, g, p, ref)
        if review:
            pairs += recce.review_pairs(d, g, p, ref)
        try:
            rows = art.pull_files(store, pairs)
        except art.ArtifactStoreError as exc:
            console.print(f"[red]{exc}[/]")
            raise typer.Exit(1)
        console.print(
            f"[green]✓[/] {g}/{p}" if any(t.ok for t in rows) else f"[yellow]·[/] {g}/{p} [dim]nothing published[/]"
        )
        for t in rows:
            if t.ok:
                console.print(f"  ↓ {t.path} [dim]({art.human(t.size)})[/]")
                got += 1
            else:
                console.print(f"  [dim]· {t.key} — absent[/]")
                missed += 1
    console.print(f"[dim]{got} fetched, {missed} absent[/]")


@artifacts_app.command("ls")
def cmd_artifacts_ls(
    group: str = typer.Argument(""),
    project: str = typer.Argument(""),
    prefix: str = typer.Option("", "--prefix", help="raw key prefix, instead of a project"),
) -> None:
    """What is in the bucket."""
    from pf import artifacts as art

    store = _store_or_exit(art)
    if prefix:
        pfx = prefix
    elif group and project:
        pfx = art.project_prefix(group, project)
    else:
        pfx = ""

    rows = store.ls(pfx)
    if not rows:
        console.print(f"[yellow]nothing under[/] {store.url(pfx)}")
        return
    t = Table("key", "size", "modified", title=store.url(pfx))
    for r in sorted(rows, key=lambda r: str(r["key"])):
        t.add_row(str(r["key"]), art.human(int(r["size"])), str(r["modified"])[:19])
    console.print(t)
    console.print(f"[dim]{len(rows)} object(s), {art.human(sum(int(r['size']) for r in rows))}[/]")


@artifacts_app.command("migrate")
def cmd_artifacts_migrate(
    group: str = typer.Argument(""),
    project: str = typer.Argument(""),
    apply: bool = typer.Option(False, "--apply", help="actually push and untrack"),
) -> None:
    """Move committed recce artefacts out of git and into the store.

    Push, verify every key landed, and only then `git rm --cached`. The order is
    the whole safety of this command: untracking first and uploading second
    would, on a failed upload, leave the artefacts nowhere. They would still be
    in git history and recoverable, but "recoverable from history" is not a
    state to leave a merge gate in.

    Dry by default. `--apply` does it.
    """
    from pf import artifacts as art

    store = _store_or_exit(art)
    recce = _recce_or_exit()
    rel = root()
    plan: list[tuple[str, str, list[tuple[str, Path]]]] = []

    for g, p, d in _targets(group, project):
        pairs = [(k, f) for k, f in recce.baseline_pairs(d, g, p) + recce.review_pairs(d, g, p) if f.is_file()]
        tracked = [(k, f) for k, f in pairs if _git_tracked(f, rel)]
        if tracked:
            plan.append((g, p, tracked))

    if not plan:
        console.print("[green]nothing to migrate[/] — no tracked recce artefacts")
        return

    total = sum(f.stat().st_size for _, _, ts in plan for _, f in ts)
    for g, p, tracked in plan:
        console.print(f"[bold]{g}/{p}[/]")
        for k, f in tracked:
            console.print(f"  {f.relative_to(rel)} [dim]({art.human(f.stat().st_size)}) → {store.url(k)}[/]")
    console.print(f"[dim]{sum(len(t) for _, _, t in plan)} file(s), {art.human(total)}[/]")

    if not apply:
        console.print("\n[yellow]dry run[/] — re-run with --apply to push and untrack")
        return

    for g, p, tracked in plan:
        for k, f in tracked:
            store.put(k, f)
        # Verify before removing. `put` raising is the common failure; a silent
        # partial write is the one that would cost data, so the check is a
        # round trip to the bucket rather than trust in the call that returned.
        absent = [k for k, _ in tracked if not store.exists(k)]
        if absent:
            console.print(f"[red]{g}/{p}: not in the bucket after upload — {', '.join(absent)}. Left tracked.[/]")
            raise typer.Exit(1)
        paths = [str(f.relative_to(rel)) for _, f in tracked]
        proc = subprocess.run(
            ["git", "rm", "--cached", "-q", "--", *paths], cwd=str(rel), capture_output=True, text=True, check=False
        )
        if proc.returncode != 0:
            console.print(f"[red]{g}/{p}: git rm --cached failed: {proc.stderr.strip()}[/]")
            raise typer.Exit(1)
        console.print(f"[green]✓[/] {g}/{p} — {len(tracked)} published and untracked")

    console.print(
        "\n[bold]Next:[/] add the ignore rules, drop the "
        "`denylist_except` entries for these paths in gate.yaml, and "
        "commit the removals. `pf check` will flag any that are still "
        "tracked."
    )


def _git_tracked(path: Path, cwd: Path) -> bool:
    proc = subprocess.run(
        ["git", "ls-files", "--error-unmatch", "--", str(path)],
        cwd=str(cwd),
        capture_output=True,
        text=True,
        check=False,
    )
    return proc.returncode == 0


# -------------------------------------------------------------- workflows --
# Claude Code writes a workflow run's transcripts under its own session folder,
# where a /clear or a new session hides them. `link` points those directories at
# logs/workflows/ instead, so runs are written in the repo as they happen;
# pf.workflows says which directories can be linked without handing Claude Code's
# retention sweep a route into the repo, and why "complete" is a heuristic.
workflow_app = typer.Typer(help="Claude Code workflow runs, written into logs/workflows/ as they happen.")
app.add_typer(workflow_app, name="workflow")

_QUIET_HELP = (
    "seconds without a change before a run counts as complete; removing a session copy always waits the full 120 s"
)


def _workflow_log(line: str) -> None:
    # Labels and file names come from the harness; none of them is rich markup.
    # soft_wrap: a watcher usually writes to a file or a pipe, where rich would
    # otherwise fold every line at 80 columns and split a label from its run.
    console.print(line, markup=False, highlight=False, soft_wrap=True)


@workflow_app.command("list")
def cmd_workflow_list(quiet_for: float = typer.Option(120.0, "--quiet-for", help=_QUIET_HELP)) -> None:
    """Every run of this repo: written here, still in a session folder, or both."""
    from pf import workflows

    home = workflows.claude_home()
    runs = workflows.discover(root(), home, quiet_for=quiet_for)
    t = Table("run", "name", "when", "agents", "size", "where", "state", box=None, pad_edge=False)
    for r in runs:
        agents = f"{r.finished}/{r.started}" + (f" [red]✗{r.failed}[/]" if r.failed else "")
        where = "repo" if r.in_repo else ("both" if r.mirror is not None else "session")
        when = time.strftime("%m-%d %H:%M", time.localtime(r.last_change)) if r.last_change else "-"
        t.add_row(
            r.run_id,
            escape(r.name) or "[dim]-[/]",
            when,
            agents,
            workflows.human_size(r.bytes),
            where,
            "[yellow]live[/]" if r.live else "[green]complete[/]",
        )
    console.print(t)
    if not runs:
        console.print("[dim]no workflow runs for this repo[/]")
    # A session that is not linked will write its next run under ~/.claude, and
    # the only sign of that before the run happens is this line.
    unlinked = {r.session for r in workflows.link(root(), home, dry_run=True) if not r.ok}
    if unlinked:
        console.print(
            f"[yellow]{len(unlinked)} session(s) not linked into the repo[/]"
            "  run `pf workflow link` (add --adopt to take what they hold)"
        )


@workflow_app.command("link")
def cmd_workflow_link(
    session: str = typer.Option("", "--session", help="one session id; created if the harness has not made it yet"),
    adopt: bool = typer.Option(False, "--adopt", help="take what a session already holds into the repo first"),
    check: bool = typer.Option(False, "--check", help="report only; exit 1 if any session is not linked"),
    quiet: bool = typer.Option(False, "--quiet", help="print only what changed or was refused"),
) -> None:
    """Point this repo's sessions at logs/workflows/, so runs are written here.

    Claude Code writes a run under ~/.claude/projects/<slug>/<session>/. Making
    those two directories symlinks into the repo is what puts a run next to the
    code it changed while it is still running, with nothing copied afterwards.
    Idempotent, and run by the SessionStart hook for every new session."""
    from pf import workflows

    home = workflows.claude_home()
    # A bare id, never a path: `--session ../<another repo's slug>/<id>` would
    # otherwise name a session belonging to a different checkout and adopt its
    # runs into this repo.
    if session and (Path(session).name != session or session in (".", "..")):
        console.print(f"[red]--session takes a session id, not a path: {escape(session)}[/]")
        raise typer.Exit(1)
    sess_dir = (home / "projects" / workflows.slug(root()) / session) if session else None
    try:
        reports = workflows.link(root(), home, session_dir=sess_dir, adopt=adopt, dry_run=check, log=None)
    except OSError as exc:
        console.print(f"[red]workflow link: {type(exc).__name__}: {escape(str(exc))}[/]")
        raise typer.Exit(1) from None
    colour = {
        "linked": "dim",
        "created": "green",
        "adopted": "green",
        "narrowed": "green",
        "unlinked": "yellow",
        "refused": "red",
    }
    for r in reports:
        # A state the module grew without telling the CLI must not be the reason
        # a link command fails after it has already changed the filesystem.
        if quiet and r.state == "linked":
            continue
        console.print(f"[{colour.get(r.state, 'white')}]{escape(r.line(root()))}[/]", soft_wrap=True)
    if not reports:
        console.print("[dim]no sessions for this repo yet[/]")
    bad = [r for r in reports if not r.ok]
    if any("adopt" in r.note for r in bad):
        console.print(
            "[dim]--adopt copies each run into the repo, verifies it by hash, and only then removes the session copy[/]"
        )
    if check and bad:
        raise typer.Exit(1)


@workflow_app.command("capture")
def cmd_workflow_capture(
    session: str = typer.Option("", "--session", help="one session id; default is every session of this repo"),
    quiet: bool = typer.Option(False, "--quiet", help="print only what was copied or refused"),
) -> None:
    """Copy into the repo the session files that cannot safely be linked.

    `link` replaces a directory with a symlink where that is safe. It is not
    safe for the transcript, `tool-results/` or `subagents/`: those sit in the
    Claude Code folder, whose retention sweep walks directories with `readdir`,
    and `readdir` follows a symlink. A link there would put repo history behind
    a 30-day delete, so these are copied instead and the harness keeps its own.

    Idempotent and incremental -- an unchanged file is compared by size and
    mtime and never read. Nothing at the source is removed."""
    from pf import workflows

    home = workflows.claude_home()
    if session and (Path(session).name != session or session in (".", "..")):
        console.print(f"[red]--session takes a session id, not a path: {escape(session)}[/]")
        raise typer.Exit(1)
    sess_dir = (home / "projects" / workflows.slug(root()) / session) if session else None
    try:
        reports = workflows.capture(root(), home, session_dir=sess_dir, log=None)
    except OSError as exc:
        console.print(f"[red]workflow capture: {type(exc).__name__}: {escape(str(exc))}[/]")
        raise typer.Exit(1) from None
    colour = {"copied": "green", "current": "dim", "refused": "red"}
    for r in reports:
        if quiet and r.state == "current":
            continue
        console.print(f"[{colour.get(r.state, 'white')}]{escape(r.line(root()))}[/]", soft_wrap=True)
    if not reports:
        console.print("[dim]no session files to capture[/]")
        return
    copied = sum(1 for r in reports if r.state == "copied")
    console.print(f"[dim]{copied} copied, {len(reports) - copied} already current[/]")
    if any(not r.ok for r in reports):
        raise typer.Exit(1)


@workflow_app.command("sync")
def cmd_workflow_sync(
    move: bool = typer.Option(False, "--move", help="remove the session copy of each complete, verified run"),
    quiet_for: float = typer.Option(120.0, "--quiet-for", help=_QUIET_HELP),
    quiet: bool = typer.Option(False, "--quiet", help="print only when something was copied or moved"),
) -> None:
    """Copy runs a session wrote while it was not linked into logs/workflows/.

    The fallback, not the strategy: `pf workflow link` is what keeps this list
    empty, and a session linked at its start never appears here. Errors are
    printed rather than raised and the exit code stays 0, so it is safe to wire
    into a hook. A live run is only copied, because finalize refuses to remove
    the session copy of one."""
    from pf import workflows

    try:
        results = workflows.sync(
            root(), workflows.claude_home(), move=move, quiet_for=quiet_for, log=None if quiet else _workflow_log
        )
    except Exception as exc:  # noqa: BLE001 — a hook must not fail the turn
        console.print(f"[red]workflow sync: {type(exc).__name__}: {escape(str(exc))}[/]")
        return
    for r in results:
        # A refusal is printed even when quiet: a run that can never be adopted
        # needs a human, and nothing else will mention it.
        if quiet and not (r.copied or r.moved or r.refused):
            continue
        if r.refused:
            what = f"not adopted: {r.refused}"
        else:
            what = f"copied {r.copied} file(s), {workflows.human_size(r.bytes)}"
            if r.moved:
                what += f"; {r.note}"
            elif move:
                what += f"; kept: {r.note}"
        console.print(f"[bold]{r.run_id}[/] {escape(r.name)}  {escape(what)}")
    if not results and not quiet:
        console.print("[dim]nothing to adopt: every run of this repo is already in it (`pf workflow link --check`)[/]")


@workflow_app.command("watch")
def cmd_workflow_watch(
    interval: float = typer.Option(2.0, "--interval", help="seconds between rounds"),
    quiet_for: float = typer.Option(120.0, "--quiet-for", help=_QUIET_HELP),
) -> None:
    """Live progress of every run. Ctrl-C to stop.

    A linked run is read where the harness is writing it, so what this prints is
    the run's own files growing. A run from a session that was never linked is
    copied into the repo each round, so watching it also adopts it."""
    from pf import workflows

    console.print(
        f"[dim]watching {workflows.RUNS_DIR}/ and this repo's sessions every {interval:g} s. Ctrl-C to stop.[/]",
        soft_wrap=True,
    )
    try:
        workflows.watch(root(), workflows.claude_home(), interval=interval, quiet_for=quiet_for, log=_workflow_log)
    except KeyboardInterrupt:
        console.print("[dim]stopped[/]")


@workflow_app.command("show")
def cmd_workflow_show(run_id: str) -> None:
    """Phases and every agent of one run, with its state."""
    from pf import workflows

    runs = {r.run_id: r for r in workflows.discover(root(), workflows.claude_home())}
    run = runs.get(run_id)
    if run is None:
        console.print(f"[red]no workflow run {escape(run_id)}[/]  (`pf workflow list`)")
        raise typer.Exit(1)
    _workflow_log(run.progress_line())

    # Resolved, not as found: a linked session reaches every one of these
    # through a symlink, and printing that path would name a directory the run
    # is not stored in.
    def _where(p: Path | str | None) -> str:
        return str(Path(p).resolve()) if p else "-"

    rows = [("run", _where(run.mirror or run.source)), ("script", _where(run.script))]
    if run.session:
        rows.insert(0, ("session", run.session))
    if run.source is not None:
        rows.append(("session copy", _where(run.source)))
    for k, v in rows:
        # A path has no break point, so without soft_wrap rich drops it to its
        # own line and folds it from column 0, away from its label.
        console.print(f"  [dim]{k:8}[/] {escape(str(v))}", soft_wrap=True)
    marks = {"done": "[green]✓[/]", "failed": "[red]✗[/]", "running": "[yellow]▸[/]"}
    for phase, (s, f) in run.phases.items():
        console.print(f"\n[bold]{escape(phase) or '(no phase)'}[/]  {f}/{s} done")
        for a in run.agents:
            if a.phase == phase:
                console.print(f"  {marks[a.state]} {a.state:8} {escape(a.label)}  [dim]{a.agent_id}[/]")


# ------------------------------------------------------------------ tools --
# Tools are capabilities that also *run*. The sub-app below knows about tools in
# general and about no tool in particular: every row comes from the registry, so
# a tool installed from outside this repo appears here without an edit.
quack_app = typer.Typer(help="The dev database, served over DuckDB's quack protocol.")
app.add_typer(quack_app, name="quack")


@quack_app.command("serve")
def cmd_quack_serve(
    group: str,
    project: str,
    show_token: bool = typer.Option(False, "--show-token", help="print the auth token instead of redacting it"),
) -> None:
    """Serve the project's dev database at quack:localhost:<port>.

    Idempotent — an already-running server is reported, not duplicated. While
    served, the wire is read-only (the server holds the file read-only, the
    engine refuses writes) and dbt/dlt borrow the file back per build;
    `pf quack stop` hands the file back for anything that needs it directly.

    The token is redacted by default: a token echoed into a terminal outlives
    the server in scrollback and session transcripts. It lives in the 0600
    state file beside the database; `--show-token` prints it when a human
    needs to paste it somewhere.
    """
    from pf.runtime.quack import ensure
    from pf.runtime.warehouse import Warehouse

    wh = Warehouse.for_project(pdir(group, project), group, project)
    state = ensure(wh.path)
    console.print(f"[green]serving[/] {wh.path}")
    console.print(f"  endpoint [bold]{state.endpoint}[/]  pid {state.pid}  [dim](read-only wire)[/]")
    console.print("  from any DuckDB client:")
    for stmt in state.attach_sql(project.replace("-", "_"), redact=not show_token):
        console.print(f"    [dim]{stmt};[/]")


@quack_app.command("stop")
def cmd_quack_stop(group: str, project: str) -> None:
    """Stop the project's quack dev server; the database file is released."""
    from pf.runtime.quack import stop
    from pf.runtime.warehouse import Warehouse

    wh = Warehouse.for_project(pdir(group, project), group, project)
    if stop(wh.path):
        console.print(f"[green]stopped[/] — {wh.path} is a plain file again")
    else:
        console.print("[dim]no server was running[/]")


@quack_app.command("status")
def cmd_quack_status() -> None:
    """Every project's dev database, and whether it is currently served."""
    from pf.runtime.quack import running_state
    from pf.runtime.warehouse import Warehouse

    t = Table("group/project", "served", "endpoint", "pid", title="quack dev servers")
    for proj_dir in sorted(root().glob("groups/*/projects/*")):
        group, project = proj_dir.parent.parent.name, proj_dir.name
        wh = Warehouse.for_project(proj_dir, group, project)
        state = running_state(wh.path)
        if state is None:
            t.add_row(f"{group}/{project}", "[dim]no[/]", "—", "—")
        else:
            t.add_row(f"{group}/{project}", "[green]yes[/]", state.endpoint, str(state.pid))
    console.print(t)


tool_app = typer.Typer(help="Pluggable tools: dbt review, BI, whatever is installed.")
app.add_typer(tool_app, name="tool")


# ---------------------------------------------------------- architecture --
class _ArchGroup(TyperGroup):
    """`pf arch build|check` is the repository's map; any other `pf arch` is a project's.

    Two maps shipped under one name: `pf arch <group> <project> [--all] [--check]`
    draws a project, and `pf arch build|check` draws the repository. Registered
    as a command and a group, the group won without a word — every project's
    CI `architecture` job then failed on "No such command 'acme'", and nothing
    else noticed, because bootstrap calls the map directly rather than through
    the CLI. Routing keeps every call site that exists: eight generated
    workflows, the docs and the skill use the project form, CI the repository's.
    """

    def parse_args(self, ctx: click.Context, args: list[str]) -> list[str]:
        if args and args[0] not in self.commands and args[0] not in ctx.help_option_names:
            args = ["project", *args]
        return super().parse_args(ctx, args)


arch_app = typer.Typer(
    cls=_ArchGroup,
    help="Architecture maps: `build`/`check` for the repository, `pf arch <group> <project>` or `--all` for projects.",
)
app.add_typer(arch_app, name="arch")
arch_app.command("project", help="A project's map (the form `pf arch <group> <project>` runs).")(cmd_arch)


@arch_app.command("build")
def cmd_arch_build() -> None:
    """Regenerate `docs/ARCHITECTURE.md` from the repository itself."""
    from pf.archmap import doc_path, gather, render

    facts = gather(root())
    out = doc_path(root())
    content = render(facts)
    current = out.exists() and out.read_text() == content
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(content)
    console.print(
        f"[green]✓[/] {out.relative_to(root())}  "
        f"[dim]({facts.projects} project(s), {len(facts.toolkits)} toolkit(s), "
        f"~{len(content) // 4} tokens{'' if not current else ' · already current'})[/]"
    )


@arch_app.command("check")
def cmd_arch_check() -> None:
    """Is the committed map current with the repository?

    A stale map is worse than none: it sends a reader confidently to a path that
    moved, which is exactly the cost this document exists to remove.
    """
    from pf.archmap import drift

    reason = drift(root())
    if reason:
        console.print(f"[red]✗[/] {reason}")
        raise typer.Exit(1)
    console.print("[green]✓[/] the architecture map matches the repository")


# ------------------------------------------------------------- blueprint --
blueprint_app = typer.Typer(
    help="Every project's architecture blueprint, from its artefacts and an optional "
    "docs/blueprint.yaml: `build`/`check`."
)
app.add_typer(blueprint_app, name="blueprint")


@blueprint_app.command("build")
def cmd_blueprint_build(
    group: str = typer.Argument("", help="omit for every project"),
    project: str = typer.Argument(""),
) -> None:
    """Write the page: derived ER, lineage and dictionary, plus the spec's narrative.

    Traces column lineage from the compiled dbt SQL against the warehouse, so it
    runs after a dbt build. The page is stamped with a fingerprint of its inputs.
    """
    from pf.projections import blueprint as bp

    targets = [t for t in _targets(group, project) if bp.has_blueprint(t[2])]
    if not targets:
        console.print("[yellow]no project here has a knowledge graph yet (or every spec says enabled: false)[/]")
        return
    failed = 0
    for g, p, d in targets:
        try:
            out, origin = bp.build(d, g, p)
        except (FileNotFoundError, ValueError) as exc:
            failed += 1
            console.print(f"[red]✗[/] {g}/{p}: {exc}")
            continue
        size = out.stat().st_size // 1024
        console.print(f"[green]✓[/] {out.relative_to(root())}  [dim]({size} KB · lineage {origin})[/]")
    if failed:
        raise typer.Exit(1)


@blueprint_app.command("check")
def cmd_blueprint_check(
    group: str = typer.Argument("", help="omit for every project"),
    project: str = typer.Argument(""),
) -> None:
    """Is each committed page current with its inputs? Needs no warehouse.

    Recomputes the fingerprint of the spec, models, macros, graph, MDL and
    project Python and compares it with the page's stamp.
    """
    from pf.projections import blueprint as bp

    bad = 0
    for g, p, d in _targets(group, project):
        result = bp.check(d, g, p)
        if result.state == "none":
            continue
        ok = result.state == "current"
        bad += not ok
        console.print(f"{'[green]✓' if ok else '[red]✗'}[/] {g}/{p}: {result.message}")
    if bad:
        raise typer.Exit(1)


# ------------------------------------------------------------ onboarding --
guide_app = typer.Typer(help="The onboarding guide: `build`/`check`, generated from the repository.")
app.add_typer(guide_app, name="guide")


@guide_app.command("build")
def cmd_guide_build() -> None:
    """Regenerate `docs/ONBOARDING.md` and `docs/onboarding.html` from the repository itself."""
    from pf.guide import build, html_path, md_path

    guide, changed = build(root())
    for out in (md_path(root()), html_path(root())):
        note = "" if out in changed else " · already current"
        console.print(
            f"[green]✓[/] {out.relative_to(root())}  "
            f"[dim]({len(guide.groups)} group(s), {guide.facts.projects} project(s), "
            f"{len(guide.commands)} command(s), ~{len(out.read_text()) // 4} tokens{note})[/]"
        )


@guide_app.command("check")
def cmd_guide_check() -> None:
    """Are the committed guide pages current with the repository?

    A stale guide is worse than none: it sends a newcomer confidently to a
    command that was renamed, which is exactly the cost the page exists to remove.
    """
    from pf.guide import drift

    reason = drift(root())
    if reason:
        console.print(f"[red]✗[/] {reason}")
        raise typer.Exit(1)
    console.print("[green]✓[/] the onboarding guide matches the repository")


# ----------------------------------------------------------- harness maps --
harness_app = typer.Typer(
    cls=_ArchGroup,
    help="Harness maps: `build`/`check` for every scope; `pf harness <group> [<project>]` for one.",
)
app.add_typer(harness_app, name="harness")


def _harness_maps(group: str, project: str, *, all_: bool, check: bool, show: bool) -> None:
    from pf import harnessmap
    from pf.kg.card import estimate_tokens

    if not all_ and not group:
        console.print("[red]give a group, a group and project, or --all[/]")
        raise typer.Exit(1)
    g, p = ("", "") if all_ else (group, project)
    if show:
        for s in harnessmap.scopes(root(), g, p):
            print(s.render(root()), end="")
        raise typer.Exit(0)
    if check:
        drifts = harnessmap.drift(root(), g, p)
        for d in drifts:
            console.print(f"[{'green' if d.ok else 'red'}]{'✓' if d.ok else '✗'}[/] {d}")
        if any(not d.ok for d in drifts):
            console.print("[dim]run `pf harness build` to regenerate[/]")
            raise typer.Exit(1)
        raise typer.Exit(0)
    for s, path, changed in harnessmap.write(root(), g, p):
        n = estimate_tokens(path.read_text(encoding="utf-8"))
        over = "" if n <= harnessmap.HARNESS_BUDGET else f"  [red]over {harnessmap.HARNESS_BUDGET}[/]"
        note = "" if changed else " · already current"
        console.print(f"[green]✓[/] {s.label}  [dim]{path.relative_to(root())} · ~{n} tokens{note}[/]{over}")


@harness_app.command(
    "project",
    help="One scope's maps: a group's and its sisters', or a project's and its report's "
    "(the forms `pf harness <group>` and `pf harness <group> <project>` run).",
)
def cmd_harness(
    group: str = typer.Argument("", help="group (omit with --all)"),
    project: str = typer.Argument("", help="project; omit for the group's map and every sister's"),
    all_: bool = typer.Option(False, "--all", help="every group, project and report"),
    check: bool = typer.Option(False, "--check", help="fail on a stale or missing map; writes nothing"),
    show: bool = typer.Option(False, "--show", help="print it instead of writing it"),
) -> None:
    """Design this scope's harness map — what wraps an agent here, read from the files that enforce it.

    `HARNESS.md` in a group, a project and its `reporting/`; regenerated by
    every `pf bootstrap`, so a scaffolded project has one and an existing one
    gets it on the next bootstrap. Every gate verdict in it is computed by the
    function the PreToolUse hook calls, so it says what the hook does rather
    than what `gate.yaml` appears to say. Never hand-edit it.
    """
    _harness_maps(group, project, all_=all_, check=check, show=show)


@harness_app.command("build")
def cmd_harness_build() -> None:
    """Regenerate every `HARNESS.md`: each group's, each project's and each report's."""
    _harness_maps("", "", all_=True, check=False, show=False)


@harness_app.command("check")
def cmd_harness_check() -> None:
    """Are the committed harness maps current with the settings, the gate, the hooks, the workflows and the loops?

    A stale map is worse than none: it tells an agent that a rule fires which
    no longer does, or hides one that now does.
    """
    _harness_maps("", "", all_=True, check=True, show=False)


# ------------------------------------------------------------- test index --
test_app = typer.Typer(help="What the test suite guards, without reading it.")
app.add_typer(test_app, name="test")


def _tests_dir() -> Path:
    return root() / "platform" / "tests"


@test_app.command("index")
def cmd_test_index() -> None:
    """Regenerate `platform/tests/README.md` from the suite's own docstrings."""
    from pf.testmap import index_path, render_index, scan

    files = scan(_tests_dir())
    out = index_path(_tests_dir())
    content = render_index(files)
    changed = not out.exists() or out.read_text() != content
    out.write_text(content)
    console.print(
        f"[green]✓[/] {out.relative_to(root())}  "
        f"[dim]({len(files)} files, {sum(f.tests for f in files)} tests"
        f"{'' if changed else ' · already current'})[/]"
    )


@test_app.command("where")
def cmd_test_where(term: str) -> None:
    """Which tests cover this? Searches subjects, filenames and imported modules."""
    from pf.testmap import scan, where

    hits = where(scan(_tests_dir()), term)
    if not hits:
        console.print(f"No test file mentions '{term}'.")
        raise typer.Exit(1)
    t = Table("file", "guards", "tests", title=f"{len(hits)} file(s) for '{term}'")
    for f in hits:
        t.add_row(f"{f.group}/{f.path.name}" if f.group else f.path.name, f.subject[:64], str(f.tests))
    console.print(t)


@test_app.command("check")
def cmd_test_check() -> None:
    """Is the committed index current with the suite?

    An index generated before a test file was added answers "where is that
    tested" with confident silence, which is worse than having no index.
    """
    from pf.testmap import drift

    reason = drift(_tests_dir())
    if reason:
        console.print(f"[red]✗[/] {reason}")
        raise typer.Exit(1)
    console.print("[green]✓[/] the test index matches the suite")


# ------------------------------------------------------------ memory index --
session_memory_app = typer.Typer(
    help=(
        "Session memory: lessons in `.memory/notes/` per module, indexed at "
        "`.memory/MEMORY.md`. Read by every agent, written by any. "
        "(`pf loop memory` is different — a loop's memory of its own findings.)"
    )
)
app.add_typer(session_memory_app, name="memory")


@session_memory_app.command("index")
def cmd_session_memory_index() -> None:
    """Regenerate `.memory/MEMORY.md` from every module's notes."""
    from pf.memory import scan, write_index

    out, changed = write_index(root())
    n = len(scan(root()))
    console.print(
        f"[green]✓[/] {out.relative_to(root())}  [dim]({n} note(s){'' if changed else ' · already current'})[/]"
    )


@session_memory_app.command("check")
def cmd_session_memory_check() -> None:
    """Is the committed index current with the notes?

    An index generated before a note was added answers "does anyone know about
    this" with confident silence — the failure this exists to catch.
    """
    from pf.memory import drift

    reason = drift(root())
    if reason:
        console.print(f"[red]✗[/] {reason}")
        raise typer.Exit(1)
    console.print("[green]✓[/] the memory index matches the notes")


@session_memory_app.command("show")
def cmd_session_memory_show(
    module: str = typer.Option(
        "", "--module", "-m", help="root, platform, groups/<g>, groups/<g>/projects/<p>; default: where you are"
    ),
    all_modules: bool = typer.Option(False, "--all", help="every module, not just the ones visible from here"),
    full: bool = typer.Option(False, "--full", help="print bodies, not just the one line"),
    brief: bool = typer.Option(False, "--brief", help="one line per note, no decoration — for hooks"),
    toon: bool = typer.Option(False, "--toon", help="TOON rows: notes[N]{module,name,type,status,agent,description}"),
    limit: int = typer.Option(0, "--limit", help="with --brief: at most this many lines, then a count"),
) -> None:
    """The lessons that apply where you are: root, platform, your group, your project."""
    from pf.memory import module_for, relevant, scan

    r = root()
    scope = module or module_for(r, Path.cwd())
    notes = scan(r) if all_modules else relevant(r, scope)
    notes = [n for n in notes if not n.resolved] if (brief or toon) else notes
    if toon:
        # Token-Oriented Object Notation: one header declaring count and fields,
        # then one comma-separated row per note. A uniform list of like-shaped
        # records, which is what the SessionStart hook injects — so this is the
        # form it injects. Descriptions are quoted because they contain commas.
        shown = notes[:limit] if limit else notes
        print(f"notes[{len(shown)}]{{module,name,type,status,agent,description}}:")
        for n in shown:
            desc = n.description if len(n.description) <= 110 else n.description[:107] + "…"
            who = n.agent or "-"
            print(f'  {n.module},{n.name},{n.type},{n.status},{who},"{desc.replace(chr(34), chr(39))}"')
        if limit and len(notes) > limit:
            print(f"  # +{len(notes) - limit} more — `pf memory show`")
        return
    if brief:
        shown = notes[:limit] if limit else notes
        for n in shown:
            desc = n.description if len(n.description) <= 110 else n.description[:107] + "…"
            print(f"{n.module}/{n.name}: {desc}")
        if limit and len(notes) > limit:
            print(f"… {len(notes) - limit} more — `pf memory show`")
        return
    if not notes:
        console.print(f"[dim]no notes visible from {scope}[/]")
        return
    console.print(f"[bold]{len(notes)} note(s) visible from {scope}[/]")
    for n in notes:
        tag = " [dim](resolved)[/]" if n.resolved else ""
        who = f" [dim]by {escape(n.agent)}[/]" if n.agent else ""
        console.print(f"\n[cyan]{n.module}[/] · [bold]{n.name}[/]{tag}{who}  [dim]{n.path.relative_to(r)}[/]")
        console.print(f"  {escape(n.description)}")
        if full:
            body = n.path.read_text(encoding="utf-8").split("---", 2)[-1].strip()
            console.print(f"\n{escape(body)}\n")


@session_memory_app.command("add")
def cmd_session_memory_add(
    module: str = typer.Argument(..., help="root, platform, groups/<g>, or groups/<g>/projects/<p>"),
    name: str = typer.Argument(..., help="kebab-case slug — becomes the filename"),
    description: str = typer.Argument(..., help="the one line the index shows"),
    type_: str = typer.Option("project", "--type", help="project | feedback | reference | user"),
    body: str = typer.Option("", "--body", help="the why and how-to-apply, inline"),
    body_file: Path | None = typer.Option(None, "--body-file", help="…or read it from a file ('-' for stdin)"),
    resolved: bool = typer.Option(False, "--resolved", help="record it as already dealt with"),
    agent: str = typer.Option(
        "", "--agent", help="who is writing; default: detected — PF_AGENT, else the tool's own environment mark"
    ),
) -> None:
    """Write one note into the right module and regenerate the index."""
    import sys

    from pf.memory import add, detect_agent

    text = body
    if body_file is not None:
        text = sys.stdin.read() if str(body_file) == "-" else body_file.read_text(encoding="utf-8")
    try:
        p = add(
            root(),
            module,
            name,
            description,
            body=text,
            type_=type_,
            status="resolved" if resolved else "active",
            agent=agent or detect_agent(),
        )
    except (ValueError, KeyError, FileExistsError) as exc:
        console.print(f"[red]✗[/] {exc}")
        raise typer.Exit(1) from None
    console.print(f"[green]✓[/] {p.relative_to(root())}  [dim](index regenerated)[/]")


@session_memory_app.command("init")
def cmd_session_memory_init() -> None:
    """Put the convention's README into every module's `.memory/notes/` that lacks one."""
    from pf.memory import init_readmes

    wrote = init_readmes(root())
    if not wrote:
        console.print("[dim]every module already has its README[/]")
        return
    for p in wrote:
        console.print(f"[green]+[/] {p.relative_to(root())}")


@session_memory_app.command("log")
def cmd_session_memory_log(limit: int = typer.Option(20, "--limit")) -> None:
    """Who added or changed which notes, from git."""
    from pf.memory import log

    out = log(root(), limit)
    console.print(out or "[dim]no memory changes in history[/]")


# ----------------------------------------------------------- agent context --
context_app = typer.Typer(
    help=(
        "The context every agent reads before its first edit — the entry points "
        "(CLAUDE.md, AGENTS.md, GEMINI.md, the Copilot file), the memory index, "
        "the test index, the repo map — checked and refreshed as one."
    )
)
app.add_typer(context_app, name="context")


@context_app.command("check")
def cmd_context_check() -> None:
    """Do the entry points still agree, and does every module have its memory README?

    The generated pieces have their own checks (`pf memory check`, `pf test
    check`, `pf arch check`); this is the hand-written layer around them — a
    pointer file that points at nothing is worse than none.
    """
    from pf.agentcontext import check

    problems = check(root())
    for line in problems:
        console.print(f"[red]✗[/] {escape(line)}")
    if problems:
        raise typer.Exit(1)
    console.print("[green]✓[/] the entry points agree and every module has its memory README")


@context_app.command("refresh")
def cmd_context_refresh(
    dry_run: bool = typer.Option(
        False, "--dry-run", help="list what would change and exit 1 if anything; write nothing"
    ),
    paths_to: str = typer.Option(
        "", "--paths-to", help="also write the changed paths, one per line, repo-relative, to this file"
    ),
) -> None:
    """Regenerate every generated artefact the agent-context checks compare, in one step.

    The memory and test indexes, the repo map, the onboarding guide, the harness
    configs and maps, and per project the MDL manifest and the OKF bundle
    projected from its committed graph. Projects are discovered, so adding or
    removing one needs no change here. The graph itself is `pf kg build`.
    """
    from pf.agentcontext import refresh

    notes: list[str] = []
    changed = refresh(root(), dry_run=dry_run, notes=notes)
    for n in notes:
        console.print(f"[yellow]![/] {escape(n)}")
    if paths_to:
        Path(paths_to).write_text("".join(f"{p.relative_to(root()).as_posix()}\n" for p in changed))
    if not changed:
        console.print("[green]✓[/] agent context already current")
        return
    for p in changed:
        console.print(f"  [yellow]~[/] {p.relative_to(root())}")
    if dry_run:
        console.print(f"[red]✗[/] {len(changed)} file(s) stale — run `pf context refresh`")
        raise typer.Exit(1)
    console.print(f"[green]✓[/] {len(changed)} file(s) regenerated — commit them with the change that made them stale")


# --------------------------------------------------------------- code graph --
code_app = typer.Typer(
    help=(
        "The code graph: which function calls which, under `platform/` only. "
        "Models, columns, metrics and lineage are `pf kg` — this is the Python "
        "structure the data graph has no notion of."
    )
)
app.add_typer(code_app, name="code")

# Read at import time only so the option help can state them. `pf.codegraph`
# imports nothing from `pf`, so this cannot cycle.
from pf.codegraph import IMPACT_DEPTH as _IMPACT_DEPTH  # noqa: E402
from pf.codegraph import IMPACT_MAX_RESULTS as _IMPACT_MAX_RESULTS  # noqa: E402


def _code_run(subcommand: str, *args: str, capture: bool = False) -> str:
    """Shell out to the pinned wheel, scoped to `platform/`.

    Not imported: the tool's dependency set is not one this lockfile resolves,
    so it runs through `uvx` exactly as the `graphify` MCP server already does.
    With `capture`, stdout is returned instead of streamed — which is how the
    verbose JSON becomes a few lines worth reading.
    """
    import subprocess

    from pf import codegraph

    if not codegraph.available():
        console.print(
            "[red]✗[/] `uvx` is not on PATH, so the code graph cannot run.\n"
            "  Install uv (https://docs.astral.sh/uv/), or read the structure from "
            "`docs/ARCHITECTURE.md` instead."
        )
        raise typer.Exit(1)
    cmd = codegraph.argv(subcommand, *args, root=root())
    if not codegraph.built(root()) and subcommand not in ("build", "status"):
        console.print(
            f"[yellow]no graph yet[/] — building it first is `pf code build` "
            f"[dim]({codegraph.SCOPE}/{codegraph.MARKER_DIR}/ is empty)[/]"
        )
    proc = subprocess.run(cmd, check=False, capture_output=capture, text=True)
    if proc.returncode != 0:
        console.print(f"[red]✗[/] {' '.join(cmd)}  [dim](exit {proc.returncode})[/]")
        if capture and proc.stderr:
            console.print(f"[dim]{escape(proc.stderr[-800:])}[/]")
        raise typer.Exit(proc.returncode)
    return proc.stdout or "" if capture else ""


@code_app.command("build")
def cmd_code_build() -> None:
    """Parse `platform/` into a fresh code graph."""
    _code_run("build")


@code_app.command("update")
def cmd_code_update() -> None:
    """Re-parse only what changed since the last build."""
    _code_run("update")


@code_app.command("impact")
def cmd_code_impact(
    paths: list[str] = typer.Argument(None, help="files under platform/; default: what changed since HEAD~1"),
    depth: int = typer.Option(
        0, "--depth", help=f"hops to follow; default {_IMPACT_DEPTH} (the tool's own 2 returns ~31k tokens)"
    ),
    max_results: int = typer.Option(0, "--max-results", help=f"cap on results; default {_IMPACT_MAX_RESULTS}"),
    as_json: bool = typer.Option(
        False, "--json", help="the tool's own payload, ~13k tokens — the detail, not the answer"
    ),
) -> None:
    """Which files to read before changing a platform file — the blast radius.

    Prints the list, because that *is* the answer: 53 tokens here against
    81,831 for reading the six files it names. `--json` is the full payload
    when the detail is genuinely wanted. With no path the tool works out what
    changed itself, which is what a pre-push check wants.
    """
    import json as _json

    from pf import codegraph

    try:
        files = codegraph.resolve_scoped(root(), list(paths or []))
    except ValueError as exc:
        console.print(f"[red]✗[/] {escape(str(exc))}")
        raise typer.Exit(1) from None
    args = [
        "--depth",
        str(depth or codegraph.IMPACT_DEPTH),
        "--max-results",
        str(max_results or codegraph.IMPACT_MAX_RESULTS),
        *(["--files", *files] if files else []),
    ]
    if as_json:
        _code_run("impact", *args)
        return
    out = _code_run("impact", *args, capture=True)
    try:
        payload = _json.loads(out)
    except ValueError:
        console.print(out or "[dim]no output[/]")
        return
    for line in codegraph.summarise_impact(payload, root()):
        console.print(escape(line))


@code_app.command("search")
def cmd_code_search(term: str) -> None:
    """Find a function, class or import without reading files to locate it."""
    _code_run("search", term)


@code_app.command("architecture")
def cmd_code_architecture() -> None:
    """The engine's own shape, as the graph sees it."""
    _code_run("architecture")


@code_app.command("status")
def cmd_code_status() -> None:
    """Graph statistics: how much of `platform/` is indexed, and how stale."""
    _code_run("status")


@code_app.command("init")
def cmd_code_init() -> None:
    """Create the marker that makes `platform/` the graph's root."""
    from pf import codegraph

    wrote = codegraph.init(root())
    if not wrote:
        console.print("[dim]the marker already exists[/]")
        return
    for p in wrote:
        console.print(f"[green]+[/] {p.relative_to(root())}")


@code_app.command("plan")
def cmd_code_plan() -> None:
    """Print the exact commands a first build runs, without running them."""
    from pf import codegraph

    for line in codegraph.plan(root()):
        console.print(f"  {escape(line)}")


@code_app.command("check")
def cmd_code_check() -> None:
    """Is the code-graph wiring still true?

    The marker, the ignore rules, the gate entry, the MCP server's scope. A
    missing marker is the one that matters: it does not fail, it silently
    builds a graph over every sister project.
    """
    from pf import codegraph

    problems = codegraph.check(root())
    for line in problems:
        console.print(f"[red]✗[/] {escape(line)}")
    if problems:
        raise typer.Exit(1)
    r = root()
    state = "built" if codegraph.built(r) else "not built yet — `pf code build`"
    tool = "uvx present" if codegraph.available() else "uvx MISSING"
    console.print(f"[green]✓[/] code graph scoped to {codegraph.SCOPE}/  [dim]({state} · {tool})[/]")


@tool_app.command("list")
def cmd_tool_list(
    group: str = typer.Argument("", help="show enablement for a project"), project: str = typer.Argument("")
) -> None:
    """Every registered tool, and where it is enabled."""
    from pf.tools import discover, readiness

    found, errors = discover()
    if group and project:
        rows = readiness(root(), group, project)
        t = Table("tool", "enabled", "from", "installed", "ready", "blockers", title=f"tools · {group}/{project}")
        for r in rows:
            t.add_row(
                r["name"],
                "[green]yes[/]" if r["enabled"] else "[dim]no[/]",
                r["source"] if r["enabled"] else "—",
                "[green]yes[/]" if r["installed"] else "[yellow]no[/]",
                "[green]✓[/]" if r["ready"] else "[dim]·[/]",
                "; ".join(r["blockers"]) or (r["hint"] if not r["installed"] else ""),
            )
        console.print(t)
    else:
        t = Table("tool", "scope", "installed", "surface", "description")
        for name, tool in sorted(found.items()):
            t.add_row(
                name,
                ",".join(sorted(tool.scope)),
                "[green]yes[/]" if tool.installed else "[yellow]no[/]",
                tool.surface.url() if tool.surface else "—",
                tool.summary,
            )
        console.print(t)
    for e in errors:
        console.print(f"  [red]✗[/] {e}")
    console.print(
        "[dim]Adding one is a `TOOL` object plus an entry in "
        "pf.tools.registry.BUILTIN_MODULES — or a `pf.tools` entry point "
        "in any installed package, which needs no edit here.[/]"
    )


@tool_app.command("enable")
def cmd_tool_enable(
    tool: str,
    group: str,
    project: str = typer.Argument("", help="omit to enable for the whole group"),
    scaffold: bool = typer.Option(True, help="apply the capability and bootstrap"),
) -> None:
    """Turn a tool on for a group (every sister) or one project."""
    from pf.tools import get as get_tool
    from pf.tools import write as write_tool_config
    from pf.tools.spec import InvalidTool

    try:
        t = get_tool(tool)
    except InvalidTool as exc:
        console.print(f"[red]{exc}[/]")
        raise typer.Exit(1)

    level = "project" if project else "group"
    if not t.supports(level):
        console.print(f"[red]{tool} cannot be enabled at {level} level[/] (scope: {', '.join(sorted(t.scope))})")
        raise typer.Exit(1)

    path = write_tool_config(root(), group, project, tool, on=True)
    console.print(f"[green]✓[/] {tool} enabled for [bold]{group}{'/' + project if project else ' (all sisters)'}[/]")
    console.print(f"  [dim]{path}[/]")

    if not scaffold:
        return
    # The capability half — files, settings, gate rules — goes through exactly the
    # same path `pf capability-add` uses, so there is one scaffolder and one gate
    # merge rather than a second way to write into a project.
    targets = [(group, project)] if project else [(g, p) for g, p, _ in all_projects() if g == group]
    for g, p in targets:
        d = pdir(g, p)
        if t.capability is not None:
            ctx = {"group": g, "project": p, "module": p.replace("-", "_")}
            written = apply_capability(t.capability, root(), d, ctx)
            console.print(f"  [green]+[/] {g}/{p} ({len(written)} file(s))")
    if t.capability is not None:
        _merge_gate_rules(t.gate_sections())
    for g, p in targets:
        console.print(f"[bold]{g}/{p}[/]")
        _print_bootstrap(bootstrap(root(), g, p))


@tool_app.command("disable")
def cmd_tool_disable(tool: str, group: str, project: str = typer.Argument("")) -> None:
    """Turn a tool off. Generated files are left in place, deliberately —
    deleting them on disable would throw away a recorded review."""
    from pf.tools import write as write_tool_config

    path = write_tool_config(root(), group, project, tool, on=False)
    console.print(f"[green]✓[/] {tool} disabled for {group}{'/' + project if project else ' (group default)'}")
    console.print(f"  [dim]{path}[/]")


@tool_app.command("doctor")
def cmd_tool_doctor(
    group: str = typer.Argument(""), project: str = typer.Argument(""), all_: bool = typer.Option(False, "--all")
) -> None:
    """Why is a tool not doing anything? Registered, enabled, installed, ready."""
    from pf.tools import readiness

    targets = all_projects() if all_ else [(group, project, pdir(group, project))]
    if not all_ and not (group and project):
        console.print("[red]give a group and project, or --all[/]")
        raise typer.Exit(1)

    problems = 0
    for g, p, _ in targets:
        rows = [r for r in readiness(root(), g, p) if r["enabled"]]
        if not rows:
            console.print(f"[dim]{g}/{p}: no tools enabled[/]")
            continue
        console.print(f"[bold]{g}/{p}[/]")
        for r in rows:
            if r["ready"]:
                console.print(f"  [green]✓[/] {r['name']:12} ready  [dim]{r['surface']}[/]")
                continue
            problems += 1
            reason = "; ".join(r["blockers"]) or r["hint"] or f"missing {', '.join(r['missing'])}"
            console.print(f"  [yellow]![/] {r['name']:12} {reason}")
    raise typer.Exit(1 if problems else 0)


def _register_tool_commands() -> None:
    """Let each tool attach its own subcommands under `pf tool <name>`.

    Hooks are resolved one at a time and failures are contained: a third-party
    tool with a broken CLI hook must not stop `pf` from starting, because the
    command you need at that moment is probably `pf tool doctor`.
    """
    from pf.tools import all_tools

    for name, tool in sorted(all_tools().items()):
        try:
            hook = tool.hook("commands")
            if hook is not None:
                hook(tool_app)
        except Exception as exc:  # noqa: BLE001 — a broken tool CLI is not fatal
            console.print(f"[dim]tool '{name}' registered no commands: {type(exc).__name__}[/]", highlight=False)


prov_app = typer.Typer(help="Agent action provenance: intent, decision, execution, chain, timestamp.")
app.add_typer(prov_app, name="provenance")

_STAGE_COLOUR = {"intent": "cyan", "decision": "yellow", "execution": "green"}
_LEVEL_COLOUR = {"ok": "green", "warn": "yellow", "fail": "red"}


@prov_app.command("log")
def cmd_prov_log(
    limit: int = typer.Option(20, "--limit", "-n"),
    action: str = typer.Option("", "--action", help="show one action id in full"),
    stage: str = typer.Option("", "--stage", help="intent | decision | execution"),
) -> None:
    """Recent agent actions, newest last, as the chain recorded them."""
    from pf.provenance import read_all

    records = read_all(root())
    if action:
        records = [r for r in records if r.action_id.startswith(action)]
    if stage:
        records = [r for r in records if r.stage == stage]
    if not records:
        console.print("[dim]no records — the ledger is empty[/]")
        return

    t = Table(box=None, pad_edge=False)
    for c in ("seq", "stage", "action", "actor", "tool", "target", "outcome"):
        t.add_column(c)
    for r in records[-limit:]:
        p = r.payload
        outcome = p.get("verdict") or p.get("status") or p.get("summary", "")
        colour = _STAGE_COLOUR.get(r.stage, "white")
        t.add_row(
            str(r.seq), f"[{colour}]{r.stage}[/]", r.action_id[:8], r.actor, r.tool, r.target[:40], str(outcome)[:40]
        )
    console.print(t)
    console.print(f"\n[dim]{len(records)} record(s); showing {min(limit, len(records))}[/]")


@prov_app.command("verify")
def cmd_prov_verify(
    anchors: bool = typer.Option(False, "--anchors", help="also check timestamp tokens (needs openssl/ots)"),
) -> None:
    """Audit the ledger: integrity, completeness, anchor coverage, oversight.

    Exits non-zero on a failure, so CI can gate a merge on it.
    """
    from pf.provenance import report

    rep = report(root(), check_anchors=anchors)
    console.print(
        f"[bold]Provenance audit[/]  {rep.records} records, {rep.actions_total} actions, head seq {rep.head_seq}"
    )
    if rep.unanchored:
        console.print(f"[yellow]{rep.unanchored} record(s) written since the last anchor[/]")
    console.print()
    for f in rep.findings:
        console.print(f"  [{_LEVEL_COLOUR[f.level]}]{f.level.upper():<5}[/] {f.code:<26} {f.detail}")
    if rep.breaks:
        console.print("\n[red]chain breaks[/]")
        for b in rep.breaks[:20]:
            console.print(f"  seq {b.seq:<8} {b.kind:<10} {b.detail}")
    console.print(f"\n[{'green' if rep.ok else 'red'}]{'PASS' if rep.ok else 'FAIL'}[/]")
    raise typer.Exit(rep.exit_code)


@prov_app.command("anchor")
def cmd_prov_anchor(
    kind: str = typer.Option("rfc3161", "--kind", help="rfc3161 | opentimestamps | both"),
    url: str = typer.Option("", "--tsa", help="override the TSA endpoint"),
) -> None:
    """Timestamp the current chain head with a party outside this repository."""
    from pf.provenance import anchor as anchor_mod

    picked = ("rfc3161", "opentimestamps") if kind == "both" else (kind,)
    failed = False
    for k in picked:
        if k == "rfc3161":
            a = anchor_mod.stamp_rfc3161(root(), url=url or anchor_mod.DEFAULT_TSA)
        elif k == "opentimestamps":
            a = anchor_mod.stamp_ots(root())
        else:
            console.print(f"[red]unknown anchor kind: {k}[/]")
            raise typer.Exit(2)
        colour = {"ok": "green", "pending": "yellow"}.get(a.status, "red")
        console.print(f"[{colour}]{a.status:<8}[/] {a.kind:<15} seq {a.seq}  {a.path or '-'}")
        if a.detail:
            console.print(f"          [dim]{a.detail}[/]")
        failed = failed or a.status == "failed"
    raise typer.Exit(1 if failed else 0)


@prov_app.command("upgrade")
def cmd_prov_upgrade() -> None:
    """Fetch confirmed Bitcoin attestations for pending OpenTimestamps receipts."""
    from pf.provenance import anchor as anchor_mod

    pending = [a for a in anchor_mod.anchors(root()) if a.kind == "opentimestamps" and a.status == "pending"]
    if not pending:
        console.print("[dim]no pending OpenTimestamps receipts[/]")
        return
    for a in pending:
        ok, detail = anchor_mod.upgrade_ots(root(), a)
        console.print(f"[{'green' if ok else 'yellow'}]seq {a.seq}[/] {detail}")


@prov_app.command("status")
def cmd_prov_status() -> None:
    """Head, anchor coverage, kill-switch state — the one-screen summary."""
    from pf.provenance import anchors, head, is_revoked
    from pf.provenance.ledger import enforcing

    h = head(root())
    console.print(f"[bold]head[/]        seq {h.seq}  {h.hash[:24]}…")
    mode = "yes (unrecordable actions are denied)" if enforcing() else "no (fail-open)"
    console.print(f"[bold]enforcing[/]   {mode}")
    stopped, why = is_revoked(root())
    console.print("[bold]kill switch[/] " + (f"[red]ENGAGED[/] — {why}" if stopped else "clear"))
    good = [a for a in anchors(root()) if a.status in ("ok", "pending")]
    if good:
        last = max(good, key=lambda a: a.seq)
        lag = h.seq - last.seq
        console.print(
            f"[bold]anchored[/]    through seq {last.seq} "
            f"({last.kind}, {last.status})" + (f"  [yellow]{lag} record(s) behind[/]" if lag > 0 else "")
        )
    else:
        console.print("[bold]anchored[/]    [yellow]never[/]")


@prov_app.command("revoke")
def cmd_prov_revoke(
    actor: str = typer.Argument("*", help="actor to stop, or * for all"),
    reason: str = typer.Option("", "--reason", "-r"),
) -> None:
    """Kill switch. A revoked actor is refused at INTENT, before the gate runs."""
    from pf.provenance import revoke

    revoke(root(), actor=actor, reason=reason)
    console.print(
        f"[red]revoked[/] {actor} — agent actions will be refused. Undo with `pf provenance reinstate {actor}`."
    )


@prov_app.command("reinstate")
def cmd_prov_reinstate(actor: str = typer.Argument("*")) -> None:
    """Release the kill switch for an actor."""
    from pf.provenance import reinstate

    reinstate(root(), actor=actor)
    console.print(f"[green]reinstated[/] {actor}")


@prov_app.command("approve")
def cmd_prov_approve(action_id: str = typer.Argument(...), note: str = typer.Option("", "--note", "-m")) -> None:
    """Record human approval for an action held for oversight."""
    from pf.provenance import approve

    entry = approve(root(), action_id, note=note)
    console.print(f"[green]approved[/] {action_id[:12]}… by {entry['approver']}")


@prov_app.command("export")
def cmd_prov_export(
    dest: Path = typer.Argument(..., help="directory to write the bundle to"),
) -> None:
    """Write a self-contained evidence bundle: chain, anchors, and a verifier.

    What an auditor receives. The verifier is stdlib-only and does not import
    this platform, so checking the evidence never requires trusting the system
    that produced it.
    """
    import shutil

    from pf.provenance.chain import chain_dir

    src = chain_dir(root())
    if not src.exists():
        console.print("[red]no ledger to export[/]")
        raise typer.Exit(1)
    dest.mkdir(parents=True, exist_ok=True)

    copied = []
    for name in ("chain.jsonl", "anchors.jsonl", "approvals.jsonl", "revoked.json"):
        p = src / name
        if p.exists():
            shutil.copy2(p, dest / name)
            copied.append(name)
    if (src / "anchors").is_dir():
        shutil.copytree(src / "anchors", dest / "anchors", dirs_exist_ok=True)
        copied.append("anchors/")

    verifier = root() / "platform" / "entrypoints" / "verify_provenance.py"
    if verifier.exists():
        shutil.copy2(verifier, dest / "verify_provenance.py")
        copied.append("verify_provenance.py")

    (dest / "README.md").write_text(
        "# Agent action provenance — evidence bundle\n\n"
        "Every action an AI agent took, in five stages: what it intended, what\n"
        "the policy gate decided, what it executed, how the records are linked,\n"
        "and who attested to when they existed.\n\n"
        "## Check it yourself\n\n"
        "```\npython3 verify_provenance.py .\n```\n\n"
        "Stdlib only. It does not import the platform that produced this bundle:\n"
        "recompute the SHA-256 of each record's canonical JSON, confirm each\n"
        "`prev` matches the previous record's `hash`, and the chain is proved\n"
        "internally consistent without trusting us.\n\n"
        "## Check the timestamps\n\n"
        "The chain alone proves nobody edited the middle. The anchors in\n"
        "`anchors/` prove when the end existed, signed by a party with no stake\n"
        "in this record:\n\n"
        "```\nopenssl ts -verify -digest <head-hash> -in anchors/<n>.tsr "
        "-CAfile <tsa-ca.pem>\nots verify anchors/<n>.head.ots\n```\n\n"
        "`anchors.jsonl` names the head hash each token covers.\n",
        encoding="utf-8",
    )
    copied.append("README.md")

    console.print(f"[green]exported[/] {len(copied)} item(s) to {dest}")
    for c in copied:
        console.print(f"  {c}")


@prov_app.command("sync")
def cmd_prov_sync() -> None:
    """Replay the chain into DuckDB so the UI and SQL can query it.

    The chain is the record; this is a mirror. It is rebuilt from scratch every
    time rather than appended to, because a mirror that has drifted from the
    chain should be replaced by the chain, not reconciled with it.
    """
    from pf import obs
    from pf.provenance import read_all

    records = read_all(root())
    with obs.connect() as con:
        con.execute("""
            CREATE TABLE IF NOT EXISTS provenance_records (
                seq BIGINT PRIMARY KEY, action_id TEXT, stage TEXT,
                ts TIMESTAMP, actor TEXT, session TEXT, "group" TEXT,
                project TEXT, tool TEXT, target TEXT, verdict TEXT,
                status TEXT, payload JSON, prev TEXT, hash TEXT
            );
        """)
        con.execute("DELETE FROM provenance_records")
        for r in records:
            con.execute(
                "INSERT INTO provenance_records VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                [
                    r.seq,
                    r.action_id,
                    r.stage,
                    r.ts,
                    r.actor,
                    r.session,
                    r.group,
                    r.project,
                    r.tool,
                    r.target,
                    r.payload.get("verdict"),
                    r.payload.get("status"),
                    json.dumps(r.payload),
                    r.prev,
                    r.hash,
                ],
            )
    console.print(f"[green]synced[/] {len(records)} record(s) into provenance_records")


# ------------------------------------------------------------------- AIR --
# The command group lives in `pf.air.cli`, not here. This module is already the
# longest in the package, and the AIR surface grows with the catalogue layer
# rather than with the CLI — keeping it beside the code it drives means adding a
# command is one file, the same property `Tool.commands` gives a tool.
from pf.air.cli import air_app  # noqa: E402 — registered after `app` exists

app.add_typer(air_app, name="air")


# ------------------------------------------------------------------ AIDF --
# Runtime AI governance (`pf govern`) and DORA evidence (`pf dora`). Same
# arrangement as AIR: the command groups live in `pf.aidf.cli`, beside the
# engine and the audit they drive, and this module only registers them.
from pf.aidf.cli import dora_app, govern_app  # noqa: E402 — registered after `app` exists

app.add_typer(govern_app, name="govern")
app.add_typer(dora_app, name="dora")


# --------------------------------------------------------------- groups --
# A group is an object with an owner, a lifecycle and a set of promises about
# its data — `pf.groups` says why. These commands are the only way that object
# is meant to be read or moved; everything else in the platform still discovers
# groups by walking the filesystem, so an unmanaged group stays visible rather
# than disappearing from the fleet the moment it lacks a manifest.
group_app = typer.Typer(help="Tenant groups: their manifest, lifecycle and readiness.")
app.add_typer(group_app, name="group")

_LIFECYCLE_COLOUR = {
    "proposed": "dim",
    "provisioned": "cyan",
    "active": "green",
    "suspended": "yellow",
    "offboarding": "magenta",
    "archived": "dim",
    "unmanaged": "red",
    "unknown": "red",
}


def _state(text: str) -> str:
    return f"[{_LIFECYCLE_COLOUR.get(text, 'white')}]{text}[/]"


@group_app.command("list")
def cmd_group_list() -> None:
    """Every group: lifecycle, owner, readiness."""
    from pf import groups

    reports = {r.group: r for r in groups.verify_all(root())}
    t = Table("group", "lifecycle", "tier", "owner", "projects", "score", box=None, pad_edge=False)
    for name in groups.group_names(root()):
        report = reports.get(name)
        n = len(groups.projects_in(root(), name))
        try:
            m = groups.load(root(), name)
            owner, tier, life = m.owner.contact or m.owner.team or "-", m.tier, m.lifecycle
        except groups.GroupError:
            owner, tier, life = "-", "-", "unmanaged"
        score = "-" if report is None or report.error else f"{report.score}/100"
        t.add_row(name, _state(life), tier, escape(owner), str(n), score)
    console.print(t)
    missing = groups.unmanaged(root())
    if missing:
        console.print(f"[yellow]{len(missing)} group(s) with no group.yaml[/]  run `pf bootstrap --all`")


@group_app.command("show")
def cmd_group_show(group: str) -> None:
    """The manifest, as the platform reads it."""
    from pf import groups

    try:
        m = groups.load(root(), group)
    except groups.GroupError as exc:
        console.print(f"[red]{escape(str(exc))}[/]")
        raise typer.Exit(1) from None
    rows = [
        ("lifecycle", m.lifecycle),
        ("tier", m.tier),
        ("domain", m.domain or "-"),
        ("display name", m.display_name or "-"),
        ("owner", f"{m.owner.team or '-'} · {m.owner.contact or 'no contact'}"),
        ("template", f"v{m.template_version}" + (f" (behind v{groups.TEMPLATE_VERSION})" if m.behind_template else "")),
        ("residency", m.data.residency or "-"),
        ("retention", f"{m.data.retention_days} days" if m.data.retention_days else "indefinite"),
        ("erasure SLA", f"{m.data.erasure_sla_days} days" if m.data.erasure_sla_days else "none recorded"),
        ("daily tokens", str(m.daily_tokens) if m.daily_tokens else "platform default"),
        ("runs loops", "yes" if m.runs_loops else "no"),
        ("strict gates", "yes" if m.strict else "no"),
    ]
    for k, v in rows:
        console.print(f"  [dim]{k:14}[/] {escape(str(v))}", soft_wrap=True)
    if m.resources:
        console.print("  [dim]resources[/]")
        for k, v in m.resources.items():
            console.print(f"    [dim]{k:12}[/] {escape(str(v))}", soft_wrap=True)


@group_app.command("verify")
def cmd_group_verify(
    group: str = typer.Argument("", help="one group; omit for all"),
    strict: bool = typer.Option(False, "--strict", help="treat warnings as failures too"),
) -> None:
    """Is this family onboarded? Exits 1 if any check fails.

    The per-project ladder (`pf align`) answers the same question one entity at
    a time. This is the family-level answer, and its severity comes from the
    manifest: a group still being built may be incomplete, one declared `active`
    may not.
    """
    from pf import groups

    reports = [groups.verify(root(), group)] if group else groups.verify_all(root())
    if not reports:
        console.print("[yellow]no groups[/]")
        raise typer.Exit(0)
    bad = 0
    for r in reports:
        if r.error:
            console.print(f"[red]✗[/] [bold]{r.group}[/]  {escape(r.error)}")
            bad += 1
            continue
        mark = "[green]✓[/]" if r.ok else "[red]✗[/]"
        console.print(
            f"{mark} [bold]{r.group}[/]  {_state(r.lifecycle)}  "
            f"{r.score}/100  {len(r.failures)} failing, "
            f"{len(r.warnings)} warning(s)"
        )
        for c in r.checks:
            if c.passed:
                continue
            colour = "red" if c.status == "fail" else "yellow"
            console.print(f"    [{colour}]{c.status:4}[/] {c.name}  [dim]{escape(c.detail)}[/]", soft_wrap=True)
        bad += 1 if (r.failures or (strict and r.warnings)) else 0
    if bad:
        raise typer.Exit(1)


@group_app.command("set-state")
def cmd_group_set_state(group: str, state: str) -> None:
    """Move a group through its lifecycle. Refuses an illegal transition."""
    from pf import groups

    try:
        m = groups.set_lifecycle(root(), group, state)
    except groups.GroupError as exc:
        console.print(f"[red]{escape(str(exc))}[/]")
        raise typer.Exit(1) from None
    console.print(f"[green]✓[/] {group} is now {_state(m.lifecycle)}")
    if m.lifecycle == "active":
        console.print(f"  [dim]strict gates now apply; `pf group verify {group}` must stay clean[/]")
    if m.lifecycle == "offboarding":
        console.print(f"  [dim]next: `pf offboard {group}` for the removal plan[/]")


@app.command("offboard")
def cmd_offboard(
    group: str,
    apply_: bool = typer.Option(False, "--apply", help="remove what the repo owns (needs lifecycle: offboarding)"),
    keep_directory: bool = typer.Option(False, "--keep-directory", help="with --apply, leave groups/<g>/ in place"),
) -> None:
    """What leaving costs. Enumerates first; removes only with --apply.

    The inverse of `pf bootstrap`, which has thirteen "ensure present" steps and
    never had an inverse. Everything a removal misses fails silently, so the
    plan is the product: run it long before anyone leaves, and the gaps it
    reports are the handles that should have been written into `group.yaml`
    while someone still knew them.
    """
    from pf import offboard as off

    p = off.plan(root(), group)
    console.print(f"[bold]{group}[/]  lifecycle: {_state(p.lifecycle)}")
    for blocker in p.blockers:
        console.print(f"  [red]{escape(blocker)}[/]")

    for kind, heading, colour in (
        ("removes", "the repo removes (nothing else will)", "red"),
        ("regenerates", "regenerates once the directory is gone", "green"),
        ("manual", "outside this repo — a human, or it bills forever", "yellow"),
    ):
        rows = p.of(kind)
        if not rows:
            continue
        console.print(f"\n[{colour}]{heading}[/]")
        for item in rows:
            console.print(f"  • {escape(item.what)}")
            if item.detail:
                console.print(f"    [dim]{escape(item.detail)}[/]", soft_wrap=True)

    if not apply_:
        console.print(
            f"\n[dim]nothing was removed. `pf group set-state {group} "
            f"offboarding` then `pf offboard {group} --apply`[/]"
        )
        return

    try:
        removed, stone = off.apply(root(), group, keep_directory=keep_directory)
    except Exception as exc:  # noqa: BLE001 — surfaced, never a traceback
        console.print(f"[red]{escape(str(exc))}[/]")
        raise typer.Exit(1) from None
    console.print(f"\n[green]✓[/] removed {len(removed)} item(s); tombstone at {stone}")
    for r in removed:
        console.print(f"    {escape(r)}")
    console.print("[yellow]The manual list above is still outstanding.[/] Nothing in this repo can remove it.")


_register_tool_commands()


if __name__ == "__main__":
    app()
