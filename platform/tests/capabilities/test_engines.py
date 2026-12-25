"""Rows in through dlt, transformations through dbt — and the code that is not."""

from __future__ import annotations

from pathlib import Path

from pf.runtime.engines import scan_project


def write(d: Path, rel: str, text: str) -> None:
    p = d / rel
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(text)


def kinds(d: Path) -> set[tuple[str, str]]:
    return {(f.kind, f.path) for f in scan_project(d)}


def test_each_bypass_is_named(tmp_path) -> None:
    write(tmp_path, "src/m/sources/raw_dlt.py", "import dlt\np = dlt.pipeline(pipeline_name='x')\n")
    write(tmp_path, "src/m/load.py", "con.execute('INSERT INTO raw.t VALUES (1)')\ndf.to_sql('t', eng)\n")
    write(tmp_path, "src/m/build.py", 'con.execute("CREATE OR REPLACE TABLE marts.x AS SELECT 1")\n')
    write(tmp_path, "scripts/fix.sql", "update marts.x set a = 1;\n")
    assert kinds(tmp_path) == {
        ("dlt-bypassed", "src/m/sources/raw_dlt.py"),
        ("ingest-outside-dlt", "src/m/load.py"),
        ("transform-outside-dbt", "src/m/build.py"),
        ("transform-outside-dbt", "scripts/fix.sql"),
    }


def test_the_platform_runtime_and_dbt_are_not_findings(tmp_path) -> None:
    write(
        tmp_path,
        "src/m/sources/orders.py",
        "from pf.runtime.dlt_runtime import run_source\n# dlt.pipeline( is built for you\n",
    )
    write(tmp_path, "transform/models/marts/x.sql", "create table x as select 1")
    write(tmp_path, "transform/models/py_model.py", "con.execute('CREATE TABLE y AS SELECT 1')")
    write(tmp_path, "tests/test_x.py", "con.execute('INSERT INTO t VALUES (1)')")
    assert kinds(tmp_path) == set()


def test_an_exemption_needs_a_reason(tmp_path) -> None:
    write(
        tmp_path,
        "src/m/a.py",
        "con.execute('CREATE VIEW v AS SELECT 1')  # pf: engine-exempt attach of a sister warehouse\n",
    )
    write(tmp_path, "src/m/b.py", "con.execute('CREATE VIEW v AS SELECT 1')  # pf: engine-exempt\n")
    assert kinds(tmp_path) == {("transform-outside-dbt", "src/m/b.py")}
