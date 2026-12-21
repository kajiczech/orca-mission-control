### BUILDING

Driver: WORKER.

The item agent executes the plan test first and commits each task (reference/item-agent.md).

Gate: Every plan task is committed, the touched tests pass, and every fix has a test that fails when it is reverted.
