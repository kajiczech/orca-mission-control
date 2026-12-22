# Quick tasks

The project `QUICK` (`QUICK-<repo id>` with more than one repo) holds small work that has no project of its own. It is always there. Read this before you add an item to it.

- **What belongs here**: a task that fits in one small PR and needs no design: the owner asks for it in a chat, or names a tracker issue that has no project. A bug goes to the bugs project when there is one.
- **Never take issues by yourself.** This project has no `tracker_project`. You add an item only when the owner asks for that task. A follow-up you found is a question to the owner, not an item.
- **Register it** like any item (dispatcher.md, New item). Leave Issues empty when there is no issue. The first item: add the project's row to `index.md`.
- **Handling**: BUILDING → AUDIT → REVIEW → PUSHED and on. Write one SKIP gate line each for DESIGN, PLAN_REVIEW and SIGNOFF, with the reason "quick task". Skip OWNER_TRY and MANUAL_TEST too, unless a screen or a behaviour changes. Pinned steps (`[models]`) still run.
- **Not quick**: a data model, payments or public API change, an open product decision, or more than one PR. Stop, and propose to the owner to move it to a fitting project or a new one. On a yes, move the row and its plans, and log it on both boards.
- **It comes last**: it has no `priority`, so every project with one goes first. It runs at most 2 items (`max_active_items`).
- It is never finished: keep `status: ACTIVE` with no open item. The dashboard hides an empty one. When the owner does not want it, set `status: DONE`; the folder must stay, or it is created again.
- Merging needs `allow.merge_queue: true` in its WORKFLOW.md, which only the owner gives (core, Projects). A new home takes the owner's answer from setup.
