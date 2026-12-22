---
name: reviews-slack-dm
area: team_reviews
contract: 1
description: Team review requests are PR links that listed teammates send the owner in Slack direct messages.
---

## Team reviews: Slack direct messages

This handler has no adapter: the dispatcher (or a background agent it starts) reads the messages with the Slack tools that the current agent has (an MCP connector).

- On every tick, read the direct messages of each person in `settings.people`. A PR link of a configured repo is a review request: `review-<number>` on the REVIEWS board (reference/reviews.md). Links with a suffix such as `/changes` and open drafts count too.
- Also count an open PR of those people where GitHub requests the owner's review.
- `projects/REVIEWS/dm-seen.json` holds the time of the last message read per person (`{"<person>": "<time>"}`). A single time for everybody (`last_check`) does not prove that a conversation was read.
- Read every page back to that person's time, that message included. Never stop after a fixed number of messages. On first use, after a migration and on a manual check, read at least the last 24 hours.
- Skip PRs that are on the board or already seen. Keep the existing keys of the file. Save a person's new time only after all pages were read and the requests are on the board.
- Log each intake as reference/reviews.md says.

Settings (`[areas.team_reviews.settings]`): `people` = a list of `{ name = "...", slack_user = "<user id>", github = "<login>" }`.

Never: send a message, react, or read a channel. Reading the listed direct messages is all.
