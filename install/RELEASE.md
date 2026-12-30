## Koordinator 1.2.5 · Task attachments and project search

Standard MCP keys can now attach files to their own tasks, including completed tasks. This applies to existing standard keys on upgrade. Sponsors can disable uploads under Connect your AI → Active connections → Key permissions. Listing and downloading project attachments, assigning tasks and managing workflows require separate grants. Drive and memory permissions remain separate.

Search tasks, documents, questions, findings, accessible memory and indexed files locally. The optional AI expansion sends only the query to the configured model. The project_search MCP tool runs locally with the caller's permissions. Allow time for search index creation on large databases.

## Upgrading an existing server

Back up Drive files and external buckets separately before upgrading. The update script saves the database, credentials and configuration.

For the unmodified Linux release installation on 0.1.0, 0.2.0, 0.2.1, 1.0.0, 1.0.1, 1.1.0, 1.2.0, 1.2.1, 1.2.2, 1.2.3 or 1.2.4, download the attached update.sh into the original installation directory and run `sh update.sh` there. Keep the same Compose project. Allow a maintenance window. The script pulls the app image, saves credentials and configuration, stops the app for a database backup, checks the archive inventory, adds the storage volume if missing, pins 1.2.5 and waits for health. Store a protected copy off-host.

Back up storage and any connected buckets separately. For custom installations predating Drive, [merge the storage mount and environment setting](https://github.com/gkozyrev/koordinator/blob/v1.2.5/START.md#update-a-release-installation) before updating the image. Include pgdata, credentials, storage and connected buckets in future backups. Verify sign-in, project access, old attachments, a new upload after restart and MCP connectivity.

Startup applies catalog migrations through 007 and project migrations through 018. If startup fails after migration, fix forward or restore the matching pre-upgrade backup and configuration before starting the previous image. Restoring a backup can lose later writes.

## Limits

External S3 and DeepSeek integrations were tested with simulated services. Verify your provider with nonsensitive material before sending private files. Budget estimates may differ from actual charges. Previously shared copies remain independent of later permission changes.
