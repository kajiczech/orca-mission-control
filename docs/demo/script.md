# Mission Control in Orca

Open on the whole Orca window. Keep the workspace sidebar in frame. A viewer watching without sound should be able to follow one request from a conversation to a working change in the browser.

## Opening sequence and README GIF

Use the first 20 seconds of the video for the GIF. Follow `dark-mode` all the way through. Keep the second workspace visible so the viewer can see what continues while the owner steps in.

| Time | Picture | Words on screen |
| --- | --- | --- |
| 0–4 s | In the front desk terminal in Orca, send the request. Hold long enough to read it. | “Add dark mode and fix discount codes. Let me try dark mode when it’s ready.” |
| 4–8 s | Show Mission Control starting the two agents. Keep the new `dark-mode` and `discount-codes` workspaces visible in Orca. Cut ahead to both terminals working. | “Two tasks. Two Orca workspaces.” |
| 8–12 s | The dashboard asks the owner to try dark mode. Click **Open in Orca**. Keep the click and the switch to the matching workspace in one shot. | “Dark mode is ready to try.” |
| 12–16 s | In the dark mode workspace, show the agent terminal and the shop in its Orca browser tab. Click the theme switch and hold on the changed page. | “Try it where the agent built it.” |
| 16–20 s | Ask the agent to make the switch bigger. Cut to the larger switch in the same browser tab. Show the other agent’s progress in Orca. | “Discount codes kept moving.” |

Use real elapsed time labels when cutting past work. Keep the transition from the dashboard into Orca at normal speed. If the second item finishes early, show its actual result. Check that the task names and the switch remain legible at README width. The existing dashboard GIF can illustrate the dashboard section separately.

## Longer walkthrough

Aim for two minutes including the opening. Keep the full video under five minutes.

| Time | Action | Narration |
| --- | --- | --- |
| 0:20–0:40 | Return to the front desk. Ask “Where are we on both tasks?” Follow the answer into **Watch** for discount codes. Show the terminal running a test and the matching workspace name. | “I can ask once about both tasks. When I want to see the test, Watch takes me straight to the agent running it.” |
| 0:40–1:05 | Return to dark mode. Use **Test here** to open the shop in Orca. Show the revised switch. Reload the page to check that the theme persists. Tell the agent whether it passed. | “This is the copy of the shop that the dark mode agent changed. I can try it and give feedback right here.” |
| 1:05–1:25 | Show the agent receiving the decision and the same item advancing on the dashboard. Return to the front desk for the outcome of both tasks. | “I only had to step in for the part I wanted to try.” |
| 1:25–1:45 | In a fresh sample home, show the first repo question from `/mission-control-setup`, one inferred setting and the read-only summary. | “Setup reads the repo and proposes a workflow. I choose which actions to allow.” |
| 1:45–2:00 | Close on the two Orca workspaces and the result in the shop. If a sample review or release is available, show the matching item and its action log briefly. | “I can steer the work from one conversation and open any task in Orca.” |

## Recording requirements

- Use Orca for the terminal and browser. Record only the sample shop in a fresh temporary home. Keep personal workspaces, notifications, paths and accounts out of view.
- For the dashboard preview, run `bin/mc-demo /tmp/mc-demo/home --port 8790` and open the printed URL in Orca. This starts a read-only dashboard with sample rows. It cannot supply the live handoffs above.
- For the coordination footage, use a separate isolated copy of the sample shop with a local Git history, a runnable page, two local issues and real Orca agents. Start before either issue is assigned. Check that both workspaces, their terminals and the shop preview belong to this run. Keep external writes off. Leave the live installation alone.
- Verify **Open in Orca**, **Watch** and **Test here** against their actual destinations before recording. Capture the real handoffs and results. If a link or agent is unavailable, leave that shot pending.
- Save the terminal scrollback and visible page text. Scan the script, sample home, text and frames for private names and secrets. Keep the recording and GIF outside the repo until the owner approves them.
