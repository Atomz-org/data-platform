"""The dlt contract is where the ontology starts: every resource of every source, as declared.

`contracts/annotations.yaml` feeds `pf check`, `tst ontology validate` and the knowledge
graph's Source, Table and Column nodes. A contract missing a source breaks the chain from
extraction to the marts without any other check noticing.
"""

import yaml
from trading_india import pipeline
from trading_india.sources import SOURCE_MODULES


def test_committed_contract_is_a_fresh_export(tmp_path):
    fresh = pipeline.export_contract(tmp_path / "annotations.yaml").read_text(encoding="utf-8")
    assert fresh == pipeline.CONTRACT.read_text(encoding="utf-8"), (
        "contracts/annotations.yaml is stale: run `uv run tst run --stages ingest` and commit it")


def test_contract_covers_every_source_module(tmp_path):
    data = yaml.safe_load(pipeline.export_contract(tmp_path / "annotations.yaml").read_text())
    assert {r["source"] for r in data["resources"]} == {m.rsplit(".", 1)[-1] for m in SOURCE_MODULES}
