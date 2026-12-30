# Deploy a private team workspace

[Русский](TEAM_RU.md) · [Release v1.2.5](https://github.com/gkozyrev/koordinator/releases/tag/v1.2.5) · [Security](../SECURITY.md)

This is the self-hosted edition. Use one trusted Linux server (AMD64 or ARM64) with Docker Compose 2.23.1+, curl, sha256sum and port 8877 available on loopback. The server needs access to GitHub, GHCR and Docker Hub. Use a [public HTTPS origin](../START.md#first-sign-in) for the team. No public registration, external database or AI provider key is needed.

## 1. Operator — install once

Start in an empty private directory outside the checkout and web root. For an existing installation, keep the same directory, Compose project and volumes. Do not initialize a second stack. This helper targets the unmodified v1.2.5 release file only.

Download [koordinator.sh](https://raw.githubusercontent.com/gkozyrev/koordinator/main/install/koordinator.sh) or copy it from this folder. Review it and run:

```sh
sh koordinator.sh
```

The helper verifies the standalone release file, pins the app in a new .env and starts both services. Check that db and coordinator are healthy. If either fails, inspect logs privately and check port availability, registry access and free disk space. Keep the directory, .env, pgdata, credentials and any storage volume. Do not remove volumes to retry.

## 2. Owner — register in the browser

Configure the [HTTPS address](../START.md#first-sign-in).

In a private terminal on the server, from the installation directory, run `docker compose logs coordinator`. Open the latest private setup link on your HTTPS domain. Never forward the logs or link to a chat or agent. The owner chooses the workspace name, login and password (12–256 characters). Sign in on the same site and verify **main**. Registration closes after this step. If an existing installation opens first registration unexpectedly, check the project and volumes before proceeding.

## 3. Operator — issue individual access

Version 1.2.5 supports [personal invitations and shared join links](../docs/INVITATIONS.md) under **Organization settings**. Use the helper below for v0.1.0 or a separate AI credential.

In the same server directory, replace sam with a new teammate login or the owner's existing login. Use a separate invitation for each person.

```sh
sh koordinator.sh invite sam 168
```

The helper creates a worker in main for a new login. Existing active members with write access keep their role and password. Each invitation issues a separate agent credential for 168 hours. Browser access has no automatic expiry. The file contains the organization key, token, human login, initial password (or unchanged marker) and agent login, one per line. Record which agent belongs to each person and its expiry. Deliver only that person's file through a private credential manager. Never commit it, paste it into AI or share the operator's SSH account.

## 4. Teammate — connect

**Menu → Connect your AI** is available to members with write access. Select the project first, choose a client and expiration date (UTC) or No expiration. Create an API key. Copy the MCP URL and key into the client (Bearer authentication), or merge the copied settings into the indicated file. Keep the file private and out of Git. The key is shown once. Revoke it under **Active connections**.

## 5. Verify before real work

- Ask the client to call project_overview for main. Default keys can read, write and attach files to their own tasks. Choose [key permissions](../docs/STORAGE.md#mcp-key-permissions) for download, assignment and workflow management. Reviews require human approval.
- Have the first agent create a sample task. Have a second teammate find it in the browser, ask the agent a question using its **agent login**, and check the reply and recorded decision. Reopen the workspace and confirm the decision persists.
- Copy the [project instructions](../README.md#set-the-rules-once) into the intended project only. Scheduling requires a connected AI client with recurring tasks. Koordinator does not run an AI model or continuously read chats.
- Check browser access independently. Keep credentials, private chats and unrelated projects out of shared tasks.

## 6. Maintain access and data

To renew, issue a new invitation. It does not invalidate older tokens. Revoke each old grant using lines 1 and 5 of its invite, **never** the token:

```sh
docker compose exec coordinator python local.py revoke ORG_KEY main AI_LOGIN
```

Check that the old client loses access. For offboarding use **Organization settings → Members → Revoke all access**. Review server access separately in **Server settings**.

Assign a backup owner and schedule backups before introducing company data. During a write pause, run from the installation directory with a new private destination:

```sh
umask 077
backup=$(mktemp -d "$HOME/koordinator-backup.XXXXXXXX") || exit 1
docker compose exec -T db pg_dump -U postgres -d koordinator -Fc > "$backup/workspace.dump" &&
docker compose exec -T db pg_restore --list < "$backup/workspace.dump" > "$backup/inventory.txt"
```

Check both commands succeeded. With [Drive](../docs/STORAGE.md), also back up the storage volume, configured buckets and storage settings during the same pause. Store the database dump, .env, release file and a separate protected backup of the credentials volume off the server. An inventory check alone does not prove recoverability. [Test a restore](../docs/POSTGRES.md#postgresql-upgrades-and-backups) on an isolated instance with matching roles and the same namespace. Verify logins, decisions, permissions and files. [Review updates](../START.md#update-a-release-installation) before changing the pinned version.
