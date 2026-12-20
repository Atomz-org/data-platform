"""Blast-radius analysis. The merge gate that makes agentic change safe.

Given a node (or a set of changed dbt nodes), walk the graph downstream and
report every model, metric, dimension, exposure and test that would be affected
— plus the human who owns each exposure, and the recorded decisions (ADRs) the
change re-opens. A decision never changes the severity: it changes what a
reviewer has to read before merging.

Scope is one project. Graphs are per-project and hold no cross-project edges, so
a sister's dependency on a change here is *not* visible: sisters share the group
ontology, not a graph. Cross-entity blast radius has to be assessed in the
`<group>-rollup` project, against its own graph.
"""

from __future__ import annotations

from collections import deque
from collections.abc import Sequence
from dataclasses import dataclass, field
from pathlib import Path

from pf.kg.store import Node, open_graph, open_readable

# Edges that carry impact downstream. `has_column` is walked upward instead, so
# that changing a column implicates its parent model.
DOWNSTREAM_KINDS = {"feeds", "measures", "grouped_by", "tested_by"}
UPWARD_KINDS = {"has_column"}

SEVERITY_ORDER = {"breaking": 0, "review": 1, "safe": 2}


@dataclass
class ImpactReport:
    root: str
    root_kind: str
    models: list[Node] = field(default_factory=list)
    metrics: list[Node] = field(default_factory=list)
    exposures: list[Node] = field(default_factory=list)
    tests: list[Node] = field(default_factory=list)
    dimensions: list[Node] = field(default_factory=list)
    decisions: list[Node] = field(default_factory=list)
    #: OKF bundle pages that document something in this radius, so the change
    #: that lands here is the change that must rebuild them. Like decisions,
    #: never part of the severity: a stale context file is a chore, not a risk
    #: to the warehouse, and `pf tool okf check` is what blocks on it.
    documents: list[str] = field(default_factory=list)
    owners: list[str] = field(default_factory=list)
    severity: str = "safe"

    @property
    def total(self) -> int:
        return len(self.models) + len(self.metrics) + len(self.exposures) + len(self.dimensions)

    def to_dict(self) -> dict:
        def pack(ns: list[Node]) -> list[dict]:
            return [{"id": n.id, "name": n.name, "layer": n.layer, "label": n.label, "props": n.props} for n in ns]

        return {
            "root": self.root,
            "root_kind": self.root_kind,
            "severity": self.severity,
            "total": self.total,
            "owners": self.owners,
            "documents": self.documents,
            "models": pack(self.models),
            "metrics": pack(self.metrics),
            "exposures": pack(self.exposures),
            "tests": pack(self.tests),
            "dimensions": pack(self.dimensions),
            "decisions": pack(self.decisions),
        }

    def _decision_lines(self) -> list[str]:
        if not self.decisions:
            return []
        lines = [f"Decisions to re-read ({len(self.decisions)}):"]
        for n in sorted(self.decisions, key=lambda x: x.name):
            lines.append(f"  • {n.name}" + (f" — {n.label}" if n.label else ""))
        return lines

    def _document_lines(self) -> list[str]:
        if not self.documents:
            return []
        lines = [f"Knowledge bundle pages this stales ({len(self.documents)}):"]
        lines += [f"  • {rel}" for rel in self.documents[:8]]
        if len(self.documents) > 8:
            lines.append(f"  • … and {len(self.documents) - 8} more")
        lines.append("  run `pf tool okf build <group> <project>` and commit the bundle")
        return lines

    def render(self) -> str:
        if self.total == 0:
            safe = f"✅ No downstream dependencies on {self.root}. Safe to change."
            # Safe to change is not the same as consistent with what was decided:
            # a model nothing depends on can still be the one an ADR fixed.
            if not (self.decisions or self.documents):
                return safe
            return "\n".join([safe, "", *self._decision_lines(), *self._document_lines()])

        icon = {"breaking": "⛔", "review": "⚠️ ", "safe": "✅"}[self.severity]
        lines = [
            (
                f"{icon} Changing `{self.root}` ({self.root_kind}) affects "
                f"{self.total} downstream object(s) — severity: {self.severity.upper()}"
            ),
            "",
        ]

        def section(title: str, ns: list[Node]) -> None:
            if not ns:
                return
            lines.append(f"{title} ({len(ns)}):")
            for n in sorted(ns, key=lambda x: x.name):
                suffix = ""
                if n.kind == "Exposure":
                    owner = n.props.get("owner") or "unowned"
                    suffix = f"  ← owner: {owner} <{n.props.get('email') or 'n/a'}>"
                elif n.props.get("grain"):
                    suffix = f"  (grain: {n.props['grain']})"
                lines.append(f"  • {n.name}{suffix}")
            lines.append("")

        section("Models", self.models)
        section("Metrics", self.metrics)
        section("Dimensions", self.dimensions)
        section("Exposures", self.exposures)
        if self.decisions:
            lines += [*self._decision_lines(), ""]
        if self.documents:
            lines += [*self._document_lines(), ""]
        if self.tests:
            lines.append(f"Tests that will re-run: {len(self.tests)}")
            lines.append("")
        if self.exposures:
            lines.append("Notify the exposure owners above before merging.")
        return "\n".join(lines).rstrip()


def _classify(report: ImpactReport) -> str:
    if report.exposures or report.metrics:
        return "breaking"
    if report.models:
        return "review"
    return "safe"


def impact_of(graph_path: str | Path, node_id: str, max_depth: int = 12) -> ImpactReport:
    """Walk downstream from `node_id` and collect everything that depends on it.

    Reads the built graph, else the committed `kg/graph.json` (`open_readable`),
    so a checkout that never ran `pf kg build` still gets a blast radius.
    """
    with open_readable(graph_path) as g:
        root = g.node(node_id)
        if root is None:
            raise KeyError(f"node '{node_id}' not in graph")

        seen: set[str] = {node_id}
        q: deque[tuple[str, int]] = deque([(node_id, 0)])
        collected: list[Node] = []

        while q:
            cur, d = q.popleft()
            if d >= max_depth:
                continue
            # a column's parent model is implicated
            for e in g.in_edges(cur):
                if e.kind in UPWARD_KINDS and e.src not in seen:
                    seen.add(e.src)
                    n = g.node(e.src)
                    if n:
                        collected.append(n)
                        q.append((e.src, d + 1))
            for e in g.out_edges(cur):
                if e.kind in DOWNSTREAM_KINDS and e.dst not in seen:
                    seen.add(e.dst)
                    n = g.node(e.dst)
                    if n:
                        collected.append(n)
                        q.append((e.dst, d + 1))

        report = ImpactReport(root=node_id, root_kind=root.kind)
        for n in collected:
            match n.kind:
                case "Model":
                    report.models.append(n)
                case "Metric":
                    report.metrics.append(n)
                case "Exposure":
                    report.exposures.append(n)
                case "Test":
                    report.tests.append(n)
                case "Dimension":
                    report.dimensions.append(n)

        # A decision is upstream of what it governs, so the downstream walk never
        # reaches one. Ask every implicated node, the root included, who decided
        # about it instead.
        decided: dict[str, Node] = {}
        for nid in seen:
            for e in g.in_edges(nid):
                if e.kind == "decides" and e.src not in decided:
                    n = g.node(e.src)
                    if n:
                        decided[e.src] = n
        report.decisions = sorted(decided.values(), key=lambda n: n.name)

        report.documents = _documents(graph_path, [root, *collected])
        report.owners = sorted(
            {f"{n.props.get('owner')} <{n.props.get('email')}>" for n in report.exposures if n.props.get("owner")}
        )
        report.severity = _classify(report)
        return report


def _documents(graph_path: str | Path, nodes: list[Node]) -> list[str]:
    """The bundle pages that document these nodes, by asking the filesystem.

    Derived rather than stored on the node: the graph is built before the bundle
    is projected from it, so a path written into a node would be one build
    behind on the day a project gains its first model. A stat cannot be stale.
    """
    from pf.projections.okf import page_rel

    pdir = Path(graph_path).parent.parent
    out = {rel for n in nodes if (rel := page_rel(n.kind, n.name)) and (pdir / rel).is_file()}
    return sorted(out)


def impact_of_many(graph_path: str | Path, node_ids: list[str]) -> ImpactReport:
    """Union impact across several changed nodes (e.g. `dbt ls -s state:modified`)."""
    merged = ImpactReport(root=", ".join(node_ids), root_kind="ChangeSet")
    seen: set[str] = set()
    for nid in node_ids:
        try:
            r = impact_of(graph_path, nid)
        except KeyError:
            continue
        for attr in ("models", "metrics", "exposures", "tests", "dimensions", "decisions"):
            for n in getattr(r, attr):
                if n.id in seen:
                    continue
                seen.add(n.id)
                getattr(merged, attr).append(n)
        merged.documents = sorted(set(merged.documents) | set(r.documents))
    merged.decisions.sort(key=lambda n: n.name)
    merged.owners = sorted(
        {f"{n.props.get('owner')} <{n.props.get('email')}>" for n in merged.exposures if n.props.get("owner")}
    )
    merged.severity = _classify(merged)
    return merged


class GateNotExercised(Exception):
    """The graph cannot answer the question the gate was asked."""


def gate(
    graph_path: str | Path, node_ids: list[str], fail_on: str = "breaking", decisions: Sequence[str] = ()
) -> tuple[int, str]:
    """CI entry point. Returns (exit_code, rendered_report).

    Raises `GateNotExercised` when the graph holds no models at all. That graph
    is what `pf kg build` produces from a project whose dbt manifest was never
    parsed, and every blast-radius query over it comes back empty — so the gate
    reports "safe to change" for a change it could not see, and passes. A gate
    that cannot answer has to say so; a green tick that means "found nothing"
    is worse than no gate, because it is trusted.

    `decisions` are the decision records (`decisions/*.md`) the same change adds
    or edits. A radius at or above `fail_on` blocks *unless* the change carries
    one: a mart that feeds a metric is "breaking" to touch by definition, so a
    gate with no way through stops every intentional change to a mart with
    consumers — a rename, a conformed column set — and gets switched off.
    The way through is the platform's own: write down why. The report is
    still printed in full and the owners are still named; what changes is that
    the reviewer has a decision to read instead of a red job to override.
    """
    with open_graph(graph_path, read_only=True) as g:
        if not g.counts().get("Model"):
            raise GateNotExercised(
                f"{graph_path} holds no models — the dbt manifest was never "
                f"parsed, so a blast radius cannot be computed. Run "
                f"`pf kg build` (which parses first) before gating."
            )
    report = impact_of_many(graph_path, node_ids)
    threshold = SEVERITY_ORDER[fail_on]
    code = 1 if SEVERITY_ORDER[report.severity] <= threshold and report.total else 0
    rendered = report.render()
    decided = [Path(d).name for d in decisions if d and Path(d).name.lower() != "readme.md"]
    if code and decided:
        rendered += (
            "\n\nDecided in this change: "
            + ", ".join(sorted(decided))
            + "\nThe blast radius above is acknowledged by a decision record, "
            "so the gate reports rather than blocks. Read the decision; "
            "notify the owners."
        )
        code = 0
    return code, rendered
