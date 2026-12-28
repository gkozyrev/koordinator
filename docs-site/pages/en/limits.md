# Scope and security

Distinguish local preview features from plans and protect workspace data.

## Available today

Use project tasks, checklists, shared area keys, questions, decisions, task attachments, versioned documents and linear review steps. Browser users and [MCP clients](@mcp) work with the same project records. The legacy server.py uses a different authorization model.

## Planned

Automatic interpretation of conflicting text, external file editing and managed tenant isolation are unavailable. Semantic search and connectors such as GitHub, Slack and Google Drive are proposals without release dates. Site search covers these public guides only.

## Trust boundary

Use sample data on a trusted machine and keep the portal on loopback. Organizations share a process and OS account. Operators can read the data. Use separate databases and roles for independent trust boundaries. Protect credentials and backups outside version control.

There is no supported production release. Report vulnerabilities privately through GitHub Security where available. Otherwise ask the maintainer for a private channel without disclosing details. Include a synthetic reproduction and affected roles. Omit credentials and customer records.
