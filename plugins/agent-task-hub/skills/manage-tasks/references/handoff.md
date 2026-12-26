# Handoffs and task relationships

## Replace B with A

A is the successor and B is the previous thread. Verify both stable IDs, sources, latest outcomes, sections, positions, and related children.

1. Give A the section and position of B unless the user specifies a different destination. Use A's latest results and B's outstanding work to [name A](naming.md). Carry over relevant priorities, deadlines, and dependencies.
2. When inheriting B's section and position, place A immediately before B. If the user chose a different section or position, place A directly at that destination. Verify A's placement before changing B. Mark B's title as handed off in the hub language and return it to ordinary threads with history intact. Do not mark B complete, archive it, or delete it.
3. Keep confirmed continuing children directly after the new parent. Verify both titles, placements, order, and neighbors. If A cannot be placed, keep B in place. Report partial results and avoid repeated moves.

If only part of B's work moves to A, retain B's other responsibilities and keep B under management.

## Child tasks

- Confirm the relationship from the user, an explicit reference, or a task summary. A `↳` marker signals a child. Shared PRs, similar titles, or adjacency alone cannot identify a parent. Flag missing or ambiguous parents.
- Keep children immediately below the parent in sibling order. Inherit the parent's section, priority, and deadline. Move confirmed children with the parent. Report any position the client cannot guarantee.
- Fold child progress, outcomes, and blockers into the parent. When a child finishes, update its result and retain the marker and placement unless the user explicitly separates it. Keep the parent open until its own scope ends. Never mark unfinished children complete.
- If independent work remains unassigned when the parent is about to close, flag the conflict and clarify ownership first.

## Duplicates and removal

“Are these duplicates?” asks only for a comparison of goals, repositories, numbers, delivery stages, and responsibilities. Investigation, delivery, and review can be separate tasks for the same PR.

Only when duplicates are confirmed and the user explicitly asks to keep one or archive the duplicate, retain their choice or the most recent thread with a complete conclusion. Use reversible archiving for the duplicate and verify the result. If uncertain or only permanent deletion is available, leave both intact.

“Stop tracking” returns the thread to ordinary conversations without completing, deleting, or archiving it. This only ends tracking on the board. External reminders require separate verification.

## Move the hub to another conversation

If asked only to receive a handoff, acknowledge it briefly and wait. When preparing a handoff, include just the current week's standup outline and last update, each active parent's link, section, responsibility, priority, deadline, outcome, dependencies, next action, relevant PR or issue, and child results. Note user exceptions, coverage gaps, and which conversation owns existing automations.

The receiving hub starts with a read-only check. Leave scheduled jobs untouched. Omit private paths, raw history, and credentials.
