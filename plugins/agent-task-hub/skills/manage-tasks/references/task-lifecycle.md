# Task lifecycle

Check where the task is now, then determine who needs to act. Respect explicit placement instructions. Distinguish observed placement from a recommendation. Count a deliverable once, even when separate threads cover different roles or stages of the same PR.

## Default sections

These six roles form a suggested template. Use this order when the user asks for the default board. Honor custom sections, names, ordering, and omissions. Someone who never reviews pull requests can omit PR Review. Treat an intentionally omitted section as out of scope. Reuse equivalent sections and localize authorized additions. Clarify ambiguous matches before writing.

| Section | What belongs here |
|---|---|
| 🔥 This Week | Design, implementation, and delivery the user is driving this week, plus explicit selections. Check which tasks can move forward now. |
| PR Review | Other people's PRs the user is responsible for reviewing. Keep them here through first review, discussion, author revisions, and re-review until the responsibility ends. |
| ⏳ Waiting on Others | Work the user owns that needs CI, someone else's review, external feedback, or a dependency. Reassess when the wait ends. |
| 🧪 Acceptance & Routines | Acceptance checks, recurring meetings, and preparation. Track the time, acceptance criteria, and preparation needed. |
| 📥 Backlog | Accepted work without a commitment for this week. Watch deadlines, dependencies, and signs that the user needs to take over. |
| ✅ Recently Completed | Work the user has marked complete or whose current responsibility has verifiably ended. Record the outcome of that stage. |

Pins may temporarily hold new chats. Projects, ordinary threads, and topic sections do not establish task status. Create personal or customer sections only when requested. For custom boards, apply the rules below to the equivalent roles. If a destination has no clear equivalent, ask where to put the affected task before moving it.

## Interpret short requests

- **Update the status.** Check the target, latest outcome, and user's role. Update the [title](naming.md) and placement. Preserve position when no move is needed. Change only what the evidence supports and identify any uncertainty.
- **Move to a section.** Honor the destination and refresh the title unless the user asks to keep it. If the destination is missing, check for equivalents and create a section only when asked.
- **Done.** Record what the user finished and place the thread first in Recently Completed. For a batch, keep the supplied order at the top and preserve the relative order of unrelated entries. Skip repeated requests for tasks already in the correct final state. For a confirmed child, apply the [child task rules](handoff.md).
- **Rename only or reorder only.** Keep other properties unchanged. Questions, requests for advice, and read-only checks never authorize writes.
- **Replace, deduplicate, or stop tracking.** Follow [handoffs and relationships](handoff.md). Leave other conversations about the same PR alone.

## Pull requests and issues

Confirm the repository, object type, number, user identity, and actual responsibility. The user may own delivery of a PR opened by a bot or a teammate. For a requested live check, verify the current head, state, review requests and decisions, recent replies, unresolved discussions, conflicts, and relevant CI. Otherwise use the supplied evidence and label unverified external state. Match evidence to the commit and time it covers. Report only what affects the user's role or next step.

| Evidence | Decision |
|---|---|
| The user submitted feedback and is waiting for the author | Keep the task in PR Review. Name the expected change. Exclude it from today's priorities. |
| The author replied or pushed commits | Compare against the last reviewed head and discussions. Mark re-review due only for a relevant change, a question for the user, or a renewed review request. |
| The user owns delivery and awaits another review | Use Waiting on Others. When feedback, conflicts, or CI failures require the user's action, a status update may move it to This Week. During a daily review, only suggest the move. |
| Investigation, review, or conflict resolution is complete | Close that scope of work. Claim a merge only after the platform confirms it. |
| A PR closed without merging, or deployment, backport, or acceptance work remains after a merge | Record the actual outcome and check what remains within this thread's scope. |

If the user explicitly ends their task and an external source is unavailable, complete the confirmed scope and disclose the gap. Missing evidence cannot establish that nothing changed.
