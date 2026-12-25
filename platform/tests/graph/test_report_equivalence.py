"""`pf report equivalence`: the compiled report queries against the definitions.

The report compiles metrics to SQL itself, and MetricFlow reads the same yml.
When the two disagree, a page shows a number `pf ask` would not, and the build
and the audit both pass. What is pinned here: real drift is caught (a dropped
filter, a missing day, a series finer than a day for a metric no page may
re-aggregate); summation noise is not drift; a metric neither side can compute
is reported, not silently passed or failed; and MetricFlow only runs once the
warehouse connection is closed, because mf opens the same file.

The oracle in these tests is hand-written SQL, independent of the compiler, so
it stands in for MetricFlow without sharing any code with what it checks.
"""

from __future__ import annotations

import json
import subprocess
from contextlib import contextmanager
from pathlib import Path

import duckdb
import pytest
from pf import cli
from pf.projections import equivalence, evidence
from pf.runtime import dbt_runtime
from pf.runtime.warehouse import Warehouse
from typer.testing import CliRunner

GROUP, PROJECT = "demo", "demo-co"

# Day 1 has two customers and a void row; day 2 has one customer twice, so a
# distinct count and a row count disagree.
ROWS = [
    ("p1", "2026-01-01 09:00", "c1", "ok", 10.0),
    ("p2", "2026-01-01 15:00", "c2", "ok", 20.0),
    ("p3", "2026-01-01 18:00", "c2", "void", 30.0),
    ("p4", "2026-01-02 10:00", "c3", "ok", 50.0),
    ("p5", "2026-01-02 11:00", "c3", "ok", 70.0),
    ("p6", "2026-01-03 12:00", "c1", "void", 5.0),
]

TABLE = "main_marts.fct_payments"
#: The definitions, written out by hand.
TRUTH = {
    "revenue": "sum(amount) filter (where status = 'ok')",
    "volume": "sum(amount)",
    "payments": "count(payment_id)",
    "avg_amount": "avg(amount)",
    "ok_share": "sum(amount) filter (where status = 'ok') / sum(amount)",
    "customers": "count(distinct customer_id)",
    "revenue_alias": "sum(amount) filter (where status = 'ok')",
}


def _measure(name: str, agg: str, expr: str) -> dict:
    return {"name": name, "agg": agg, "expr": expr}


def _metric(name: str, kind: str, flt: str | None = None, **tp) -> dict:
    where = {"where_filters": [{"where_sql_template": flt}]} if flt else None
    return {"name": name, "type": kind, "label": name, "filter": where, "type_params": tp}


def _manifest(time_col: str = "paid_on") -> dict:
    return {
        "semantic_models": [
            {
                "name": "payments",
                "node_relation": {"alias": "fct_payments", "schema_name": "main_marts"},
                "defaults": {"agg_time_dimension": time_col},
                "dimensions": [{"name": time_col, "type": "time"}, {"name": "status", "type": "categorical"}],
                "measures": [
                    _measure("amount_total", "sum", "amount"),
                    _measure("payment_rows", "count", "payment_id"),
                    _measure("amount_mean", "average", "amount"),
                    _measure("customer_ids", "count_distinct", "customer_id"),
                ],
            }
        ],
        "metrics": [
            _metric("revenue", "simple", "{{ Dimension('payment__status') }} = 'ok'", measure={"name": "amount_total"}),
            _metric("volume", "simple", measure={"name": "amount_total"}),
            _metric("payments", "simple", measure={"name": "payment_rows"}),
            _metric("avg_amount", "simple", measure={"name": "amount_mean"}),
            _metric("ok_share", "ratio", numerator={"name": "revenue"}, denominator={"name": "volume"}),
            _metric("customers", "simple", measure={"name": "customer_ids"}),
            _metric("revenue_alias", "derived", metrics=[{"name": "revenue"}], expr="revenue"),
            _metric(
                "revenue_mom",
                "derived",
                metrics=[
                    {"name": "revenue", "alias": "r"},
                    {"name": "revenue", "alias": "r_prev", "offset_window": {"count": 1, "granularity": "month"}},
                ],
                expr="(r - r_prev) / nullif(r_prev, 0)",
            ),
        ],
    }


@pytest.fixture()
def project(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    monkeypatch.delenv("PF_MOTHERDUCK_DATABASE", raising=False)
    monkeypatch.delenv("PF_MOTHERDUCK_DB", raising=False)
    root = tmp_path / PROJECT
    _write_manifest(root, _manifest())
    path = Warehouse.for_project(root, GROUP, PROJECT).ensure_dir()
    con = duckdb.connect(str(path))
    con.execute("create schema main_marts")
    con.execute(
        f"create table {TABLE} (payment_id varchar, paid_at timestamp, "
        "customer_id varchar, status varchar, amount double)"
    )
    con.executemany(f"insert into {TABLE} values (?, ?, ?, ?, ?)", ROWS)
    con.execute(f"alter table {TABLE} add column paid_on date")
    con.execute(f"update {TABLE} set paid_on = cast(paid_at as date)")
    con.close()
    return root


def _write_manifest(root: Path, manifest: dict) -> None:
    target = root / "transform" / "target"
    target.mkdir(parents=True, exist_ok=True)
    (target / "semantic_manifest.json").write_text(json.dumps(manifest))


def _truth(root: Path, time_col: str = "paid_on") -> equivalence.Oracle:
    path = Warehouse.for_project(root, GROUP, PROJECT).path

    def ask(metric: str) -> equivalence.Series:
        con = duckdb.connect(str(path), read_only=True)
        try:
            rows = con.execute(
                f"select cast({time_col} as date), {TRUTH[metric]} from {TABLE} group by 1 order by 1"
            ).fetchall()
        finally:
            con.close()
        # MetricFlow drops a day a filter leaves empty; so does this.
        return {str(d): float(v) for d, v in rows if v is not None}

    return ask


def _check(root: Path, oracle: equivalence.Oracle | None = None, **kw) -> equivalence.Report:
    return equivalence.check(root, GROUP, PROJECT, oracle=oracle or _truth(root), **kw)


def _result(report: equivalence.Report, metric: str) -> equivalence.MetricResult:
    return next(r for r in report.results if r.metric == metric)


# ---------------------------------------------------------------- match ----
def test_every_rendered_metric_matches_an_independent_definition(project) -> None:
    r = _check(project)
    assert {x.metric: x.status for x in r.results} == dict.fromkeys(TRUTH, "match")
    assert r.skipped == ["revenue_mom"], "an offset metric is MetricFlow's alone"
    assert _result(r, "volume").days == 3
    assert _result(r, "revenue").days == 2, "day 3 has no ok rows"
    assert r.ok(strict=True)


def test_summation_noise_is_not_a_mismatch(project) -> None:
    truth = _truth(project)

    def noisy(metric: str) -> equivalence.Series:
        return {d: v * (1 + 1e-12) for d, v in truth(metric).items()}

    assert _check(project, noisy).ok()


# ------------------------------------------------------------ mismatch ----
def test_a_compiler_that_drops_a_filter_is_caught(project, monkeypatch) -> None:
    monkeypatch.setattr(evidence, "translate_filter", lambda f: "")
    r = _check(project)
    rev = _result(r, "revenue")
    assert rev.status == "mismatch"
    assert {d.day: (d.compiled, d.oracle) for d in rev.diffs} == {
        "2026-01-01": (60.0, 30.0),
        "2026-01-03": (5.0, None),
    }
    assert "1 day(s) differ" in rev.reason
    assert "1 day(s) valued only by the compiled query" in rev.reason
    assert _result(r, "volume").status == "match", "an unfiltered metric is unaffected"
    assert not r.ok()


def test_a_day_only_metricflow_has_is_a_mismatch(project) -> None:
    truth = _truth(project)

    def padded(metric: str) -> equivalence.Series:
        out = truth(metric)
        if metric == "volume":
            out["2026-01-04"] = 0.0  # a metric filled to the time spine
        return out

    vol = _result(_check(project, padded), "volume")
    assert vol.status == "mismatch"
    assert vol.reason == "1 day(s) valued only by MetricFlow"
    assert vol.diffs == [equivalence.Diff("2026-01-04", None, 0.0)]


def test_a_one_percent_difference_is_a_mismatch(project) -> None:
    truth = _truth(project)

    def off(metric: str) -> equivalence.Series:
        return {d: v * 1.01 for d, v in truth(metric).items()}

    r = _check(project, off)
    assert not r.by_status("match")
    assert not r.ok()


def test_a_series_finer_than_a_day_cannot_hide(project) -> None:
    """On a timestamp, a sum still rolls up to the day the way a page rolls it;
    a distinct count cannot, so the compiled rows are not MetricFlow's rows."""
    _write_manifest(project, _manifest(time_col="paid_at"))
    r = _check(project, _truth(project, time_col="paid_at"))
    assert _result(r, "volume").status == "match"
    cust = _result(r, "customers")
    assert cust.status == "mismatch"
    assert "below day grain on 2 day(s)" in cust.reason


# ---------------------------------------------------------- unverified ----
def test_what_mf_cannot_answer_is_unverified_not_failed(project) -> None:
    truth = _truth(project)

    def flaky(metric: str) -> equivalence.Series:
        if metric == "customers":
            raise equivalence.OracleError("mf query exited 1: boom")
        return truth(metric)

    r = _check(project, flaky)
    cust = _result(r, "customers")
    assert (cust.status, cust.reason) == ("unverified", "mf query exited 1: boom")
    assert r.ok(), "could-not-run is reported, not failed"
    assert not r.ok(strict=True)


def test_a_compiled_query_that_cannot_run_is_unverified(project) -> None:
    m = _manifest()
    m["semantic_models"][0]["node_relation"]["alias"] = "fct_missing"
    _write_manifest(project, m)
    r = _check(project, lambda metric: pytest.fail("mf asked about an unrunnable query"))
    assert {x.status for x in r.results} == {"unverified"}
    assert all(x.reason.startswith("compiled query failed") for x in r.results)


def test_mf_runs_only_after_the_warehouse_is_released(project, monkeypatch) -> None:
    held = {"open": False}
    real = Warehouse.connect

    @contextmanager
    def tracked(self, read_only: bool = False):
        with real(self, read_only=read_only) as con:
            held["open"] = True
            try:
                yield con
            finally:
                held["open"] = False

    monkeypatch.setattr(Warehouse, "connect", tracked)
    truth = _truth(project)

    def oracle(metric: str) -> equivalence.Series:
        assert not held["open"], "mf would find the DuckDB file locked"
        return truth(metric)

    assert _check(project, oracle).ok()


# ------------------------------------------------------------- refusals ----
def test_without_a_manifest_or_a_warehouse_it_refuses(tmp_path, project) -> None:
    with pytest.raises(equivalence.EquivalenceError, match=r"semantic_manifest\.json"):
        equivalence.check(tmp_path / "empty", GROUP, PROJECT, oracle=_truth(project))
    Warehouse.for_project(project, GROUP, PROJECT).path.unlink()
    with pytest.raises(equivalence.EquivalenceError, match="pf seed demo demo-co"):
        _check(project)


def test_named_metrics_only_and_an_unknown_name_refuses(project) -> None:
    r = _check(project, metrics=["revenue", "revenue_mom"])
    assert [x.metric for x in r.results] == ["revenue"]
    assert r.skipped == ["revenue_mom"]
    with pytest.raises(equivalence.EquivalenceError, match="no such metric: nope"):
        _check(project, metrics=["nope"])


# ----------------------------------------------------------- mf oracle ----
def _fake_mf(csv_text: str | None, returncode: int = 0, stderr: str = ""):
    calls: list[tuple[str, ...]] = []

    def mf(project_dir, *args, timeout: int = 300):
        calls.append(args)
        if csv_text is not None:
            Path(args[args.index("--csv") + 1]).write_text(csv_text, encoding="utf-8")
        return subprocess.CompletedProcess(["mf", *args], returncode, "", stderr)

    return mf, calls


def test_the_mf_oracle_reads_metricflow_csv_at_day_grain(tmp_path, monkeypatch) -> None:
    mf, calls = _fake_mf("metric_time__day,revenue\n2026-01-01 00:00:00,30.0\n2026-01-02 00:00:00,\n")
    monkeypatch.setattr(dbt_runtime, "mf", mf)
    series = equivalence.mf_oracle(tmp_path)("revenue")
    assert series == {"2026-01-01": 30.0, "2026-01-02": None}
    args = calls[0]
    assert args[:3] == ("query", "--metrics", "revenue")
    assert args[args.index("--group-by") + 1] == "metric_time__day"
    out = Path(args[args.index("--csv") + 1])
    assert out.parent == tmp_path / "transform" / "target" / "equivalence", (
        "written under the gitignored target/, never outside the checkout"
    )


def test_a_failing_mf_is_an_oracle_error(tmp_path, monkeypatch) -> None:
    mf, _ = _fake_mf(None, returncode=1, stderr="noise\nMetric not found: revenue")
    monkeypatch.setattr(dbt_runtime, "mf", mf)
    with pytest.raises(equivalence.OracleError, match="exited 1: Metric not found"):
        equivalence.mf_oracle(tmp_path)("revenue")
    mf, _ = _fake_mf("metric_time__day,other\n2026-01-01,1\n")
    monkeypatch.setattr(dbt_runtime, "mf", mf)
    with pytest.raises(equivalence.OracleError, match="no metric_time/revenue"):
        equivalence.mf_oracle(tmp_path)("revenue")


# ------------------------------------------------------------------ cli ----
def _cli(project: Path, monkeypatch, *args: str):
    monkeypatch.setattr(cli, "pdir", lambda g, p: project)
    monkeypatch.setattr(equivalence, "mf_oracle", lambda root: _truth(project))
    return CliRunner().invoke(cli.app, ["report", "equivalence", GROUP, PROJECT, *args])


def test_cli_exits_zero_when_equivalent(project, monkeypatch) -> None:
    res = _cli(project, monkeypatch)
    assert res.exit_code == 0, res.output
    assert "7 match · 0 mismatch" in res.output
    assert "MetricFlow only, not compiled: revenue_mom" in res.output


def test_cli_exits_one_on_drift_and_reports_json(project, monkeypatch) -> None:
    monkeypatch.setattr(evidence, "translate_filter", lambda f: "")
    res = _cli(project, monkeypatch, "--json")
    assert res.exit_code == 1
    payload = json.loads(res.output)
    assert payload["ok"] is False
    assert payload["counts"]["mismatch"] >= 1


def test_cli_exits_two_when_it_cannot_run(tmp_path, monkeypatch) -> None:
    res = _cli(tmp_path / "nothing", monkeypatch)
    assert res.exit_code == 2
    assert "semantic_manifest.json" in res.output


def test_the_report_map_names_the_gate(tmp_path) -> None:
    """An agent working in `reporting/` reads its HARNESS.md, not this module."""
    from pf import harnessmap

    (tmp_path / "groups" / "demo" / "projects" / "demo-co" / "reporting").mkdir(parents=True)
    page = harnessmap.render_report(harnessmap.gather_report(tmp_path, "demo", "demo-co"))
    assert "`pf report equivalence demo demo-co`" in page
