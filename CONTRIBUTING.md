# Contributing

Thank you for helping. Small, focused pull requests are easiest to review.

## Where things are

| Folder | Content |
|---|---|
| `bin/` | Command line scripts, with the shared code in `bin/lib/` |
| `bin/shim/` | The command filter for dry mode and write kinds |
| `bin/ui/`, `bin/dashboard.*` | The dashboard, shared by the web view and the Orca panel |
| `orca/` | The Orca panel and its worker |
| `skills/mission-control/` | The text for the agents. `bin/mc-build` compiles it into one `PLAYBOOK.md` |
| `skills/<area>-<name>/` | One handler per folder |
| `evals/scan/` | Sample repos with the facts that the setup scan must find |

## Test

```sh
python3 bin/run-tests
```

- Python 3.11 or newer, standard library only. Do not add a dependency.
- Write the test first and see it fail.
- CI also runs `ruff check .` (settings in `ruff.toml`) for unused and undefined names.
- Each test package calls `testing.env.install()` before it imports `lib`. It gives the run a temporary home and puts the filter on `PATH`. No test may reach a real home, a real repo or a live service: use the fakes in `bin/testing/`.
- Every outside command goes through `bin/lib/proc.py` by its bare name, so the filter sees it. A test fails when a new command is not classified as a read or a write kind.
- A change to the setup scan adds or updates a sample in `evals/scan/`.
- `MC_LLM_TESTS=1` also runs the scripted setup with the real Claude command line tool.

## Build the Orca panel

```sh
npm ci --ignore-scripts
npm run check
```

This needs the `orca` command on `PATH`. It builds the panel and the worker, checks the types, runs the panel tests and validates the package.

- Commit both generated modules, `orca/src/dashboard.generated.js` and `orca/src/runtime.generated.js`, with the source change. CI rebuilds them and fails when they differ.
- The runtime contains only files that Git knows. Run `git add` on a new file before you build.
- To try your copy in Orca beside the released plugin, run `npm run package-dev -- <new folder>` and `orca plugin install <new folder> --json`, and review the access request. This copy is named "Mission Control (dev)" and uses `~/mission-control-dev`, so it cannot touch your real boards. Fill that folder first, with one of these:
  - Your real projects, always read-only: `mkdir ~/mission-control-dev && ln -s ~/mission-control/{config.toml,local,projects} ~/mission-control-dev/`. A home whose `projects` links into another home cannot write or start a dispatcher.
  - Sample data: `bin/mc-demo ~/mission-control-dev --no-serve`.
- Never enable two copies that use the same folder.
- `bin/vendor/marked.js` is `lib/marked.esm.js` of the npm package Marked 12.0.2, so the dashboard also works offline. Copy the license too when you update it. Keep the package small: the Orca directory holds back a large one, and `runtime.generated.js` contains each file in `bin/` a second time.

## Write a handler

A handler is a folder with a `SKILL.md` and, when scripts need it, an `adapter`. Start from a copy of the closest one.

- `SKILL.md` front matter: `name`, `area`, `contract: 1`, `description`. The text says what agents do, the settings, and what they must never do.
- The `adapter` prints one JSON value for each command of its area and exits 0. It gets `MC_SETTINGS`, `MC_REPO`, `MISSION_CONTROL_HOME` and `MC_PLUGIN`. The [area contract](skills/mission-control/reference/areas.md) lists the commands, their kind and their output.
- A handler for one team stays in `~/mission-control/local/skills/<name>/`. A handler that many teams can use belongs here, with tests in `skills/<name>/tests/`.

## Text and names

- Write skill text, messages and docs in simple English: short sentences, one meaning per word.
- No company, product or people's names, no internal hosts or paths, and no Slack or user ids. Samples use neutral data (repo `acme/shop`, user `alice`, bot `review-bot[bot]`).
- Comments: one short line about a reason that is not obvious, or none.
- Never commit a key, a token or an env file. CI scans every pull request for secrets.

## Release

1. Set the same version in `orca-plugin.json`, `package.json` and `.claude-plugin/plugin.json`. Run both checks above and review the generated diffs.
2. In a clean checkout without `node_modules`, run `orca plugin validate . --json` and `orca plugin inspect . --json`. Review the permissions, the icon and the cover. Never include a real board or a screenshot of a private workspace. When the panel looks different, take the pictures in `orca/media` again: `python3 bin/testing/listing.py` serves the real page with an invented shop, and `/cover` is the cover. Save them as lossless WebP: the cover at 1600 x 1000, the screenshots at 2560 x 1600.
3. In a separate macOS account, try setup, resume, a worker reconnect and a dry tick with each supported agent as the Orca default. Try an existing home, and two repos with different approval handlers. Confirm that no second dispatcher starts.
4. Tag the commit with the version of the manifest (`vX.Y.Z`: the Orca directory reads no other form, so "beta" is in the plugin name, not in the version) and push the tag. Orca installs the newest version tag. Then check a clean install from the tag.
5. For the public listing follow [Orca's publishing instructions](https://orca.dev/docs/plugins/publish) and [listing policy](https://github.com/stablyai/orca/blob/main/docs/reference/plugin-listing-policy.md). A catalog that you manage yourself needs an entry from `orca plugin release-entry . --json`, made from the released commit.
