---
name: phageagent-readonly
description: Check PhageScope catalog totals, reconcile record scopes and cite the bundled release. Use live totals only on explicit request.
---

Use only this plugin's catalog tools for this task.

1. For a release summary call `catalog_overview` without arguments. Label
   the data as bundled and include the version, modification date and source.
2. For a claim about that release, map each unambiguous count to the corresponding
   metric. Pass only those integers in `claims` to `check_catalog_counts`.
   If the scope or version is unclear, ask which was meant. Keep rounded estimates
   distinct from exact counts. Never send paragraphs, identifiers or files.
3. Explain differences as reported minus expected. Treat equal values in other
   metrics as possible scope errors. Indexed records include core and mapped
   records. Core proteins are already included in the overall protein count.
4. Only when the user explicitly asks for live PhageAgent totals, call
   `live_catalog_counts` with no arguments. Separate retrieval time from
   release date. Leave nulls unknown. Never infer release identity from counts.
5. On missing credentials, refused access, schema errors or timeouts, stop and
   explain the limitation. Never ask for a token in chat, read secret files,
   retry through another connector or silently fall back to a snapshot.
