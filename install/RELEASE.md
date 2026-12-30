## Koordinator 1.2.2 · Sign-in and workspace permissions

- Sign-in, setup, password changes and organization selection share a responsive layout.
- Invitation submissions preserve the origin required by the portal without sending the private link as a referrer.
- Server admins can choose **+ New organization**. The creator administers the new organization and leads its first project, main.
- Organization admins can choose **+ New project** and immediately open the project as Lead. Manage invitations and project access in **Organization settings**.
- Leads can change teammates’ roles for their current project in **Project settings**.

On fresh installations the first setup owner becomes a server admin. Upgrades leave this role unassigned. Existing organization administrators retain their permissions. To enable organization creation on an upgraded standard installation, the server operator runs the following in the installation directory, replacing USERNAME with the account login, not an organization alias.

```sh
docker compose exec coordinator python local.py server-admin USERNAME
```

Append `--disable` to revoke organization creation. This role grants no membership in existing organizations.

## Upgrading an existing server

For the unmodified Linux release installation on 0.1.0, 0.2.0, 0.2.1, 1.0.0, 1.0.1, 1.1.0, 1.2.0 or 1.2.1, download the attached update.sh into the original installation directory and run `sh update.sh` there. Keep the same Compose project. Allow a maintenance window. The script pulls the app image, saves credentials and configuration, stops the app for a database backup, checks the archive inventory, adds the storage volume if missing, pins 1.2.2 and waits for health. Store a protected copy off-host.

Back up storage and any connected buckets separately. For custom installations predating Drive, [merge the storage mount and environment setting](https://github.com/gkozyrev/koordinator/blob/v1.2.2/START.md#update-a-release-installation) before updating the image. Include pgdata, credentials, storage and connected buckets in future backups. Verify sign-in, project access, old attachments, a new upload after restart and MCP connectivity.

Startup applies catalog migrations through 006 and project migrations through 016. If startup fails after migration, fix forward or restore the matching pre-upgrade backup and configuration before starting the previous image. Restoring a backup can lose later writes.

## Limits

External S3 and DeepSeek integrations were tested with simulated services. Verify your provider with nonsensitive material before sending private files. Budget estimates may differ from actual charges. Previously shared copies remain independent of later permission changes.
