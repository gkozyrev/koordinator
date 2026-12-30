# Back up and restore Koordinator

Open **Server settings → Backups** as a server administrator. **Back up now** queues a copy. Refresh to see the last successful time in UTC, size, folder name or error. The portal checks the queue every 30 seconds. **Enable daily backups** runs a copy when the last successful one is at least 24 hours old, or immediately if none exists. After failure the scheduler retries after an hour. Pausing the schedule leaves pending and running copies intact.

## What to keep

Each completed folder contains a PostgreSQL custom archive named `database.dump` and the local Drive objects referenced by the same database snapshot in `storage/`. The latter directory can be absent when there are no local objects. The worker reads back the archive with pg_restore and checks file sizes before publishing the folder. It only includes the catalog and project schemas for this installation.

The standard location is `/storage/.backups/<catalog-schema>/<folder>` inside the application container. Custom installations can set `KOORDINATOR_BACKUPS` to a persistent directory writable by the application user. Install pg_dump and pg_restore matching the PostgreSQL server on the application host for non-container installations.

- The default location shares the Drive disk. Schedule copies only after planning capacity. Each run writes a full copy. There is no automatic expiration or off-site upload.
- Store completed folders in protected off-host storage. Keep credentials, deployment settings, encryption material and S3 object backups separately. The archive contains private content and account data.
- A missing archive or failed copy requires operator attention. Check available disk space, directory ownership, client versions, database reachability and missing local objects. Refresh the status after a manual retry.

## Restore rehearsal

Use an isolated installation, an empty database owned by the application role and a fresh storage directory. Keep the same absolute Koordinator root used to derive schema names (normally `/koordinator`). Keep the portal stopped while restoring. Use a protected PostgreSQL service definition or password file. Set RESTORE_DSN to the isolated database and SNAPSHOT to the completed folder.

```sh
pg_restore --exit-on-error --single-transaction --no-owner --dbname="$RESTORE_DSN" "$SNAPSHOT/database.dump"
```

Copy the contents of the snapshot's storage directory into the new Drive root, preserving paths and giving the app user read and write access. Restore any external objects and configuration to isolated equivalents. Start the matching application version with the restored database. Verify sign-in, membership, a known document, a versioned file and MCP access. Review scheduled backups and permissions, including credentials revoked after the snapshot, before letting users connect. A restore reflects the snapshot time and cannot recover later changes.
