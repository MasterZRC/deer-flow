# Keep a long-running thread while reclaiming completed subagent checkpoint history

With SQLite checkpoint history enabled, a user who delegates work repeatedly in the same thread must delete the whole conversation to reclaim its ordinary subagent histories. Each execution has its own checkpoint namespace, and the existing retention policy protects its head and ancestors. I'd like to work on this follow-up to #8265. The review suggested bounding retained executions per thread or by time. [Current behavior](https://github.com/bytedance/deer-flow/blob/7afb7499920c8b4e453d2179f015e357adef4ca8/docs/guide/subagents.md#L48-L58) · [Review discussion](https://github.com/bytedance/deer-flow/pull/8265#discussion_r4577353631)

### What I could reproduce

At `7afb74999`, I ran two turns in one thread, each with two concurrent native child executions calling a deterministic echo tool. The fixture reuses a provider tool-call ID across executions. After closing the writers and reopening SQLite, all four children could be identified by server execution ID and their tool results read back. [Upstream fixture](https://github.com/bytedance/deer-flow/blob/7afb7499920c8b4e453d2179f015e357adef4ca8/backend/tests/test_subagent_checkpoint_persistence.py#L321)

| Per test database | Full checkpoints | Delta checkpoints |
| --- | ---: | ---: |
| Root checkpoint rows | 6 | 6 |
| Child checkpoint rows across four executions | 120 | 120 |
| Child rows in the SQLite `writes` table | 148 | 148 |
| Child checkpoint rows remaining after both retention passes | 120 | 120 |

I ran the completed-run retention hook followed by default thread retention on this quiescent fixture. The figures count logical rows. This test reopens database connections within one process and does not generate the Gateway's duration-only checkpoint.

### The decision that matters before pruning

A child may already report `TIMED_OUT` while its stream is still closing and it still holds an execution slot. The executor has an in-memory signal for the end of cleanup. The durable child metadata identifies the execution, while the parent tool result carries the provider tool-call ID, which can repeat. After a restart I couldn't find a persisted, per-execution record proving that the final checkpoint write has drained. [Timeout regression](https://github.com/bytedance/deer-flow/blob/7afb7499920c8b4e453d2179f015e357adef4ca8/backend/tests/test_subagent_executor.py#L6754-L6772) · [Execution scope](https://github.com/bytedance/deer-flow/blob/7afb7499920c8b4e453d2179f015e357adef4ca8/backend/packages/harness/deerflow/subagents/checkpoints.py#L199-L228)

**Would a durable record binding the thread, execution ID and exact namespace to the end of checkpoint writing be an acceptable eligibility rule?** The host would record it only after draining the writer and ensuring that future writes to that namespace are excluded. A crash before that record commits, an old execution without it, or conflicting evidence would all leave the history protected.

### Proposed first deliverable

1. Start with a read-only, single-thread inventory for ordinary Gateway `task()` on file-backed SQLite. Report the execution ID, available parent run ID, logical row counts and the reason to retain each history. With today's stored data, a reopened execution whose closure cannot be proved would show **unknown / retained**. This would give operators an immediate view of what accumulated. It would also let the trajectory reader in #8160 and #8386 check the identities against its own view.
2. If we agree on the closure rule, record it for new executions. A first policy to evaluate is keeping the newest N *provably closed* executions per thread, ordered by their recorded closure. Active and unknown executions stay protected independently of N. An explicit cleanup would revalidate the writer fence and surviving references at deletion time.
3. Verify cleanup by continuing the same parent thread and reopening a retained child in both full and delta modes. Also exercise a concurrent child, interruption during cleanup, and a second cleanup request. Readers should be able to distinguish an intentionally expired history from a child that never produced one.

I'd be happy to take the inventory and its offline coverage first. @xypang33-sketch and @willem-bd, does that closure rule fit the checkpoint writer and the trajectory reader you have in mind?
