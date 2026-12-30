## Koordinator 1.2.3 · Access, MCP diagnostics and backups

- Editing an active project role preserves its expiration date.
- Under **Organization settings → Members**, admins can assign organization admins or revoke a member’s access to every project in the organization. This also disables their sponsored AI grants and issued invitations. Account history, other organizations and server roles stay intact.
- **Server settings** manages server admins and backup scheduling. On upgraded installations without a server admin, the operator can grant the initial role with `docker compose exec coordinator python local.py server-admin USERNAME`.
- **Connect your AI** shows authenticated MCP activity and errors by key. Check access on the server, then ask the client to run `project_overview` to verify the complete connection.
- Backups are opt-in. The default destination shares the local storage volume. Monitor space, keep copies off-host and protect S3 separately. See the [backup and recovery guide](https://github.com/gkozyrev/koordinator/blob/v1.2.3/docs/BACKUPS.md).

## Upgrading an existing server

For the unmodified Linux release installation on 0.1.0, 0.2.0, 0.2.1, 1.0.0, 1.0.1, 1.1.0, 1.2.0, 1.2.1 or 1.2.2, download the attached update.sh into the original installation directory and run `sh update.sh` there. Keep the same Compose project. Allow a maintenance window. The script pulls the app image, saves credentials and configuration, stops the app for a database backup, checks the archive inventory, adds the storage volume if missing, pins 1.2.3 and waits for health. Store a protected copy off-host.

Back up storage and any connected buckets separately. For custom installations predating Drive, [merge the storage mount and environment setting](https://github.com/gkozyrev/koordinator/blob/v1.2.3/START.md#update-a-release-installation) before updating the image. Include pgdata, credentials, storage and connected buckets in future backups. Verify sign-in, project access, old attachments, a new upload after restart and MCP connectivity.

Startup applies catalog migrations through 007 and project migrations through 016. If startup fails after migration, fix forward or restore the matching pre-upgrade backup and configuration before starting the previous image. Restoring a backup can lose later writes.

## Limits

External S3 and DeepSeek integrations were tested with simulated services. Verify your provider with nonsensitive material before sending private files. Budget estimates may differ from actual charges. Previously shared copies remain independent of later permission changes.
