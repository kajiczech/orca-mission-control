# Dashboard build

Run `npm ci` and `npm run check` from the repository root. The check builds the Orca panel and worker, checks types, runs the plugin tests and validates the package. Run `python3 bin/run-tests` separately.

The runtime includes only Git-indexed files. Add new runtime sources to Git before building. CI rebuilds both modules and checks them against the committed versions.

The local HTTP dashboard and the Orca panel share the rendering code in `bin/ui`. The standalone page loads it as browser modules. The panel bundles it with the HTML and stylesheet and requests screenshots through Orca. The worker provisions the Python runtime from the packaged files.

## Local browser libraries

- Marked 12.0.2 comes from `marked/lib/marked.esm.js` in the locked npm installation. Copy it to `bin/vendor/marked.js` with its license when updating the package.
- Mermaid 11.17.2 comes from the npm package's `dist/mermaid.min.js`. Copy the distribution file and its license to `bin/vendor` when updating. The plan viewer loads it only for diagram blocks.

Keep the browser files and licenses with the runtime so the standalone dashboard also works offline.
