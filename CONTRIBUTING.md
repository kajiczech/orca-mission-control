# Contributing

Thank you for helping. Small, focused pull requests are easiest to review.

## Tests

```sh
python3 bin/run-tests
```

- Python 3.11 or newer, standard library only (`unittest`, `tomllib`). Do not add a dependency.
- Write the test first and see it fail. Each test package calls `testing.env.install()` before it imports `lib`: it gives the run a temp home, a temp user home and the PATH shim. No test may reach a real home, a real repo or a live service; use the fakes in `bin/testing/`.
- Every outside command goes through `bin/lib/proc.py` by its bare name, so the shim sees it. `test_every_command_in_code_is_classified` fails when a new command is not classified as a read or a write kind.
- A change to the setup scan adds or updates a fixture in `evals/scan/` with its expected facts.

## Writing a handler

An area handler is a folder with a `SKILL.md` and, when scripts need it, an `adapter`.

- `SKILL.md` front matter: `name`, `area`, `contract: 1`, `description`. Sections: what agents do, the settings, and a "Never" line.
- The `adapter` prints one JSON value for each command of its area and exits 0. The commands, their read or write kind and their output are in `skills/mission-control/reference/areas.md`. It gets `MC_SETTINGS`, `MC_REPO`, `MISSION_CONTROL_HOME` and `MC_PLUGIN`.
- A handler for one team stays in that person's `~/mission-control/local/skills/`. A handler that many teams can use belongs here, with tests in `skills/<name>/tests/`.

## Text and names

- Write skill text, messages and docs in Simplified Technical English: short sentences, one meaning per word.
- No company, product or people's names, no internal hosts or paths, and no Slack or user ids. Fixtures use neutral data (repo `acme/shop`, user `alice`, bot `review-bot[bot]`).
- Comments: one short line about a non-obvious reason, or none.

## Secrets

Never commit a key, a token or an env file. CI runs a gitleaks scan on every pull request.
