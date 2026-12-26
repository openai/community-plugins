# Read-only reviews and standups

Manual reviews, scheduled morning reports, and read-only takeovers must leave all state unchanged. Reply only in the current conversation. Do not edit files, the board, task order, unread status, or schedules. Do not send external messages, run standalone reminder tools, or write to GitHub. For a takeover alone, report only the board and available capabilities.

Follow the [language rules](../SKILL.md) for headings and prose, including scheduled reports. The English headings below are examples. Preserve existing section names.

## Review scope

Cover the user's managed sections on the chosen board. Use the [suggested roles](task-lifecycle.md) to interpret equivalents. Skip roles the user has omitted. On a sidebar, use Pinned only to locate the hub. Skip unrelated projects, recent conversations, and topic sections. If a managed task or the hub explicitly references an outside item, check only that item as needed.

Use the client's local time unless the user specifies a time zone. Compare against the most recent report actually delivered in this hub conversation. Verify section membership and task summaries on the selected board. Use read-only external sources only when requested. Without a baseline, describe the current state without claiming a change. For missing permissions, unverified sources, or inconsistent parent-child links, report only what they affect.

1. **Today's top 3** — Choose up to three top-level tasks across the user's active work and review sections combined (by default, 🔥 This Week and PR Review). For an ungrouped list, use the stated responsibilities and task status. Include only tasks where it is the user's turn to act. Rank by explicit priority and deadlines, then by impact and what the action would unblock. Give one concrete next step per task. Exclude duplicate deliverables, subtasks, and tasks that are only waiting for an author or CI.
2. **Next 72 hours** — Count from the time of this review. Check deadlines, acceptance milestones, meeting preparation, and calendar events if the user has requested calendar access. Keep deadlines separate from meeting times. Check for acceptances, declines, cancellations, rescheduling, duplicates, and conflicts. An unanswered invitation is still unconfirmed.
3. **Changes since the last review** — Highlight new or cleared blockers, substantive author updates, changes in review responsibility, conflicts, CI results, and completed work. For a requested PR check, verify the latest head and who needs to act next. If a task in another section now requires user action, give it one next step outside the top 3. Suggest moving items up from 📥 Backlog or archiving tasks about a week after completion. Never make those changes during a review.
4. **Standup updates** — Include only when requested or part of the user's established routine. Reuse the current week's notes. Count only work that actually happened. Plans, status housekeeping, and previously reported results do not count as yesterday's accomplishments.

## Standup notes

If the user asks only for standup notes, return just this section. Use a meeting time only when supplied or verified. Otherwise omit it. Follow the user's workweek and reporting cadence. The example below illustrates a Monday–Friday schedule. Adapt it to the actual first, second, and subsequent workdays.

| Day | What to include |
|---|---|
| Monday | Recap last week and plan this week. Identify priorities, blockers, and open questions. |
| Tuesday | Reuse Monday's outline. If missing, reconstruct it once from verified evidence. Add Monday's actual progress, completions, and blockers to produce the standup outline. |
| Wednesday through Friday | Update the outline only with the previous workday's actual progress and necessary changes to the plan. |
| Ad hoc checks on weekends or days off | Report only actionable changes and explicit timing requirements unless the user also requests standup notes. |

Write both parts in the first person and list the newest dates first.

- **Progress notes** — Include dates, facts, evidence links, and relevant blockers.
- **Speaking notes** — Briefly say what I finished. Mention plans and requests for help only when supported by the evidence. If no progress is verified, say so instead of inventing an update.

## Report format

Lead with the change that needs the most attention. Omit empty entries and list each action only once per parent task. Fold subtask outcomes and blockers into the parent. If nothing is new or actionable, say so briefly. Distinguish a failed check from a verified lack of change. Suggest only necessary changes to titles or section placement and leave them unapplied.
