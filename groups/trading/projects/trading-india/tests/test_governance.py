"""The governance files data-platform reads are committed and published, so they hold no credential and no person.

`pf dora audit`, `pf air gate` and the loops' notifier read them inside data-platform
(docs/platform.md, "The governance files"). This test keeps them to rule 7 offline: a
webhook is a credential, so `notify.yaml` names environment variables only, and the
accountable owner is the group's team, never an address.
"""

import re
from pathlib import Path

import yaml

PROJECT = Path(__file__).resolve().parents[1]
GROUP = PROJECT.parents[1]
CONTROL = re.compile(r"^AIR-(DET|PREV)-\d+$")
ENV_REF = re.compile(r"^\$\{[A-Z][A-Z0-9_]*\}$")


def _load(path: Path) -> dict:
    return yaml.safe_load(path.read_text(encoding="utf-8")) or {}


def test_notify_channels_name_environment_variables_never_urls():
    channels = _load(GROUP / "notify.yaml")["channels"]
    assert channels.get("default"), "notify.yaml needs a default channel"
    for name, value in channels.items():
        assert ENV_REF.match(str(value)), f"notify.yaml `{name}` must be ${{VAR}}, not {value!r}"


def test_dora_owner_is_the_group_team_not_a_person():
    owner = _load(PROJECT / "governance" / "aidf.yaml")["dora"]["owner"]
    assert owner == _load(GROUP / "group.yaml")["owner"]["team"]
    assert "@" not in owner


def test_air_baselines_are_known_control_ids_with_owned_acceptances():
    group, project = _load(GROUP / "air.yaml"), _load(PROJECT / "air.yaml")
    for doc in (group, project):
        ids = list(doc.get("baseline") or [])
        assert len(ids) == len(set(ids)), "a control is declared twice"
        assert all(CONTROL.match(c) for c in ids), ids
        for a in doc.get("accepted") or []:
            assert a.get("reason") and a.get("owner"), f"acceptance without a reason or owner: {a}"
            assert "@" not in str(a["owner"]), "an acceptance is owned by a team, not an address"
    accepted = {a["control"] for a in project.get("accepted") or []}
    assert not accepted & set(project.get("baseline") or []), "a control is both committed and accepted"


def test_policy_overlay_claims_no_unenforced_policy():
    for policy in _load(PROJECT / "governance" / "policy.yaml").get("policies") or []:
        tightens_inherited = "severity" in policy and "intent" not in policy
        assert policy.get("enforced_by") or tightens_inherited, (
            f"policy {policy.get('id')} declares an obligation nothing enforces")
