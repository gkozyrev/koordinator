# Product direction

[Koordinator](../README.md) starts with teams of 2–20 people who use different AI tools to deliver one result. A new teammate should be able to find the current decision, its reason and the materials it affects.

## First pilot

Run the [campaign exercise](../README.md#one-campaign-two-deadlines) and compare it with a similar launch using the team's usual tools. Record the lead's coordination time, including time spent maintaining Koordinator, and count repeated explanations. Ask a new participant to find the approved deadline and explain where it came from.

## What works today and what comes next

These are areas of one application. The proposed capabilities have no release dates.

| Area | Local preview | Proposed direction |
| --- | --- | --- |
| Tasks | Owners, status, checklists and shared area keys | Suggest related work across departments and explain each match |
| Agents | Scoped MCP tools and time-limited grants | Notify affected participants when a decision changes |
| Drive | Versioned files, task attachments, local storage and S3 profiles | External catalog indexing and dependency tracking |
| Knowledge | Private contexts, classified fragments, evidence links and optional semantic search | More source adapters and richer indexing |
| Decisions | Questions, recorded answers and an event log | Give the responsible person one review queue with consequences of delay |
| Flow | Linear processes with review steps | Connect approvals to evidence of delivery and acceptance |

A useful future test for Drive is a price change. Can the team identify every proposal that needs review and see which version each author used?

Managed hosting, billing and isolation for independent customers are future work. The local preview does not automatically detect contradictory text or edit external files.

## External integrations

The [memory guide](MEMORY.md) covers the project catalog, JSON polling, signed webhooks and public GitHub issue reads available in this checkout. The following workflows are proposals beyond those adapters.

Teams should be able to start with Koordinator’s own tasks, documents and decisions, connect existing systems, or mix both in one project. An administrator connects each service once. Teammates use their existing Koordinator MCP connection to work across the sources they can access.

### Proposed rollout

| Priority | Source | First read-only use |
| --- | --- | --- |
| 1 | GitHub | Link a task to the pull request that implements it and check whether it merged |
| 2 | Notion | Find the current brief and cite the page behind a decision |
| 3 | Linear and Jira | Check ownership, status and blockers for a release |
| 4 | Slack | Link a recorded decision to the conversation that explains it |
| 5 | Google Drive | Locate the source file and identify the version used for a task |

Later candidates include Confluence for documentation, Trello and Asana for tasks, Telegram and Microsoft Teams for discussions, GitLab for development, and Google Calendar and Outlook for meetings and availability.

### Access and synchronization

- Start with read-only lookups. Respect both the user's source permissions and the scope of the Koordinator grant, including for cached results and citations. A shared connection must never expand access.
- Link related records across services. Show the source and last check time, and flag conflicting or unavailable information. Keep an audit trail of connector activity.
- Add scoped write actions and two-way synchronization later. Define which system owns each field, handle concurrent edits and prevent duplicate updates.

A pilot should let a teammate ask whether a release is ready and trace the answer to an approved brief, a merged change and an outstanding task. Repeat with a teammate who cannot access the brief and verify that the answer and citations reveal none of its contents.
