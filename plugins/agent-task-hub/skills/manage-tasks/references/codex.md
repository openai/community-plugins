# Codex desktop operations

Check which tools and parameters the current session supports. The names below refer to common desktop tools. The CLI, cloud sessions, and other clients may offer fewer capabilities. Use official tools. Never write directly to client databases, caches, or settings. If the tools are unavailable, follow [SKILL.md](../SKILL.md) to work in read-only mode or use a task list the user specifies.

## Identify threads and sections

1. Call `list_threads(limit=50)` and inspect the `recent` results. Parse the structured response first and keep the raw response in memory for this run. Check for unavailable hosts or sources. Use `sections[].itemKeys` and `sectionId` to determine membership and order. Recent summaries cover only a subset of tasks.
2. Parse each `codex://threads/…` link the user provides. Preserve the source, real thread ID, and optional `hostId`. Interpret keys by entity type. Never pass a project key or a full `itemKey` as a `threadId`. Do not assume a cloud thread is local. Identify the hub by its explicit ID and source. Pinning alone is only a clue.
3. If a summary is missing or stale, call `read_thread` for the latest turn. Expand to at most 10 recent turns as needed. Omit tool output when possible. If a title match could refer to the wrong repository or a different PR with the same number, verify the target before writing. An unread flag does not establish whether anyone has handled the task.

## Resolve temporary keys

A `codex:thread:local:client-new-thread:*` key alone proves neither a duplicate nor a failed move. Check the identity using official read-only tools.

If the link to a real thread remains unverified, report the affected entry and continue with clear targets. Never guess from titles or order, write using a temporary ID, or repeat a move to fix the displayed key.

## Make authorized changes

Match sections by their role on the board. Keep existing labels in their original language. Use the conversation language for new labels unless the user specifies otherwise.

- **Create sections.** Use `create_sidebar_section` and confirm each ID from the response. Add only requested sections in the chosen order or the [template order](task-lifecycle.md), preserving the relative order of existing sections. If you cannot distinguish sections with identical names, clarify their roles first.
- **Rename a thread.** Call `set_thread_title` with the target `threadId` and the correct source.
- **Move or pin a thread.** Call `move_thread_to_sidebar_section` with the source, host, `threadId`, and destination `sectionId` as supported. Verify that any temporary pin has been cleared after a move into a custom section. Use `"pinned"` to pin a thread and `null` to remove it from a custom section or unpin it. Keep the thread in its original project.
- **Position threads.** Prefer `beforeThreadId`. To place a batch at the top, find the first thread in the original list outside the batch. Insert each thread before that same anchor in input order. If the section is empty, append each thread in order and verify the result. Never guess an anchor.
- **Reorder a section.** Use `reorder_section` only when a full reorder is necessary and you have verified all members. Supply every thread ID in the section exactly once in a single call. Preserve the relative order of unspecified threads. Do not reorder all sections to move one thread.

## Verify changes

Call `list_threads` again to confirm that each thread appears only in its intended location and that pin status and order are correct. Use `read_thread` to verify the real ID and title. Resolve any temporary keys again as described above. For a handoff, verify both the old and new threads.

Make the original thread links clickable and retain host parameters for nonlocal threads. If the results differ from the request, report only what you verified and what remains unresolved.
