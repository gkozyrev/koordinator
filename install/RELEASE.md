## Connect your AI

Open **Menu → Connect your AI** in a project where you have write access. Choose Codex, Claude Code, Cursor or another MCP client. Each credential is tied to your account and project. Revoke it from the same page. Existing connections keep working. No database changes since 0.2.0.

On macOS or Linux, save the private file in Downloads. Run the displayed command once with Python 3 and curl. The helper registers a local MCP bridge in your user settings and moves the credential to ~/.koordinator. Keep the portal tunnel open and restart the client. Never paste the credential in chat. Other MCP clients use the URL and bearer token directly.

## Update

For a standard Linux installation, download the attached update.sh and run `sh update.sh` in the original installation directory. The updater downloads the image first, pauses the app for a private database backup, pins 0.2.1 and waits for health. Store the backup off the host. Inventory validation does not replace a restore test.

For custom environments see [START.md](https://github.com/gkozyrev/koordinator/blob/v0.2.1/START.md#update-a-release-installation). Upgrades from 0.1.0 also apply catalog 003–004 and project 003 in one transaction. If a migration fails PostgreSQL rolls back the transaction. If startup fails after commit, fix forward or restore the matching pre-upgrade backup before downgrading. Keep both volumes. Verify sign-in and existing projects.
