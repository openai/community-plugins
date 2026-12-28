# Design an MCP server

“Move next Tuesday’s meeting to ten. Leave the other Tuesdays alone.”

Two calendar tools return the right schedule. One briefly moves a colleague’s eleven o’clock meeting to nine, then puts it back. **Which promise did the final calendar fail to test?**

## Give this to an agent

> Use the CAPE framework of thought to compare two MCP servers for moving one meeting in a series. Keep the agent, starting state, permissions and budget the same. Use isolated calendars and simulated notifications only. Verify both the move and its undo. Check the other meetings throughout and count every call. Which server would you recommend, on what evidence, and under what conditions would you reconsider?

## Set the test

These two fictional Model Context Protocol (MCP) servers differ in how they let an agent edit a series. The call prices belong to this exercise.

| Specification | Agreement for this brief |
| --- | --- |
| Objective | Move only meeting B to 10, verify it and restore its original time. A and C must keep their times at **every visible step**. |
| Environment | Three meetings, A, B and C, share a default hour of 9. C has an exception at 11. A complete, independent history records every visible schedule. No other writers or notifications. |
| Resources | Six tool calls per sandbox, including the initial inspection, verification and undo. The copies are supplied. |
| Agent | The same agent may test either tool and undo its own edit in the sandbox. It knows which occurrence the user means. The user retains control of any live change. |

## Trace the decision

Both servers offer an initial read of the schedule and revision. Each later inspection returns the current revision, schedule and complete history since the last read. Each read costs one call. Writes check the expected revision and reject a stale request without effects.

- **Series tool.** One call replaces the schedule. It first exposes the default times for all three meetings, then exposes the supplied times. Both steps are visible even though they share a call.
- **Occurrence tool.** One call resolves B to a stable handle for this exercise. One write changes only that occurrence. The agent can reuse the handle with the new revision to undo.

Ask what observers can see while the operation runs. If the real server records only final states, require a suitable guarantee or independent observation before promising continuous protection.

## Try it by hand

Use three clock cards in the order A, B, C. Start each trial at `9 9 11`. Write down every exposed schedule, including the ones between replies.

| Step | Series tool | Occurrence tool |
| --- | --- | --- |
| Inspect | `9 9 11` | `9 9 11` |
| Move B | `9 9 9` then `9 10 11` | Resolve B, then `9 10 11` |
| Check the move | B is right. C temporarily moved. | Only B moved. |
| Undo in the sandbox | `9 9 9` then `9 9 11` | `9 9 11` |
| Check the restoration | The final times match. The history fails again. | The final times and history pass. |

The series route costs **five calls**. The occurrence route costs **six** with the lookup. Each spends three calls reading and two writing. Undo restores the original times, while the revision advances. Completing the sandbox trial establishes the cost of both routes. In live work, an unexpected change requires reassessment before another write.

**Decision.** Offer a way to address B alone. With the current series tool even perfect input exposes C at 9. A server that prepares the replacement privately and exposes only the finished schedule would remove that objection. Run the same trace against it.

## When to change course

Change one starting fact. C now meets at 9. Replay the move and undo. Every exposed schedule keeps A and C at 9. Both routes pass and the series tool saves one call. Keep the simpler operation if that is the full workload. Test exceptions before extending the recommendation to other calendars.

If a collaborator edits **after verification and before undo**, the revision check must reject the stale write. If they edit **before verification**, the read may already contain their changes. Inspect the history before undoing anything. A fresh revision alone cannot protect work the agent has mistaken for its own. Pause and reassess any conflicting change. The six-call trial covers a quiet sandbox.

**Try another domain.** A catalog editor must change one price while a promotion remains visible on a different item. What could a full catalog refresh hide between two correct screenshots?

**Report** the protected history, the most revealing exception, the total cost of each qualifying route and the condition that would change the choice.

## Why these conclusions

- [01 · The Relativity of Optimality](conclusions.md#conclusion-01) makes the promise and workload explicit before ranking the tools.
- [02 · The Price of Freedom](conclusions.md#conclusion-02) checks that a way to undo remains available and affordable after the edit.
- [06 · The Integrity of the Path](conclusions.md#conclusion-06) gives the intermediate schedules a place in the acceptance test.
- [12 · The Anatomy of Agency](conclusions.md#conclusion-12) charges for finding the target, changing it, checking it and restoring it together.

The figures count calls under these tool contracts. They say nothing about response times or the internal cost of recording history.

## CAPE foundations

**The Effective Intelligence Hypothesis**

> The effective intelligence of an agent is strongly shaped by the architecture of the environment in which it operates.

**The CAPE Principle**

> Maximize expressive freedom. Minimize uncertainty about the consequences of actions.

[Agent guide](guide.md) · [Compare designs](decisions.md#test-the-advice) · Evidence and limits (`research/conclusions/evidence.md#evidence-by-conclusion`)

Adapted from the four conclusions above in *The CAPE Principle for Agentic Systems* by Rafael Caferati and CAPE contributors (2026). The decision checks and paper exercise apply them to a calendar tool comparison. [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)

---

The CAPE Principle for Agentic Systems · Rafael Caferati and CAPE contributors (2026). [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). `recipes/design-an-mcp-server/RECIPE.md`. Links adapted for standalone reading.
