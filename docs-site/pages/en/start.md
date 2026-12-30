# Install Koordinator with Docker Compose

Start the portal and PostgreSQL on your server, then register the first owner in a browser.

## Choose one installation path

Use Docker Compose 2.23.1 or later. For an existing SQLite workspace, [plan the import](@postgres) before starting the portal.

**From a release.** Run these commands in an empty directory on your server to download the standalone Compose file and start the published image.

{{compose}}

**From source.** From the root of the repository checkout, run these commands on the intended server. Keep KOORDINATOR_VERSION=local for subsequent Compose commands in this directory.

{{sourceBuild}}

## First sign-in

Open the latest private setup link from the logs. Never share the link or unredacted logs. For remote access, configure the HTTPS origin as described in START.md and open the link on that domain. Enter a workspace name, username and password of 12–256 characters. You become administrator and lead of **main**.

Use `docker compose stop` to stop and `docker compose up -d --wait` to restart. Keep the project name and all volumes, including pgdata, credentials and storage when using Drive. Back up local files and connected buckets too. [Back up the database](@postgres) before updates.

## Invite a teammate to main

Use **Organization settings** to invite a teammate. In **Connect your AI**, create a key and copy the private configuration to your client. Verify project_overview for main.

## Optional developer setup with Python

From the repository root in a POSIX shell, use Python 3.12 and a running PostgreSQL 15+ server with local authentication. The example creates a UTF-8 database. For an existing dedicated database skip createdb, adjust the DSN and ensure the role has CONNECT and CREATE. Keep passwords in a private libpq file.

For an existing SQLite workspace, [plan the import](@postgres) before running any initialization command.

{{install}}

## Register the owner

```sh
KOORDINATOR_SETUP=1 .venv/bin/python local.py serve
```

1. Open the latest private setup link from the terminal on this computer. Keep it out of chats and logs you share.
2. Enter a workspace name, login and password (12–256 characters). The first registration closes setup and makes you organization administrator and lead of **main**.
3. Sign in at `http://127.0.0.1:8877/`. Stop with Ctrl+C. To restart, restore the same DSN and run `.venv/bin/python local.py serve`.

## Try a review separately

With the DSN still set, create a separate namespace for the [Inbox exercise](@inbox). Save the printed path for restart. Set distinct private passwords for demo and review.

```sh
demo_root=$(mktemp -d "$HOME/koordinator-demo.XXXXXXXX")
echo "$demo_root"
.venv/bin/python local.py --root "$demo_root" demo
.venv/bin/python local.py --root "$demo_root" serve --port 8891
```

Use port 8891 for this exercise. Repeat only the last command to resume. For a custom project, [create a team](@team).
