# trading — group evals

Each JSON file is one behaviour every agent working in this group must get
right, in data-platform's eval-case shape (`name`, `agent`, `why`, `input`,
`expect`). They run against the Claude proposer (`TST_PROPOSER=claude`) and are
the regression suite for prompt or model changes. `tst eval check` validates
their shape offline; inside data-platform, `pf eval run` executes them against
the model.
