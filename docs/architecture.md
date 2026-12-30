# Architecture

[Overview](../README.md) · [Operator guide](LOCAL.md) · [Security](../SECURITY.md)

## Runtime modes

| Entry point | Purpose | Default storage |
| --- | --- | --- |
| `python local.py serve` | Organization selector, project roles, web UI and MCP | PostgreSQL via `KOORDINATOR_DSN` |
| `python server.py` | Original project server with environment-based credentials | `coordination.sqlite3` beside the root script, overridable with `COORDINATION_DB` |
| `python server.py` with `COORDINATION_LEGACY_ORG` | Compatibility bridge for a copy of one organization's data | Existing project databases plus a binding manifest |

Compose runs the portal and PostgreSQL on a private network. See [setup and migration](POSTGRES.md). The two server.py modes retain SQLite for compatibility.

The resolved `--root` path (default `/koordinator`) identifies a catalog schema. It holds passwords, session key, memberships, administrator grants, organization-scoped agent digests and the project registry. Each project schema derives from the catalog, organization key and project slug. Startup validates each binding. Transactions set a local search path and use a consistent snapshot for reads. Writers acquire a transaction advisory lock per project before checking revisions and rights. Grants lock the catalog first and update identities, permissions and events atomically. Separate projects can write concurrently.

Schemas isolate application queries within one database role. For independent trust boundaries use separate databases and roles. The portal still keeps sessions and routing in memory. Restart after external provisioning. Horizontal scaling requires shared sessions, registry refresh and connection capacity planning.

## Organization workspace

```mermaid
flowchart LR
    Browser --> Portal
    Agent -->|Bearer token| MCP
    Portal -->|Session| Web[Web views]
    Portal --> MCP[MCP tools]
    Web --> Workspace
    MCP --> Workspace
    Workspace --> Store
    Workspace --> DB[(Project schema in PostgreSQL)]
    Store --> DB
```

1. [local.py](../koordinator/local.py) provisions a workspace and starts the loopback server. [directory.py](../koordinator/directory.py) resolves organizations, user memberships, projects and agent identities.
2. [portal.py](../koordinator/portal.py) routes browser sessions and organization MCP requests. [dashboard.py](../koordinator/dashboard.py), [dashboard_views.py](../koordinator/dashboard_views.py) and [office.py](../koordinator/office.py) render HTML. [browser_actions.py](../koordinator/browser_actions.py) handles task forms. No frontend build is required.
3. [server.py](../koordinator/server.py) exposes MCP tools. The organization endpoint is `/w/<organization-key>/mcp`. Pass the project identifier explicitly. A scoped agent can request project context and propose changes. The agent role cannot download or upload files.
4. [workspace.py](../koordinator/workspace.py) applies project roles and manages processes, document versions, issues and events. [store.py](../koordinator/store.py) persists tasks, questions, decisions and attachment metadata. [Drive](STORAGE.md) stores new file contents on disk or in a configured S3 bucket. Legacy attachment bytes remain readable until migration. Overlap detection compares area keys on unfinished tasks within a project.

The browser and MCP paths share project data. Test permissions through both paths when changing access rules. The original server has a separate authorization model covered by [compatibility tests](../tests/test_bridge.py).

## Project memory

The PostgreSQL portal adds [memory operations](MEMORY.md). The web forms and MCP tools use the same validated commands in [memory](../koordinator/memory/). [authorization.py](../koordinator/authorization.py) resolves project membership and the sponsor ceiling. Memory applies context, team, category, origin and delegation checks inside this boundary. Existing project tasks, review workflows, files and decisions remain project-wide. Use a private memory context for unpublished material. A shared task or attachment does not become private when referenced by a note.

Project tables hold intake versions, processing leases, fragments, graph edges, derived-document dependencies, policies and a separate access-controlled audit. The portal worker polls configured sources and indexes versions. Failed jobs retry with a delay, expired leases can be reclaimed and stale completions cannot overwrite newer versions. The common authorization layer filters before ranking. The cross-project search uses one organization snapshot. Separated installations do not exchange data.

Restore the catalog and project schemas together under the same root. Keep operator provider configuration separate. A database operator can read all project data. Upstream revocation becomes effective on receipt of an updated ACL, a failed refresh or expiry of the current authorization window. Clients may retain answers already returned. Review the [acceptance notes](proposals/memory/acceptance.ru.md) for test coverage and limitations.
