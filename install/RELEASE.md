## Koordinator 1.1.0 · Redesigned workspace

- Switch companies and projects from the same navigation bar throughout the portal.
- Filter the knowledge base and preview Markdown before saving a draft.
- Browse questions, decisions and findings alongside their details.
- Invite teammates through personal invitations or group links. Manage AI connections and expiration dates from the project menu.
- Submit forms through the configured HTTPS origin. Existing credentials and access rules are unchanged.

For a remote installation configure the [public HTTPS origin](https://github.com/gkozyrev/koordinator/blob/v1.1.0/START.md#first-sign-in). No schema changes since 1.0.0. Upgrades from 0.x include [team memory](https://github.com/gkozyrev/koordinator/blob/v1.1.0/docs/MEMORY.md).

## Upgrading an existing server

For the unmodified Linux release installation on 0.1.0, 0.2.0, 0.2.1, 1.0.0 or 1.0.1, download the **new** attached update.sh into the original installation directory and run `sh update.sh` there. Keep the existing Compose project, configuration and both volumes. Allow a maintenance window. The script pulls the app image, saves credentials and configuration, stops the app for a database backup, checks the archive inventory, pins 1.1.0 and waits for health. Store a protected copy off-host. Test recovery on an isolated instance. Custom installations should follow [START.md](https://github.com/gkozyrev/koordinator/blob/v1.1.0/START.md#update-a-release-installation).

Startup migrates project schemas through 013 in one transaction. If a migration fails PostgreSQL rolls back the transaction. Preserve logs privately. If startup fails after commit, fix forward or restore the corresponding pre-upgrade backup before starting an older image. A downgrade alone cannot reverse the schema. Restore can lose writes made after the backup.

Verify existing logins, projects, attachments and agent access. Reconnect MCP clients to refresh tools. Check a private context with a second account before sharing real material.

## Limits

PostgreSQL is required for memory. Legacy project exports exclude memory. Use full database backups. Upstream permission changes may take up to the configured refresh interval (default 300 seconds) to apply. Released standalone excerpts and copies already delivered to clients are independent of later revocation. External integrations have limited live verification. See the [acceptance report](https://github.com/gkozyrev/koordinator/blob/v1.1.0/docs/proposals/memory/acceptance.ru.md).
