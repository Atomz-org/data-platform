# Evals for dlt-ingest

There are no agent cases here, and that is a statement rather than an omission.

A case under a toolkit's `evals/` drives one **agent step** — `pf.agents.base`
routes it, `pf evals` calls it, and the `expect` block is graded against what
the model returned. `dlt-ingest` ships no agent step: a source is written by a
person and an interactive agent together, and everything the platform does
with it afterwards — the schema contract, the write window, GDPR
pseudonymisation and DORA's retries in `pf.runtime.compliance` — is
deterministic code with no model call. A case written against an agent that
does not exist would be a green tick for "found nothing".

What proves these skills is code that holds them to the repository:

- `platform/tests/capabilities/test_toolkits.py` — the `find-source` ladder
  names `vendor/verified-sources`, the pin exists in `.gitmodules`, and when
  checked out it holds the `<name>_pipeline.py` examples the skill tells an
  agent to read.
- `platform/tests/capabilities/test_dlt_runtime.py` and
  `test_dlt_compliance.py` — what `run_source` does to every load the skills
  produce.

If a source is ever drafted by a routed model step, its cases belong here.
