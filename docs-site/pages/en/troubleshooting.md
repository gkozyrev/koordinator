# Troubleshooting

Diagnose a missing setup link, an empty workspace, database errors or denied MCP calls.

## No setup link

Check that KOORDINATOR_SETUP=1 is set for serve and the catalog is empty. Existing owners sign in normally. After a restart use the latest link. For a busy port restart with `serve --port 8892` and update browser and client URLs.

## Empty project list

Check the original database and resolved --root before running list. A different path can initialize a separate catalog. Restart serve after CLI creation of organizations or projects. Sign in again after restart.

## Database connection failed

Check `pg_isready -d "$KOORDINATOR_DSN"` then `psql "$KOORDINATOR_DSN" -c 'select current_database(), current_user'`. Verify CONNECT and CREATE privileges. The portal cannot fall back to SQLite. Share only redacted error types and SQLSTATE.

## MCP access denied

Check the port, organization key and Bearer configuration. Verify grant expiry, sponsor access and explicit project with [the read-only calls](@mcp). For a stale task revision reread the task and reconcile changes before retrying.
