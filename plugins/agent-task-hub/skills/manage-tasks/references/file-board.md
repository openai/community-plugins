# Markdown task boards

Use only the Markdown board the user selected in the workspace. If the path or the target row is ambiguous, ask for clarification before writing. If a different client opens the same board, read that file again. Keep all writes within that board. With no file access, provide proposed rows or a briefing based on the supplied list.

## Read and update

- Read before writing. Create a missing file only on request, starting from the [board template](../assets/task-board.md) in the user's language. Preserve existing text, columns, links, and unrelated rows.
- Use each row's stable ID or linked ID as its identity. For new entries, retain a supplied ID or assign an unused one. If an ID already denotes different work, ask before reusing it. An identical request should leave the row unchanged.
- A request to update a task on the designated file board authorizes the corresponding row change. Apply the [task lifecycle](task-lifecycle.md) to the Section column and row order. A new section value needs no separate heading. Escape literal pipes in Markdown cells, including title separators.
- Use Parent ID to link children. On a [handoff](handoff.md), keep the successor's ID, inherit the original position, and point continuing children at the successor. Record the predecessor and its outcome in the history table. For stopped tracking, leave the successor blank.
- After an edit, reread the file. Verify the affected IDs, titles, sections, order, and relationships. A briefing or request for advice never writes to the file.
