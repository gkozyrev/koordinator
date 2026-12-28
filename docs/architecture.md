# Architecture

[Overview](../README.md) · [Operator guide](LOCAL_RU.md) · [Security](../SECURITY.md)

## Runtime modes

| Entry point | Purpose | Default storage |
| --- | --- | --- |
| `python local.py serve` | Organization selector, project roles, web UI and MCP | `.local-coordinator/` under the working directory |
| `python server.py` | Original project server with environment-based credentials | `coordination.sqlite3` beside the root script, overridable with `COORDINATION_DB` |
| `python server.py` with `COORDINATION_LEGACY_ORG` | Compatibility bridge for a copy of one organization's data | Existing project databases plus a binding manifest |

Compose runs the second entry point with a mounted data directory. It expects `COORDINATION_REVISION`, `COORDINATION_ENV_FILE` and `COORDINATION_DATA_DIR`. The process runs as UID/GID 1000 and needs write access to the mount. Without `projects.json` the original mode shares a default project among configured accounts. Use the [migration rehearsal](LOCAL_RU.md#репетиция-перехода) before enabling the bridge.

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
    Workspace --> DB[(Project SQLite)]
    Store --> DB
```

1. [local.py](../koordinator/local.py) provisions a workspace and starts the loopback server. [directory.py](../koordinator/directory.py) resolves organizations, user memberships, projects and agent identities.
2. [portal.py](../koordinator/portal.py) routes browser sessions and organization MCP requests. [dashboard.py](../koordinator/dashboard.py), [dashboard_views.py](../koordinator/dashboard_views.py) and [office.py](../koordinator/office.py) render HTML. [browser_actions.py](../koordinator/browser_actions.py) handles task forms. No frontend build is required.
3. [server.py](../koordinator/server.py) exposes MCP tools. The organization endpoint is `/w/<organization-key>/mcp`. Pass the project identifier explicitly. A scoped agent can request project context and propose changes. The agent role cannot download or upload files.
4. [workspace.py](../koordinator/workspace.py) applies project roles and manages processes, document versions, issues and events. [store.py](../koordinator/store.py) persists tasks, questions, decisions and attachment bytes. Overlap detection compares area keys on unfinished tasks within a project.

The browser and MCP paths share project data. Test permissions through both paths when changing access rules. The original server has a separate authorization model covered by [compatibility tests](../tests/test_bridge.py).
