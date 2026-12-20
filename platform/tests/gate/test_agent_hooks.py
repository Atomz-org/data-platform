"""One gate, every harness: the adapters reach the same core and say "no" in
each harness's own dialect.

  parity              the same action gets the same verdict from every harness
                        with an adapter. A tool whose adapter drifted would be
                        gated in name only. Each harness's module adds its
                        payload to `SAMPLES`; the tests below grow with it.

  permissions are     `.claude/settings.json`'s deny/ask lists reach the tools
    a source            that do not read that file, resolved the way Claude
                        resolves them, from the directory holding `.claude/`.

  never fail closed   malformed stdin, an unknown harness, an unknown event —
                        allow, silently.
"""

from __future__ import annotations

import json
import shutil
from collections.abc import Callable
from pathlib import Path

import pytest
from conftest import REPO_ROOT
from pf import agenthook, harness_adapters
from pf.agenthook import BASH, EDIT, READ, WRITE, Call, Rule, bypasses_hooks, command_matches, path_matches
from pf.harness_adapters import patch_paths, run


@pytest.fixture
def repo(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """A repo shape with the real gate.yaml and permissions, and provenance off."""
    (tmp_path / "platform").mkdir()
    (tmp_path / "groups" / "acme" / "projects" / "acme-eu" / ".claude").mkdir(parents=True)
    (tmp_path / "groups" / "acme" / "ontology").mkdir()
    shutil.copy(REPO_ROOT / "gate.yaml", tmp_path / "gate.yaml")
    (tmp_path / ".claude").mkdir()
    shutil.copy(REPO_ROOT / ".claude" / "settings.json", tmp_path / ".claude" / "settings.json")
    shutil.copy(
        REPO_ROOT / "groups" / "acme" / "projects" / "acme-eu" / ".claude" / "settings.json",
        tmp_path / "groups" / "acme" / "projects" / "acme-eu" / ".claude" / "settings.json",
    )
    monkeypatch.setenv("PF_NOTIFY", "0")
    monkeypatch.delenv("CURSOR_VERSION", raising=False)
    monkeypatch.delenv("CURSOR_PROJECT_DIR", raising=False)
    # Provenance is the real ledger's business; here it must not write one.
    monkeypatch.setattr(agenthook, "_record_execution", lambda *a, **k: None)
    import pf.provenance.ledger as prov

    monkeypatch.setattr(prov, "intent", lambda *a, **k: (_ for _ in ()).throw(RuntimeError("off")))
    return tmp_path


# ------------------------------------------------------------- the payloads --
#: Per harness: (tool, root, target) → what that harness sends for "write
#: `target`" (tool="edit") or "run `target`" (tool="bash"), in its own shape.
SAMPLES: dict[str, Callable[[str, Path, str], dict]] = {
    "claude": lambda tool, root, t: (
        {"tool_name": "Write", "tool_input": {"file_path": str(root / t)}, "cwd": str(root)}
        if tool == "edit"
        else {"tool_name": "Bash", "tool_input": {"command": t}, "cwd": str(root)}
    ),
    # Every Codex edit is an apply_patch, its envelope in `command`.
    "codex": lambda tool, root, t: (
        {
            "hook_event_name": "PreToolUse",
            "tool_name": "apply_patch",
            "tool_input": {"command": f"*** Begin Patch\n*** Add File: {t}\n+x\n*** End Patch\n"},
            "tool_use_id": "call_1",
            "cwd": str(root),
            "session_id": "s",
        }
        if tool == "edit"
        else {"tool_name": "Bash", "tool_input": {"command": t}, "cwd": str(root), "session_id": "s"}
    ),
    "gemini": lambda tool, root, t: (
        {"tool_name": "write_file", "tool_input": {"file_path": str(root / t), "content": "x"}, "cwd": str(root)}
        if tool == "edit"
        else {"tool_name": "run_shell_command", "tool_input": {"command": t}, "cwd": str(root)}
    ),
    # Copilot CLI, camelCase: `toolArgs` is a JSON *string*.
    "copilot": lambda tool, root, t: (
        {"toolName": "create", "toolArgs": json.dumps({"path": str(root / t), "file_text": "x"}), "cwd": str(root)}
        if tool == "edit"
        else {"toolName": "bash", "toolArgs": json.dumps({"command": t}), "cwd": str(root)}
    ),
    "cursor": lambda tool, root, t: {
        "hook_event_name": "preToolUse",
        "tool_name": "Write" if tool == "edit" else "Shell",
        "tool_input": {"file_path": str(root / t)} if tool == "edit" else {"command": t},
        "conversation_id": "c",
        "workspace_roots": [str(root)],
    },
    # What the plugin forwards: OpenCode's tool id, args, callID.
    "opencode": lambda tool, root, t: (
        {"tool": "write", "args": {"filePath": str(root / t), "content": "x"}, "callID": "c1", "cwd": str(root)}
        if tool == "edit"
        else {"tool": "bash", "args": {"command": t}, "callID": "c2", "cwd": str(root)}
    ),
    # Junie's names are Claude's.
    "junie": lambda tool, root, t: (
        {"tool_name": "Write", "tool_input": {"file_path": str(root / t)}, "cwd": str(root)}
        if tool == "edit"
        else {"tool_name": "Bash", "tool_input": {"command": t}, "cwd": str(root)}
    ),
}

#: Harnesses that prompt a person themselves from generated rules, so their
#: hook stands aside on an `ask` — the rendered rule is checked instead.
NATIVE_ASK = {"codex", "opencode"}


def denied(out: tuple[str, str, int]) -> bool:
    stdout, _stderr, code = out
    if code == 2:
        return True
    try:
        d = json.loads(stdout or "{}")
    except json.JSONDecodeError:
        return False
    hso = d.get("hookSpecificOutput") or {}
    return (
        d.get("permission") == "deny"
        or d.get("permissionDecision") == "deny"
        or d.get("decision") in ("deny", "block")
        or hso.get("permissionDecision") == "deny"
    )


def test_every_adapter_has_a_sample() -> None:
    """A harness with an adapter and no sample is a harness no test gates."""
    assert set(harness_adapters.ADAPTERS) == set(SAMPLES)


# ------------------------------------------------------------------ parity --
@pytest.mark.parametrize("harness", sorted(SAMPLES))
@pytest.mark.parametrize(
    "tool,target,expect_deny",
    [
        ("edit", ".env", True),  # gate.yaml denylist
        ("edit", "platform/src/pf/x.py", False),
        ("bash", "git commit --no-verify -m x", True),
        ("bash", 'git commit -m "never use --no-verify"', False),
        ("bash", "uv run pytest", False),
    ],
)
def test_every_harness_gets_the_same_verdict(
    repo: Path, harness: str, tool: str, target: str, expect_deny: bool
) -> None:
    out = run(harness, "pre", json.dumps(SAMPLES[harness](tool, repo, target)))
    assert denied(out) is expect_deny, f"{harness}: {out}"


def test_settings_permissions_reach_the_harnesses_that_do_not_read_them(repo: Path) -> None:
    """`Edit(vendor/**)` is in `.claude/settings.json`. Claude applies it
    itself; for everyone else the core does, from the same file."""
    for h in sorted(SAMPLES):
        if h == "claude":
            continue
        out = run(h, "pre", json.dumps(SAMPLES[h]("edit", repo, "vendor/ecc/x.py")))
        assert denied(out), f"{h} wrote under vendor/: {out}"


def test_ask_rules_never_pass_silently(repo: Path) -> None:
    """`Bash(git push:*)` asks a person. A harness that can ask from a hook
    asks; one that cannot refuses; one that prompts natively is handed the
    rule — none lets it through unasked."""
    from pf import harness

    t = harness.targets(repo)
    for h in sorted(SAMPLES):
        if h == "claude":
            continue
        out = run(h, "pre", json.dumps(SAMPLES[h]("bash", repo, "git push origin main")))
        if h in NATIVE_ASK:
            assert out == ("", "", 0), h
            assert any("git push" in body for rel, body in t.items() if f".{h}" in rel or h in rel), h
        else:
            assert '"ask"' in out[0] or denied(out), f"{h} let `git push` through: {out}"


def test_codex_prompts_from_its_own_rules(repo: Path) -> None:
    from pf import harness

    rules = harness.targets(repo)[".codex/rules/pf.rules"]
    assert 'prefix_rule(pattern=["git", "push"], decision="prompt"' in rules


def test_codex_shell_scripts_are_read_as_scripts(repo: Path) -> None:
    """An argv of `["bash", "-lc", "..."]` is one script: the guard must see its words."""
    p = {"tool_name": "Bash", "tool_input": {"command": ["bash", "-lc", "git commit -n -m x"]}, "cwd": str(repo)}
    assert denied(run("codex", "pre", json.dumps(p)))


def test_gemini_reads_are_permission_checked(repo: Path) -> None:
    """A project session may not read a sister's source — through read_file either."""
    cwd = repo / "groups" / "acme" / "projects" / "acme-eu"
    sister = repo / "groups" / "acme" / "projects" / "acme-us" / "src" / "x.py"
    p = {"tool_name": "read_file", "tool_input": {"file_path": str(sister)}, "cwd": str(cwd)}
    assert denied(run("gemini", "pre", json.dumps(p)))


@pytest.mark.parametrize(
    "name,tool_input",
    [
        ("create_file", {"filePath": ".env", "content": "x"}),
        ("replace_string_in_file", {"filePath": ".env", "oldString": "a", "newString": "b"}),
        ("multi_replace_string_in_file", {"replacements": [{"filePath": "ok.py"}, {"filePath": ".env"}]}),
        ("apply_patch", {"input": "*** Begin Patch\n*** Update File: .env\n*** End Patch\n"}),
    ],
)
def test_vscode_edits_are_gated_too(repo: Path, name: str, tool_input: dict) -> None:
    """The same file serves VS Code, whose payload is snake_case with its own tool ids."""
    p = {"hook_event_name": "PreToolUse", "tool_name": name, "tool_input": tool_input, "cwd": str(repo)}
    assert denied(run("copilot", "pre", json.dumps(p))), name


def test_cursors_refusal_is_in_both_of_its_forms(repo: Path) -> None:
    """Cursor reads `{"permission": "deny"}`; exit 2 blocks too. Both, so a
    release that honours only one still refuses."""
    stdout, stderr, code = run("cursor", "pre", json.dumps(SAMPLES["cursor"]("edit", repo, ".env")))
    assert code == 2 and json.loads(stdout)["permission"] == "deny" and "denylist" in stderr


def test_the_first_cursor_events_still_answer(repo: Path) -> None:
    """A checkout whose hooks.json still says `shell` gets the same guard."""
    p = {"command": "git commit -n -m x", "tool_name": "Shell", "tool_input": {"command": "git commit -n -m x"}}
    assert denied(run("cursor", "shell", json.dumps({**p, "cwd": str(repo)})))


def test_opencode_prompts_from_its_own_config(repo: Path) -> None:
    from pf import harness

    oc = json.loads(harness.targets(repo)[".opencode/opencode.json"])
    assert oc["permission"]["bash"]["git push*"] == "ask"


def test_opencode_patches_are_read_file_by_file(repo: Path) -> None:
    patch = "*** Begin Patch\n*** Update File: platform/ok.py\n*** Add File: .env\n*** End Patch\n"
    p = {"tool": "apply_patch", "args": {"patchText": patch}, "callID": "c3", "cwd": str(repo)}
    assert denied(run("opencode", "pre", json.dumps(p)))


def test_junie_is_gated_but_writes_no_provenance(repo: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """No post-tool event: an INTENT would never be closed. The gate still runs."""
    import pf.provenance.ledger as prov

    def boom(*a, **k):
        raise AssertionError("junie must not open a provenance action")

    monkeypatch.setattr(prov, "intent", boom)
    assert denied(run("junie", "pre", json.dumps(SAMPLES["junie"]("edit", repo, ".env"))))
    assert run("junie", "pre", json.dumps(SAMPLES["junie"]("edit", repo, "platform/ok.py")))[2] == 0


def test_a_local_model_is_a_provider_for_a_hooked_harness(repo: Path) -> None:
    """Qwen has no hooks; OpenCode does. The providers ride in OpenCode's
    config and select nothing, so the gate is OpenCode's whatever it drives."""
    from pf import harness
    from pf.harnesses import local

    oc = json.loads(harness.targets(repo)[".opencode/opencode.json"])
    assert oc["provider"]["mlx"]["options"]["baseURL"] == local.MLX_URL
    assert local.MLX_MODEL in oc["provider"]["mlx"]["models"]
    assert "model" not in oc, "listing a provider must not change the person's default model"


def test_the_launcher_knows_every_local_route() -> None:
    """The model ids the launcher defaults to are the ones OpenCode's config lists."""
    from pf.harnesses import local

    text = (REPO_ROOT / "bin" / "agent-here").read_text(encoding="utf-8")
    assert local.MLX_MODEL in text and local.OLLAMA_MODEL in text
    assert "codex --oss" in text and "opencode -m" in text


def test_codex_is_named_in_memory(monkeypatch: pytest.MonkeyPatch) -> None:
    from pf.memory import detect_agent

    for k in ("PF_AGENT", "CLAUDECODE", "GEMINI_CLI"):
        monkeypatch.delenv(k, raising=False)
    monkeypatch.setenv("CODEX_THREAD_ID", "t")
    assert detect_agent() == "codex"


def test_claude_is_left_to_its_own_permission_lists(repo: Path) -> None:
    """Claude Code applies `.claude/settings.json` itself; answering for it
    here would prompt twice. Every other harness gets the lists from the core."""
    vendor = SAMPLES["claude"]("edit", repo, "vendor/ecc/x.py")
    assert not denied(run("claude", "pre", json.dumps(vendor)))
    other = agenthook.pre(Call("any-other", WRITE, (str(repo / "vendor/ecc/x.py"),), cwd=repo), repo)
    assert other.decision == "deny" and "Edit(vendor/**)" in other.message


def test_an_ask_rule_is_never_a_silent_allow(repo: Path) -> None:
    v = agenthook.pre(Call("any-other", BASH, command="uv run pytest && git push origin x", cwd=repo), repo)
    assert v.decision == "ask" and "git push" in v.message


def test_cursor_hands_the_gate_from_the_claude_hook_to_its_own(repo: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """With the Cursor adapter registered, the `.claude/settings.json` hook the
    Cursor CLI imports steps aside — and Cursor's own `preToolUse` refuses the
    same edit, so the hand-over leaves nothing ungated."""
    monkeypatch.setenv("CURSOR_VERSION", "3.0")
    assert run("claude", "pre", json.dumps(SAMPLES["claude"]("edit", repo, ".env"))) == ("", "", 0)
    assert denied(run("cursor", "pre", json.dumps(SAMPLES["cursor"]("edit", repo, ".env"))))


def test_a_harness_that_gates_itself_is_not_answered_for_twice(repo: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Once Cursor has its own adapter, the imported Claude hook steps aside."""
    from types import SimpleNamespace

    monkeypatch.setenv("CURSOR_VERSION", "3.0")
    monkeypatch.setattr(harness_adapters, "_spec", lambda key: SimpleNamespace(adapter=object()))
    assert run("claude", "pre", json.dumps(SAMPLES["claude"]("edit", repo, ".env"))) == ("", "", 0)


def test_a_patch_names_every_file() -> None:
    patch = (
        "*** Begin Patch\n*** Update File: a.py\n@@\n-x\n+y\n*** Add File: .env\n+K=v\n"
        "*** Update File: b.py\n*** Move to: c.py\n*** End Patch\n"
    )
    assert patch_paths(patch) == ("a.py", ".env", "b.py", "c.py")


def test_one_bad_file_blocks_the_whole_call(repo: Path) -> None:
    c = Call("any-other", EDIT, (str(repo / "platform/ok.py"), str(repo / ".env")), cwd=repo)
    assert agenthook.pre(c, repo).decision == "deny"


# ------------------------------------------------------------- permissions --
@pytest.mark.parametrize(
    "pattern,path,hit",
    [
        ("./.env", "/r/.env", True),
        ("./.env.*", "/r/.env.local", True),
        ("**/secrets.toml", "/r/groups/a/.dlt/secrets.toml", True),
        ("**/credentials/**", "/r/x/credentials/key.json", True),
        ("vendor/**", "/r/vendor/ecc/a/b.py", True),
        ("vendor/**", "/r/platform/vendor.py", False),
        ("../*/src/**", "/r/groups/acme/projects/acme-us/src/x.py", True),
    ],
)
def test_paths_resolve_the_way_claude_resolves_them(pattern: str, path: str, hit: bool) -> None:
    base = Path("/r/groups/acme/projects/acme-eu") if pattern.startswith("../") else Path("/r")
    assert path_matches(Rule("Read", pattern, base), Path(path)) is hit


@pytest.mark.parametrize(
    "pattern,command,hit",
    [
        ("git push:*", "git push origin main", True),
        ("git push:*", "uv run pytest && git push", True),
        ("git push:*", "git pushx", False),
        ("git push:*", "echo 'git push'", False),
        ("gh pr create:*", "gh pr create --fill", True),
    ],
)
def test_bash_rules_match_a_prefix_per_segment(pattern: str, command: str, hit: bool) -> None:
    assert command_matches(Rule("Bash", pattern, Path("/r")), command) is hit


def test_a_project_session_gets_the_projects_denies(repo: Path) -> None:
    """acme-eu may not read a sister's source — a rule only its own settings carry."""
    cwd = repo / "groups" / "acme" / "projects" / "acme-eu"
    sister = repo / "groups" / "acme" / "projects" / "acme-us" / "src" / "x.py"
    v = agenthook.permission(Call("any-other", READ, (str(sister),), cwd=cwd), repo)
    assert v.decision == "deny"
    v = agenthook.permission(Call("any-other", READ, (str(sister),), cwd=repo), repo)
    assert v.decision == "allow", "at the root, the project rule does not apply"


# ---------------------------------------------------------- never closed --
@pytest.mark.parametrize("harness", [*sorted(SAMPLES), "nonesuch"])
@pytest.mark.parametrize("raw", ["", "not json", "[]", '{"tool_name": 7}'])
def test_garbage_in_is_allowed_out(harness: str, raw: str) -> None:
    for ev in ("pre", "post", "stop", "bogus"):
        _out, _err, code = run(harness, ev, raw)
        assert code == 0, f"{harness}/{ev} failed closed on {raw!r}"


@pytest.mark.parametrize(
    "command,bypasses",
    [
        # a message that mentions the flag is a message
        ('git commit -m "note: never use --no-verify here"', False),
        ('git commit -m "document core.hooksPath" -F notes.txt', False),
        ("git commit -mn", False),  # -m's value is "n"
        ("git push -n origin main", False),  # -n is dry-run for push
        ("git status --no-verify", False),
        ("echo hello", False),
        ('git commit -m "unterminated', False),
        ("", False),
        # flags of a *later* command are not git's (CodeRabbit, #584)
        ("git commit -m x && ls -ln", False),
        ("git commit -m x && git push -n", False),
        ("git commit -m x | tee log -n", False),
        # --no-verify, however it is spelled or placed
        ("git commit --no-verify -m x", True),
        ("git commit -am x -n", True),
        ("git commit -an -m x", True),
        ("git commit -n", True),
        ("git commit --no-verify --verify -m x", False),  # the last one wins
        ("git push --no-verify", True),
        ("uv run pytest && git push --no-verify origin main", True),
        # git's global options before the subcommand (CodeRabbit, #584)
        ("git -C . commit --no-verify -m x", True),
        ("git --git-dir .git --work-tree . commit -n", True),
        ("/usr/bin/git -P commit --no-verify", True),
        # pointing the hooks away
        ("git -c core.hooksPath=/dev/null commit -m x", True),
        ("git -c CORE.HOOKSPATH=/tmp push", True),
        ("git --config-env=core.hooksPath=HOOKS commit -m x", True),
        ("GIT_CONFIG_PARAMETERS=\"'core.hooksPath=/x'\" git commit -m x", True),
        ("env GIT_CONFIG_COUNT=1 GIT_CONFIG_KEY_0=core.hooksPath GIT_CONFIG_VALUE_0=/x git commit -m x", True),
        ("git config core.hooksPath /dev/null", True),
        ("git config set --local core.hooksPath .nohooks", True),
        ("git config --get core.hooksPath", False),
        ("git config --unset core.hooksPath", False),
        ("git -c user.name=x commit -m y", False),
        # hidden in another command
        ('sh -c "git commit --no-verify -m x"', True),
        ("bash -lc 'git -C . commit -n'", True),
        ("echo $(git commit -n -m x)", True),
        ("echo `git commit -n -m x`", True),
        ("sudo git commit --no-verify", True),
        ("timeout 30 git push --no-verify", True),
    ],
)
def test_the_no_verify_guard_is_flag_position_aware(command: str, bypasses: bool) -> None:
    assert bypasses_hooks(command) is bypasses


def test_the_neutral_vocabulary_is_closed() -> None:
    """Every mapped tool is one the core knows; a typo here is an ungated tool."""
    known = {EDIT, WRITE, BASH, READ}
    for h, table in harness_adapters.TOOLS.items():
        assert set(table.values()) <= known, h


# ------------------------------------------------- a model edit is told its cost --
def test_a_model_edit_is_told_its_blast_radius_or_that_none_was_checked(repo: Path) -> None:
    """The hook reaches its impact branch for dbt SQL — the branch I-0001 made dead.

    While `autoMergeAllowlist`'s `**/*.sql` outranked `impact_required`, an
    agent's edit to a model came back `allow` with an empty message: no blast
    radius, and no word that none was computed. Either is now said, for a model
    and for a macro sitting directly in `macros/`.
    """
    proj = repo / "groups" / "acme" / "projects" / "acme-eu"
    for rel in ("transform/models/marts/fct_revenue.sql", "transform/macros/cents_to_dollars.sql"):
        v = agenthook.pre(Call("any-other", EDIT, paths=(str(proj / rel),), cwd=proj), repo)
        assert v.decision == "allow", rel
        assert "impact-gated" in v.message or "BLAST RADIUS" in v.message.upper(), (rel, v.message)


def test_a_fresh_checkout_gets_its_blast_radius_from_the_committed_graph(repo: Path) -> None:
    """No `kg/graph.duckdb` — the state of every clone and worktree — is no longer no answer.

    The hook read only the built database, so in a checkout that never ran
    `pf kg build` every model edit came back "NO BLAST RADIUS CHECKED". The
    committed `kg/graph.json` is the same graph and is always there.
    """
    proj = repo / "groups" / "acme" / "projects" / "acme-eu"
    (proj / "kg").mkdir()
    (proj / "kg" / "graph.json").write_text(
        json.dumps({
            "nodes": [
                {"id": "model:fct_revenue", "kind": "Model", "name": "fct_revenue"},
                {"id": "metric:revenue", "kind": "Metric", "name": "revenue"},
            ],
            "edges": [{"src": "model:fct_revenue", "dst": "metric:revenue", "kind": "measures"}],
        }),
        encoding="utf-8",
    )
    model = proj / "transform" / "models" / "marts" / "fct_revenue.sql"
    v = agenthook.pre(Call("any-other", EDIT, paths=(str(model),), cwd=proj), repo)
    assert v.decision == "allow"
    assert "Blast radius of editing fct_revenue.sql" in v.message, v.message
    assert "committed kg/graph.json" in v.message
    assert "revenue" in v.message
    assert not (proj / "kg" / "graph.duckdb").exists()


# ------------------------------------------------- what a harness cannot do --
def test_cursor_refuses_what_it_cannot_ask_about(repo: Path) -> None:
    """#614: Cursor accepts `permission: "ask"` from `preToolUse` and pauses for no one.

    So an `ask` rule — `git push` — ran with nobody asked. It is a refusal now,
    which says a person must run it, the way Gemini's is.
    """
    out = run("cursor", "pre", json.dumps(SAMPLES["cursor"]("bash", repo, "git push origin x")))
    assert denied(out), out
    assert '"ask"' not in out[0]
    assert "ask the person to run it" in out[0] + out[1]


@pytest.mark.parametrize(
    "name, tool_input",
    [
        ("Edit", {"file_path": ".env"}),
        ("Write", {"file_path": ".env", "content": "x"}),
        # `apply_patch` reported as `Edit`, its envelope in `input` and no path field.
        ("Edit", {"input": "*** Begin Patch\n*** Update File: .env\n@@\n-a\n+b\n*** End Patch\n"}),
    ],
)
def test_copilot_pascalcase_edits_are_gated(repo: Path, name: str, tool_input: dict) -> None:
    """#610: an unmapped tool name is `Other`, which no rule judges, so these went through."""
    payload = {"tool_name": name, "tool_input": tool_input, "cwd": str(repo)}
    assert denied(run("copilot", "pre", json.dumps(payload))), (name, tool_input)


def test_copilot_pascalcase_shell_is_gated(repo: Path) -> None:
    payload = {"tool_name": "Bash", "tool_input": {"command": "git commit --no-verify -m x"}, "cwd": str(repo)}
    assert denied(run("copilot", "pre", json.dumps(payload)))


def test_the_secrets_auditor_never_reports_a_value_in_any_harness() -> None:
    """#607: the rule covered secrets, not personal data — and a report is pasted into tickets."""
    source = REPO_ROOT / "platform" / "toolkits" / "power-tools" / "agents" / "secrets-auditor.md"
    copies = [
        source,
        REPO_ROOT / ".github" / "agents" / "secrets-auditor.agent.md",
        REPO_ROOT / ".cursor" / "agents" / "secrets-auditor.md",
        REPO_ROOT / ".gemini" / "agents" / "secrets-auditor.md",
        REPO_ROOT / ".opencode" / "agents" / "secrets-auditor.md",
        REPO_ROOT / ".codex" / "agents" / "secrets-auditor.toml",
    ]
    for p in copies:
        text = " ".join(p.read_text(encoding="utf-8").replace("\\n", " ").split())
        assert "a personal-data value" in text and "never the matched value" in text, p


# ------------------------------------------------------- pf work, any harness --
def test_pf_work_starts_any_launchable_harness_from_the_project(tmp_path: Path) -> None:
    """`pf work` exec'd only `claude`, so every other tool started at the root,
    where staying out of a sister project was its own discipline."""
    from pf.cli import _work_argv
    from pf.harnesses import specs

    assert _work_argv("claude", False, tmp_path) == ["claude"]
    for s in specs():
        if s.launch:
            assert _work_argv(s.launch, False, tmp_path) == ["sh", str(tmp_path / "bin" / "agent-here"), s.launch]
    assert _work_argv("opencode", True, tmp_path)[-2:] == ["opencode", "--local"]


@pytest.mark.parametrize("harness, local", [("notepad", False), ("gemini", True)])
def test_pf_work_refuses_what_the_launcher_cannot_start(tmp_path: Path, harness: str, local: bool) -> None:
    import typer
    from pf.cli import _work_argv

    with pytest.raises(typer.BadParameter):
        _work_argv(harness, local, tmp_path)


def test_the_launcher_keeps_the_working_directory() -> None:
    """The scope comes from where the harness starts, so the launcher must not move it."""
    lines = [
        ln.strip()
        for ln in (REPO_ROOT / "bin" / "agent-here").read_text(encoding="utf-8").splitlines()
        if ln.strip() and not ln.strip().startswith("#")
    ]
    assert not [ln for ln in lines if ln.startswith("cd ") or " && cd " in ln or "; cd " in ln], lines


def test_a_project_session_is_judged_from_where_the_harness_started(repo: Path) -> None:
    """From the project directory, any harness gets the project's gate: shared infra is refused."""
    proj = repo / "groups" / "acme" / "projects" / "acme-eu"
    target = repo / "platform" / "src" / "pf" / "x.py"
    at_root = agenthook.pre(Call("codex", EDIT, paths=(str(target),), cwd=repo), repo)
    in_project = agenthook.pre(Call("codex", EDIT, paths=(str(target),), cwd=proj), repo)
    assert at_root.decision == "allow"
    assert in_project.decision == "deny" and "platform_denylist" in in_project.message
