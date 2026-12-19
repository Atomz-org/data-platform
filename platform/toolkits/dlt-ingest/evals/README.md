# Evals for dlt-ingest

There are no agent cases here yet, and that is deliberate.

A case under a toolkit's `evals/` drives one **agent step**: `pf.agents.base`
routes it, `pf evals` calls it, and the `expect` block is graded against what
the model returned. dlt-ingest's skills ship no agent step. They are
instructions an interactive session follows, naming dlt commands and saying
what each one shows. A case written against a model that is not called would
pass by finding nothing.

What proves `debug-pipeline` is
`platform/tests/capabilities/test_debug_pipeline_skill.py`:

- every `dlt pipeline <name> …` command and every `load-package <load_id> …`
  action the skill names resolves in the installed dlt's own `--help`
- the dlt defaults the skill assumes still hold: failed jobs raise, and
  nothing auto-aborts
- the claim step 2 rests on is run, not read: a terminal failure queues the
  job in `new_jobs/` and leaves `failed_jobs/` empty, so `failed-jobs` has
  nothing to show for it. A dlt release that changes that fails this test at
  the `uv.lock` bump, before a session trusts the old advice

If a skill here is ever routed through a model, for example a step that
classifies a failed load into "feed down, shape changed, contract too strict,
cursor wrong", its cases belong here, graded on the class it picks.
