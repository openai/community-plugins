# Creative Figma CLI privacy notice

[Creative Figma CLI](README.md) is an independent, open-source tool distributed under the [MIT License](LICENSE). The marketplace plugin provides instructions for your agent. Live design work also requires the separately installed `creative-figma` command, your own Figma account and access to the selected file.

## What happens when you use the tool

The CLI reads file and page identifiers, layers, text, styles and geometry to inspect a design, plan edits and check their results. It can export images for verification. The default Autonomous mode lets your agent make requested changes without a separate confirmation for each write. Changes in Figma can be visible to collaborators.

The Desktop bridge communicates with the CLI on your machine. The optional Chrome workflow uses a dedicated browser profile. Figma handles your account, document storage and synchronization. Your agent may send prompts, command output and any files it reads to its provider according to its settings. Use only trusted recipes and check what your agent is allowed to read and share.

The distributed skill and CLI do not include publisher analytics or upload designs or operation records to a Caferati server. Figma, your agent, marketplaces and package hosts handle data under their own terms.

## Local records and removal

The CLI keeps local records for verification and [recovery](https://github.com/rcaferati/creative-figma-cli/blob/v0.1.5/docs/recovery.md). These can include identifiers, layer content, image exports, proposals, authorization records and results. The default home is `~/.creative-figma`. A custom `CREATIVE_FIGMA_HOME` changes where records are stored. The [Chrome profile](https://github.com/rcaferati/creative-figma-cli/blob/v0.1.5/docs/browser.md) can retain signed-in sessions. Protect these directories and keep them out of shared repositories.

Records can remain after a session ends. Resolve any interrupted operations first. Stop the associated workers and close the dedicated profile before removing records you no longer need. Removing them can prevent verification and recovery. Deleting local data does not undo changes in Figma or remove copies held by other services.

## Support

For privacy questions, contact [Rafael Caferati](mailto:Rafael@caferati.dev). Avoid posting private designs, access links, logs, or session credentials in public issues.
