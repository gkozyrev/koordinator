## Team invitations and delegated AI access

Invite individuals by private link or email, review group join requests and delegate selected operations to your AI. Existing agents receive no new privileges automatically. See [Team access](https://github.com/gkozyrev/koordinator/blob/v0.2.0/docs/INVITATIONS.md).

## Upgrade from 0.1.0

For a standard Linux installation, download the attached update.sh and run `sh update.sh` in the original installation directory. The old installer pins 0.1.0. Pulling alone will keep that pin. The updater downloads the image first, pauses the app for a private database backup, pins 0.2.0 and waits for health. Keep the backup private and copy it off the host. Inventory validation does not replace a restore test.

For custom environments use [START.md](https://github.com/gkozyrev/koordinator/blob/v0.2.0/START.md#update-a-release-installation). Startup applies catalog 003–004 and project 003 together in one transaction. If migration fails, PostgreSQL rolls back the transaction. If startup fails after commit, fix forward or restore the matching pre-upgrade backup before downgrading. Keep both volumes. Verify sign-in and existing projects. Reconnect MCP clients to refresh tools.
