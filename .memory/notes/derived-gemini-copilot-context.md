---
name: derived-gemini-copilot-context
description: Gemini and Copilot entrypoint wrappers are now derived by pf.agentcontext, with docs/AGENT-CONTEXT.md summarising the shared context path for Claude, Gemini and Copilot.
type: project
status: active
agent: copilot
---

Derived Gemini and Copilot entrypoint wrappers from `pf.agentcontext` so the
shared protocol now has one code path for generating the wrapper files those
harnesses read. Added `docs/AGENT-CONTEXT.md` as the repo-local derived summary
of how Claude, Gemini and Copilot reach the same router, protocol, memory and
harness map, and covered the derivation with focused `test_agent_context`
checks.
