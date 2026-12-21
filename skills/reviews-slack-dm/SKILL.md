---
name: reviews-slack-dm
area: team_reviews
contract: 1
description: Team review requests are PR links that listed teammates send the owner in Slack direct messages.
---

## Team reviews: Slack direct messages

This handler has no adapter: the dispatcher (or a background agent it starts) reads the messages with the Slack tools that the current agent has (an MCP connector). The front desk never polls the messages and never sets a timer for them.

- On every tick, read the newest messages of each direct message in `settings.people`. A PR link of a configured repo, sent after the last seen message, is a review request: `review-<number>` on the REVIEWS board (reference/reviews.md).
- Also count an open PR of those people where GitHub requests the owner's review.
- Store the last seen message time per person in `projects/REVIEWS/dm-seen.json` (`{"<person>": "<time>"}`); Slack reads give times, not ids.
- Log one line per tick on the REVIEWS board: `REVIEWS intake HH:MM: <what is new, or "no new request">; last seen <person> <time>, ...`.

Settings (`[areas.team_reviews.settings]`): `people` = a list of `{ name = "...", slack_user = "<user id>", github = "<login>" }`.

Never: send a message, react, or read a channel. Reading the listed direct messages is all.
