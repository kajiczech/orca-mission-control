---
name: reviews-github-requests
area: team_reviews
contract: 1
description: Team review requests are the open PRs where GitHub requests the owner's review.
---

## Team reviews: GitHub review requests

- On every tick the dispatcher runs the `requests` command: open PRs of the repo where GitHub requests the owner's review. Each new PR becomes `review-<number>` on the REVIEWS board (reference/reviews.md).
- A request that disappears (the author removed it, or the owner reviewed on GitHub) is not a reason to stop a review that is READY: leave it until the PR is merged or closed.

No settings.

Never: approve, comment, request changes or push. The owner reviews.
