# Connected tools during setup

Read only. Setup reads a connected tool to propose answers; it never writes there, never sends a message, never creates or changes anything.

- **Only connected tools.** Use the MCP tools the current agent already has. A tool that is not connected is skipped: never ask the person to connect one during setup.
- **What to read:**
  - Notion (or another wiki): engineering docs, the release process, team pages, review rules.
  - Linear: teams, projects, issue states, labels in use.
  - Slack: the channels and direct messages where review requests and release news arrive (names only; read a few recent messages when a fact needs it).
  - GitHub: everything `mc-scan github` does not cover.
- **Show the sources.** Before the proposals, list what you read ("Read: Notion 'Release process', Linear team SHOP, 3 Slack channels").
- **Personal data.** Copy no message text into the config; keep only names, ids and settings.

Never: post, comment, react, create, edit, delete, invite, or change a setting in any connected tool.
