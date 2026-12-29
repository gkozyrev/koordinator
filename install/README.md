# Deploy a private team workspace

[Русский](TEAM_RU.md) · [Release v1.0.0](https://github.com/gkozyrev/koordinator/releases/tag/v1.0.0) · [Security](../SECURITY.md)

This is the self-hosted edition. Use one trusted Linux server (AMD64 or ARM64) with Docker Compose 2.23.1+, curl, sha256sum and port 8877 available on loopback. The server needs access to GitHub, GHCR and Docker Hub. Keep the service private. Give teammates SSH forwarding access to 127.0.0.1:8877, without access to the operator's files or Docker socket. No public registration, external database or AI provider key is needed.

## 1. Operator — install once

Start in an empty private directory outside the checkout and web root. For an existing installation, keep the same directory, Compose project and volumes. Do not initialize a second stack. This helper targets the unmodified v1.0.0 release file only.

Download [koordinator.sh](https://raw.githubusercontent.com/gkozyrev/koordinator/main/install/koordinator.sh) or copy it from this folder. Review it and run:

```sh
sh koordinator.sh
```

The helper verifies the standalone release file, pins the app in a new .env and starts both services. Check that db and coordinator are healthy. If either fails, inspect logs privately and check port availability, registry access and free disk space. Keep the directory, .env, pgdata and credentials. Do not remove volumes to retry.

## 2. Owner — register in the browser

On your computer, replace team with your SSH destination:

```sh
ssh -N -o ExitOnForwardFailure=yes -L 127.0.0.1:8877:127.0.0.1:8877 team
```

In a private terminal on the server, from the installation directory, run `docker compose logs coordinator`. Open the latest private setup link through the tunnel. Never forward the logs or link to a chat or agent. The owner chooses the workspace name, login and password (12–256 characters). Sign in at http://127.0.0.1:8877/ and verify **main**. Registration closes after this step. If an existing installation opens first registration unexpectedly, check the project and volumes before proceeding.

## 3. Operator — issue individual access

Version 1.0.0 supports [personal invitations and shared join links](../docs/INVITATIONS.md) under **Manage access**. Use the helper below for v0.1.0 or a separate AI credential.

In the same server directory, replace sam with a new teammate login or the owner's existing login. Use a separate invitation for each person.

```sh
sh koordinator.sh invite sam 168
```

The helper creates a worker in main for a new login. Existing active members with write access keep their role and password. Each invitation issues a separate agent credential for 168 hours. Browser access has no automatic expiry. The file contains the organization key, token, human login, initial password (or unchanged marker) and agent login, one per line. Record which agent belongs to each person and its expiry. Deliver only that person's file through a private credential manager. Never commit it, paste it into AI or share the operator's SSH account.

## 4. Teammate — connect

**Menu → Connect your AI** is available to members with write access. Select the project first, choose a client and expiration date (UTC) or No expiration, and save the private file in Downloads. With Python 3 and curl on macOS or Linux, run the displayed command once and restart the client. Keep the existing portal tunnel open. Codex and Claude Code use their CLI, Cursor uses ~/.cursor/mcp.json. The local bridge reads the credential from ~/.koordinator. The client entry persists until removed. Revoke the credential on the same page. Other clients use the URL and bearer token from the file. Never paste the file into a chat.

### Legacy operator-issued invite

For browser-only access use the tunnel above. Sign in and change the initial password. For AI access close that tunnel first. On macOS or Linux, save [join.sh](https://raw.githubusercontent.com/gkozyrev/koordinator/main/install/join.sh) and koordinator.invite in Downloads. From a trusted project folder with a configured client, run **one** command:

```sh
sh ~/Downloads/join.sh codex team
# or
sh ~/Downloads/join.sh claude team
```

Replace team with your own SSH destination. The launcher opens the tunnel and configures MCP for this session. Keep it open. A port-in-use error usually means another tunnel is running. For an authentication error check the server, login, sponsor access and expiry. For a different invite path set KOORDINATOR_INVITE. Only use the launcher with a trusted client and project because the session receives the token.

## 5. Verify before real work

- Ask the client to call project_overview for main. Expect read and write. Agents cannot read attachments, assign tasks or approve reviews.
- Have the first agent create a sample task. Have a second teammate find it in the browser, ask the agent a question using its **agent login**, and check the reply and recorded decision. Reopen the workspace and confirm the decision persists.
- Copy the [project instructions](../README.md#set-the-rules-once) into the intended project only. Scheduling requires a connected AI client with recurring tasks. Koordinator does not run an AI model or continuously read chats.
- Check browser access independently. Keep credentials, private chats and unrelated projects out of shared tasks.

## 6. Maintain access and data

To renew, issue a new invitation. It does not invalidate older tokens. Revoke each old grant using lines 1 and 5 of its invite, **never** the token:

```sh
docker compose exec coordinator python local.py revoke ORG_KEY main AI_LOGIN
```

Check that the old client loses access. For offboarding also disable the human in Manage access for each project and withdraw their SSH access. A revoked sponsor's agent grants may become active again if the sponsor is reinstated before expiry, so revoke them individually.

Assign a backup owner and schedule backups before introducing company data. During a write pause, run from the installation directory with a new private destination:

```sh
umask 077
backup=$(mktemp -d "$HOME/koordinator-backup.XXXXXXXX") || exit 1
docker compose exec -T db pg_dump -U postgres -d koordinator -Fc > "$backup/workspace.dump" &&
docker compose exec -T db pg_restore --list < "$backup/workspace.dump" > "$backup/inventory.txt"
```

Check both commands succeeded. Store the database dump, .env, release file and a separate protected backup of the credentials volume off the server. An inventory check alone does not prove recoverability. [Test a restore](../docs/POSTGRES.md#postgresql-upgrades-and-backups) on an isolated instance with matching roles and the same namespace. Verify logins, decisions, permissions and files. [Review updates](../START.md#update-a-release-installation) before changing the pinned version.
