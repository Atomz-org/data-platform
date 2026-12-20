"""A checkout that never ran `pf kg build` still has a graph to ask.

`kg/graph.duckdb` is gitignored, so a fresh clone or a new worktree — where an
agent is most likely to be working — has none. The MCP graph tools and the
hook's blast radius read only that file, so they answered nothing there: the
hook printed "NO BLAST RADIUS CHECKED" for every model edit, and the first
`kg_search` quietly created an empty database, after which the hook computed a
blast radius of zero and said nothing at all.

`kg/graph.json` is the same graph, committed beside it. These tests pin that
the readers answer from it when the database is absent, answer the same as the
database would, and never create a file to do so.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from pf.kg.impact import impact_of
from pf.kg.query import kg_neighbors, kg_search
from pf.kg.store import Edge, Node, graph_source, open_graph, open_readable

NODES = [
    Node("model:fct_revenue", "Model", "fct_revenue", layer="marts"),
    Node("metric:revenue", "Metric", "revenue"),
    Node("exposure:board_pack", "Exposure", "board_pack", props={"owner": "finance"}),
]
EDGES = [
    Edge("model:fct_revenue", "metric:revenue", "measures"),
    Edge("metric:revenue", "exposure:board_pack", "feeds"),
]


def _export(kg: Path, nodes: list[Node] = NODES, edges: list[Edge] = EDGES) -> None:
    kg.mkdir(parents=True, exist_ok=True)
    payload = {
        "nodes": [vars(n) for n in nodes],
        "edges": [vars(e) for e in edges],
    }
    (kg / "graph.json").write_text(json.dumps(payload), encoding="utf-8")


def _built(kg: Path, nodes: list[Node] = NODES, edges: list[Edge] = EDGES) -> Path:
    kg.mkdir(parents=True, exist_ok=True)
    db = kg / "graph.duckdb"
    with open_graph(db) as g:
        g.reset()
        g.add_nodes(nodes)
        g.add_edges(edges)
    return db


def test_the_source_is_named(tmp_path: Path) -> None:
    db = tmp_path / "kg" / "graph.duckdb"
    assert graph_source(db) is None
    _export(tmp_path / "kg")
    assert graph_source(db) == "committed"
    _built(tmp_path / "kg")
    assert graph_source(db) == "built"


def test_the_committed_export_answers_when_nothing_was_built(tmp_path: Path) -> None:
    _export(tmp_path / "kg")
    db = tmp_path / "kg" / "graph.duckdb"
    with open_readable(db) as g:
        assert g.node("model:fct_revenue") is not None
        assert [e.dst for e in g.out_edges("model:fct_revenue")] == ["metric:revenue"]
    assert not db.exists(), "reading must never create the database"


def test_the_built_graph_wins_when_both_exist(tmp_path: Path) -> None:
    _export(tmp_path / "kg", nodes=[Node("model:stale", "Model", "stale")], edges=[])
    db = _built(tmp_path / "kg")
    with open_readable(db) as g:
        assert g.node("model:fct_revenue") is not None
        assert g.node("model:stale") is None


def test_with_neither_the_read_is_empty_and_creates_nothing(tmp_path: Path) -> None:
    db = tmp_path / "kg" / "graph.duckdb"
    with open_readable(db) as g:
        assert list(g.nodes()) == []
    assert not db.exists()
    assert not db.parent.exists()


def test_search_and_neighbours_answer_from_the_export(tmp_path: Path) -> None:
    _export(tmp_path / "kg")
    db = tmp_path / "kg" / "graph.duckdb"
    assert "fct_revenue" in kg_search(db, "revenue")
    assert "revenue" in kg_neighbors(db, "model:fct_revenue")
    assert not db.exists()


def test_a_blast_radius_reads_the_same_from_either_source(tmp_path: Path) -> None:
    """The export is the same graph; the verdict must not depend on which was read."""
    committed = tmp_path / "committed" / "kg"
    built = tmp_path / "built" / "kg"
    _export(committed)
    _built(built)
    a = impact_of(committed / "graph.duckdb", "model:fct_revenue")
    b = impact_of(built / "graph.duckdb", "model:fct_revenue")
    assert (a.severity, a.total) == (b.severity, b.total) == ("breaking", 2)
    assert {n.id for n in a.exposures} == {n.id for n in b.exposures} == {"exposure:board_pack"}


def test_an_unknown_node_is_still_an_error(tmp_path: Path) -> None:
    _export(tmp_path / "kg")
    with pytest.raises(KeyError):
        impact_of(tmp_path / "kg" / "graph.duckdb", "model:nope")


def test_the_mcp_tools_say_when_there_is_no_graph_at_all(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """An empty answer reads as "nothing depends on it"; with no graph, say so instead."""
    from pf.mcp import server

    proj = tmp_path / "groups" / "g" / "projects" / "p"
    (tmp_path / "groups" / "g" / "ontology").mkdir(parents=True)
    proj.mkdir(parents=True)
    monkeypatch.setenv("PF_PROJECT_DIR", str(proj))
    for answer in (
        server.kg_search_tool("revenue"),
        server.kg_neighbors_tool("model:fct_revenue"),
        server.impact_analysis("model:fct_revenue"),
    ):
        assert "No knowledge graph for g/p" in answer
    assert not (proj / "kg" / "graph.duckdb").exists()

    _export(proj / "kg")
    assert "fct_revenue" in server.kg_search_tool("revenue")
