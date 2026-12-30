## Koordinator 1.2.0 · Drive and AI providers

This minor release adds file storage and optional model integrations. Existing attachments remain readable without a bulk conversion.

- Upload personal files, keep versions and link files to tasks, articles or work contexts. Drive checks the source permissions for previews, search and downloads. Tasks and articles have project-wide visibility.
- Keep new files on a local volume or configure private S3-compatible storage. See [Drive and storage](https://github.com/gkozyrev/koordinator/blob/v1.2.0/docs/STORAGE.md) for indexing, format controls, backups and optional migration of existing attachments.
- Choose DeepSeek, Ollama or compatible endpoints for classification, file descriptions and image recognition. Configure embeddings separately. Set context restrictions and an estimated monthly budget in [AI providers](https://github.com/gkozyrev/koordinator/blob/v1.2.0/docs/AI.md). New profiles require explicit selection. Existing model settings remain active.

## Upgrading an existing server

For the unmodified Linux release installation on 0.1.0, 0.2.0, 0.2.1, 1.0.0, 1.0.1 or 1.1.0, download the attached update.sh into the original installation directory and run `sh update.sh` there. Keep the same Compose project. Allow a maintenance window. The script pulls the app image, saves credentials and configuration, stops the app for a database backup, checks the archive inventory, adds the storage volume, pins 1.2.0 and waits for health. Store a protected copy off-host.

For custom installations, [merge the storage mount and environment setting](https://github.com/gkozyrev/koordinator/blob/v1.2.0/START.md#update-a-release-installation) before updating the image. Include pgdata, credentials, storage and connected buckets in future backups. Verify sign-in, project access, old attachments, a new upload after restart and MCP connectivity.

Startup applies catalog migrations through 005 and project migrations through 016. If startup fails after migration, fix forward or restore the matching pre-upgrade backup and configuration before starting the previous image. Restoring a backup can lose later writes.

## Limits

External S3 and DeepSeek integrations were tested with simulated services. Verify your provider with nonsensitive material before sending private files. Budget estimates may differ from actual charges. Previously shared copies remain independent of later permission changes.
