# Install Koordinator

[Team deployment and first invitations](install/README.md) · [Развёртывание для команды](install/TEAM_RU.md)

Choose one path on a trusted server with Docker and [Compose 2.23.1 or later](https://docs.docker.com/reference/compose-file/configs/). For a new installation, use the release image for AMD64 or ARM64.

## From a release

Use an empty directory on the server. Download the **compose.yaml** asset from the [latest stable release](https://github.com/gkozyrev/koordinator/releases/latest). These commands download it and start the services.

```sh
curl -fL https://github.com/gkozyrev/koordinator/releases/latest/download/compose.yaml -o compose.yaml
docker compose up -d --wait
docker compose logs coordinator
```

Continue to [first sign-in](#first-sign-in).

## From source

Clone the repository or skip the first two commands in an existing checkout. The repository Compose file reads its database setup scripts from the checkout.

```sh
git clone https://github.com/gkozyrev/koordinator.git
cd koordinator
export KOORDINATOR_VERSION=local
docker build -t ghcr.io/gkozyrev/koordinator:local .
docker compose up -d --wait
docker compose logs coordinator
```

Set `KOORDINATOR_VERSION=local` again in each new shell before running Compose. To update this installation, back up your data, check out the desired revision, rebuild the local image and repeat the start command.

## First sign-in

Compose creates a private database and generates credentials automatically. No checkout or environment file is required.

1. Open the **Private setup link** from the logs. Use the most recent link if the app restarted. Keep it private.
2. Enter a workspace name, username and password of 12–256 characters. You become administrator and lead of project **main**. Choose **Русский** for Russian.
3. Return to [Koordinator](http://127.0.0.1:8877/) to sign in. Setup closes after the first registration.

For a remote server, terminate TLS at a reverse proxy on the host. Forward all paths including MCP to `http://127.0.0.1:8877`, preserving the public Host, Origin and Authorization headers. Keep PostgreSQL private. Disable logging of private links. Set the exact browser origin in `compose.override.yaml` alongside `compose.yaml` and run `docker compose up -d --wait` before first sign-in.

```yaml
services:
  coordinator:
    environment:
      KOORDINATOR_PUBLIC_URL: https://tasks.example.org
```

Replace the example domain with yours. Use that HTTPS origin in place of the local address in the private setup link, keeping its path and query. Use the same HTTPS site to sign in and open **Menu → Connect your AI**. Custom installations with overrides should use the manual upgrade procedure below.

## Stop and restart

Run `docker compose stop` to stop, `docker compose up -d --wait` to restart and `docker compose ps` to check health. Keep the same directory name and Compose project. Keep **pgdata** for workspaces and legacy attachments, **credentials** for the database login secret and **storage** for local files on versions with [Drive](docs/STORAGE.md). Back up all three and any connected buckets together.

## Update a release installation

For the standard Linux v0.1.0, v0.2.0, v0.2.1, v1.0.0, v1.0.1, v1.1.0, v1.2.0, v1.2.1, v1.2.2, v1.2.3 or v1.2.4 installation, download [update.sh](https://github.com/gkozyrev/koordinator/releases/download/v1.2.5/update.sh) into the original installation directory and run `sh update.sh` there. It pulls 1.2.5, pauses the application for a database backup, saves the configuration and credentials, adds the storage volume if missing, changes the pin and waits for health. Keep the private backup off the server too. Verify sign-in, projects and MCP connectivity. See [recovery notes](install/RELEASE.md).

For a manual upgrade, back up first. Merge the new [release configuration](https://github.com/gkozyrev/koordinator/releases/download/v1.2.5/compose.yaml) into your installation before changing the version pin to `1.2.5`. Add the named volume `storage`, mount it at `/storage` on coordinator and set `KOORDINATOR_STORAGE=/storage`. Ensure uid 1000 can write there. Review the [release notes](https://github.com/gkozyrev/koordinator/releases) for configuration changes. Back up the database and keep a secure copy of the credentials. Save your existing Compose file before applying any changes requested by the release notes.

```sh
docker compose pull
docker compose up -d --wait
```

The app applies pending migrations at startup. Sign in and check your projects. Updates can briefly interrupt access. If a migration fails, preserve the volumes and check the logs privately. A previous app image may require restoring the matching database backup.

The default tag is `latest`. To pin a release, set `KOORDINATOR_VERSION=0.1.0` in a local `.env` file, replacing the example with a published version without the leading `v`. Change it before pulling a newer release. For an app-only update use `docker compose pull coordinator` followed by `docker compose up -d --wait`.
