## Starting a worker

Reuse an existing session for its item. Before each fresh worker, check the usage cap and run `"$MC_PLUGIN/bin/agents" --select --worktree <selector> --step <STEP>` as described in reference/workers.md. Use only its returned launch flags. If selection fails, pause that launch and report the reason. Orca Settings → Agents controls the default. Step overrides apply only to new workers. Use a plain-language brief and explicit paths to instructions.
