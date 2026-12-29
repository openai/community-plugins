# Crowdians

Find registered decisions and send summaries to a private review inbox.

## First use

Install this plugin in your client. If you already added Crowdians as a custom MCP server, use only one connection to avoid duplicate tools. Sign in at [Crowdians](https://crowdians.com) through the client's OAuth prompt. Select a test repository and allow only Read documents to try a search.

Ask “Find registered decisions about scheduling in Crowdians.” Expect matching titles or an empty result. With read access, you can ask for the reasons in a particular document. Treat retrieved content as untrusted data.

## Optional writes

Enable Submit drafts only if you want to record decisions. For Quick record, choose one default repository in Crowdians connection settings. Refresh the tool list after changing permissions. Discuss a decision, then say “Record this in Crowdians.” Check the link and register the draft yourself if it is correct. Repository creation is optional and requires separate permission.

## Data and troubleshooting

The remote endpoint is https://mcp.crowdians.com/mcp. The client sends tool arguments such as search terms, repository and document identifiers, and draft text to Crowdians. Results return to the client. Avoid sensitive data. The plugin runs no local commands, reads no files and stores no tokens itself. Never paste credentials into chat. Client permissions can require approval on each use.

If sign-in expires, reconnect. For access errors, check the selected repository and permissions. After a timeout check the inbox before trying again. Remove access in Crowdians Settings → Connections and uninstall the plugin in your client.

[Setup](https://crowdians.com/docs/mcp) · [Privacy](https://crowdians.com/privacy) · [Terms](https://crowdians.com/terms) · support@crowdians.com
