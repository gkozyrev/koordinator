# Drive and storage

See [AI providers](AI.md) for project routing, DeepSeek and optional monthly budgets.

Open **Drive** inside a project. Workers and leads can select several files, enter a folder such as `Brand/Logos` and upload. The folder is part of the logical path. Reusing the same path creates a new version. Search by filename or folder. **Copy Markdown** copies a reference to that exact version for task descriptions and knowledge articles. PNG, JPEG, GIF and WebP support inline display. Other files download as attachments. Remote images in Markdown stay disabled.

New task uploads appear under `Tasks/<task>/<filename>`. The original task attachment remains pinned to its version. The task form and MCP attachment tools retain the 2 MiB limit. For larger files upload in Drive and paste the Markdown link. Existing project permissions still apply. Viewers cannot retrieve files. MCP keys need a separate grant to list or download attachments. Do not send signed storage URLs to others.

## File visibility

New uploads default to **Personal**. Only the uploader can open them. A project lead or organization administrator has no automatic access to another person's files. People who operate PostgreSQL, storage and backups have infrastructure access and must be trusted.

Choose **Project**, a task or an article to share with project members who have file access. Tasks and knowledge articles currently have project-wide visibility. A Drive link in a document does not expand the file audience. Equal paths in different audiences have separate version histories. During upgrade, old standalone files become personal to their respective authors. Existing task attachments keep the task audience. Version numbers can change after the split. IDs and links stay stable.

For contexts, memory records and derived results, the portal also checks the live memory policy, including dependencies on original versions. A file attached to a result version follows that version. A tag never grants access. Previews, text, search hits and space totals follow the same checks. Uploaded files are not included in the agent's memory search. MCP attachment grants do not grant Drive browsing rights.

**Add to knowledge base** creates an independent project-visible draft from a personal, project, task or article MD/TXT file. It requires an explicit title. The existing editor supports up to 8,000 characters. Context-bound files cannot be promoted through this action. Revoking source access cannot recall a shared copy or a previous download.

## MCP key permissions

Open **Connect your AI → Active connections → Key permissions** as the key sponsor in the relevant project. Save to change the next request without replacing the token. The same choices are available at creation. Use `project_overview` to check effective permissions. New keys and existing keys without custom permissions default to read, write and upload to their own tasks. Explicit settings are preserved.

| Permission | What it allows |
| --- | --- |
| `read` | Read project content. Included while the key and sponsor retain project access. |
| `write` | Update project content. Turn this off for a read-only key. |
| `attachment_add` | With write, upload up to 2 MiB per attachment on tasks owned by this key, including completed tasks. |
| `attachment_get` | List and download task attachments throughout the project, even without write. |
| `assign` | With write, create tasks for other project members. |
| `manage` | With write, view the project roster and administrative events, draft processes and start published workflows. |

The default permissions let an agent attach reports without downloading other files. Uploaded attachments are visible to people with project task file access. Other keys, personal Drive files, memory delegation, invitation delegation and human approvals are independent. Sponsor permissions bound each request. Losing a role can suspend a grant and restoring it can reactivate the grant. Revoking and reissuing project access for the key resets its options. Permission changes are recorded in the project log.

## Project indexing

A project lead can open **Drive → File processing**. The first column enables processing for a format. The AI column permits a separate, one-off author request. Settings do not send files to a model. Local processing is asynchronous. Refresh Drive to see new tags and status.

| Format | Default | Local processing |
| --- | --- | --- |
| Markdown, plain text | On | UTF-8 text including Markdown syntax |
| JSON, YAML | On | Text and top-level types |
| CSV, TSV | On | Text and inferred column types |
| ZIP | On | Member names and declared sizes only, no member extraction or model calls |
| PDF | Off | Embedded text, no scanned-page OCR |
| DOCX | Off | Paragraphs and tables |
| XLSX | Off | Worksheet names and cell values, no formula execution |
| PNG, JPEG | Off | Requires a vision model for OCR, descriptions and tags |

The worker reads enabled formats from storage, including previously uploaded versions. Account for object retrieval charges. Parsing runs in a separate process with a timeout. The indexing budget is 16 MiB per input and 200,000 characters of text per version. Larger files remain downloadable. Long text is marked partial. ZIP listings are limited to 10,000 entries. The index is not a malware scanner. Indexing never runs uploaded programs.

Drive and project search query PostgreSQL full-text tokens, paths, source titles and tags. System tags identify author, source and format. Inherited labels come from task areas, document kind and memory labels. Keyword categories and optional model tags add classification. PostgreSQL holds the extracted text, tags and GIN index. Treat its backups as containing readable source content. Disabling a format invalidates its active index and pending requests. Rebuilding does not replay model calls.

## Optional model connections

Use the existing private KOORDINATOR_PROVIDERS file. Merge profiles under the corresponding organization and project in models. Use a chat completions endpoint with JSON output in choices[0].message.content. Use a vision-capable model for images.

```json
{
  "organization-key": {
    "main": {
      "models": {
        "files": {
          "enabled": true,
          "url": "https://provider.example/v1/chat/completions",
          "model": "text-model",
          "token": "replace-locally",
          "max_chars": 6000,
          "max_tokens": 500
        },
        "vision": {
          "enabled": true,
          "url": "https://provider.example/v1/chat/completions",
          "model": "vision-model",
          "token": "replace-locally",
          "max_tokens": 500
        }
      }
    }
  }
}
```

**Send to AI for tags** sends the first max_chars characters of extracted text, or the complete image, to the configured endpoint. The token setting limits output only. No neighboring files, context titles or chat history are sent. The worker rechecks user access, project settings and applicable memory source restrictions before the call. Disabling a connection cannot cancel a request already sent. Only use providers approved for the material. Text processing remains local when no profile is configured.

## Local installation

The default is `local`. Native installations use `<resolved --root>/storage` or the private directory specified by `KOORDINATOR_STORAGE`. Use a writable directory outside the checkout. The current Compose configuration mounts the persistent `storage` volume at `/storage` for uid 1000. When upgrading an older Compose installation, add that mount and the environment setting from compose.yaml before starting the new application. Keep the same database, project name and namespace.

PostgreSQL stores version records, task links and upload reservations. The file bytes live under opaque project and object keys. A project may use multiple storage locations. Statistics count the logical sizes of all visible recorded versions in the selected project, excluding unconverted attachments, unreferenced objects and provider overhead.

## Optional S3 profiles

Prepare a private bucket with a service credential for bucket inspection, object reads and writes. Allow multipart operations for large server uploads. Keep the endpoint, bucket and keys in an operator-owned JSON file outside the checkout. Only the portal and migration process need read access. Set `KOORDINATOR_STORAGE_CONFIG` to its absolute path. In Compose, mount that file read-only into the coordinator service and use its container path. For example, merge these fields into the service, retaining all original mounts and environment settings.

```yaml
services:
  coordinator:
    environment:
      KOORDINATOR_STORAGE_CONFIG: /run/secrets/storage.json
    volumes:
      - /srv/koordinator/storage.json:/run/secrets/storage.json:ro
```

Obtain the organization key with `python local.py --root /path/to/namespace list`. Each organization maps profile names to connection settings. Example with placeholder values:

```json
{
  "organization-key": {
    "archive": {
      "endpoint": "https://s3.example.org",
      "region": "us-east-1",
      "bucket": "private-materials",
      "access_key": "replace-locally",
      "secret_key": "replace-locally",
      "direct": true
    }
  }
}
```

Use a path-style S3 endpoint with SigV4 and a trusted HTTPS certificate. Use the provider's actual region. Choose unique profile names containing lowercase ASCII letters, digits, underscores or hyphens. Reserve `local` for disk storage. Keep old names, endpoints and buckets stable when adding profiles. Credentials may be rotated in place.

An organization administrator with file access opens **Drive**, chooses a profile and clicks **Check and select**. This checks HeadBucket and changes the default for new files across that organization. Verify a small upload and download to test write permissions and browser CORS. Existing versions keep their recorded location. A missing profile causes an error rather than writing to another disk.

Direct uploads use a signed PUT valid for 15 minutes with a fixed size, attachment disposition and `If-None-Match: *`. Use a provider that enforces conditional writes. Set bucket CORS to allow the exact portal origin, PUT, and the Content-Type, Content-Disposition and If-None-Match headers. The browser sends the object to the bucket. The portal checks its size using HEAD before publishing the version. Personal and memory-bound files stream through the portal. Project, task and article downloads use signed GET links valid for five minutes. Already issued links can work until expiry after a permission change.

For providers without conditional PUT or CORS, set `"direct": false`. Server-mediated uploads also handle files over 5 GiB, non-JavaScript clients and task attachments. These requests may use temporary disk space. Inline previews stream through the portal on demand. No preview cache is required.

## Backup and migration

Pause writes. Back up PostgreSQL, local storage, the referenced objects in all buckets and the private configuration together. Restore into an isolated environment using the same namespace and profile names with separate copies of the buckets. Verify downloaded bytes and old Markdown links before reopening writes.

Existing PostgreSQL attachments remain readable after schema upgrade. To export them to the organization's current default, run the following in the same environment as the portal.

```sh
python local.py --root /path/to/namespace migrate-files ORG PROJECT
```

To copy all recorded versions and legacy attachments to one configured backend, use the following command. Replace `archive` with `local` to return to disk.

```sh
python local.py --root /path/to/namespace migrate-files ORG PROJECT --target archive
```

The command prints the number of migrated versions. It reads back each copy and compares SHA-256 before switching the reference. For converted legacy rows the database payload becomes NULL. Completed files stay committed if a later copy fails. Rerun to resume. The target option leaves the organization default unchanged. Existing disk and S3 objects are retained for rollback. Failed or interrupted transfers may leave unreferenced objects and pending uploads. There is no automatic garbage collection. Keep backups private and account for retained copies when budgeting.
