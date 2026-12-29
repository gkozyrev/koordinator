## Koordinator 1.0.0 · Work contexts and team memory

- Keep personal materials private, share selected contexts with people or groups, and preview changes to visibility. Organization-level visibility still requires project access.
- Search accessible memory from the portal or MCP. Use Ctrl/Cmd K for project search. External sources and model providers are optional and require configuration.
- Delegate memory operations separately from project or invitation management. Existing agents receive no new memory grants. Connect your AI accepts an expiration date (00:00 UTC) or explicit non-expiring access. Revoke unused credentials.
- Browse project documents, write drafts, review versions and report issues against existing tasks. Project tasks, documents and attachments retain project-level permissions. **Use Work contexts for restricted information.**

[User and operator guide](https://github.com/gkozyrev/koordinator/blob/v1.0.0/docs/MEMORY.md) · [Руководство](https://github.com/gkozyrev/koordinator/blob/v1.0.0/docs/MEMORY_RU.md)

## Upgrading an existing server

For the unmodified Linux release installation on 0.1.0, 0.2.0 or 0.2.1, download the **new** attached update.sh into the original installation directory and run `sh update.sh` there. Keep the existing Compose project, configuration and both volumes. Allow a maintenance window. The script pulls the app image, saves credentials and configuration, stops the app for a database backup, checks the archive inventory, pins 1.0.0 and waits for health. Store a protected copy off-host. Test recovery on an isolated instance. Custom installations should follow [START.md](https://github.com/gkozyrev/koordinator/blob/v1.0.0/START.md#update-a-release-installation).

Startup migrates project schemas through 013 in one transaction. If a migration fails PostgreSQL rolls back the transaction. Preserve logs privately. If startup fails after commit, fix forward or restore the corresponding pre-upgrade backup before starting an older image. A downgrade alone cannot reverse the schema. Restore can lose writes made after the backup.

Verify existing logins, projects, attachments and agent access. Reconnect MCP clients to refresh tools. Check a private context with a second account before sharing real material.

## Limits

PostgreSQL is required for memory. Legacy project exports exclude memory. Use full database backups. Upstream permission changes may take up to the configured refresh interval (default 300 seconds) to apply. Released standalone excerpts and copies already delivered to clients are independent of later revocation. External integrations have limited live verification. See the [acceptance report](https://github.com/gkozyrev/koordinator/blob/v1.0.0/docs/proposals/memory/acceptance.ru.md).
