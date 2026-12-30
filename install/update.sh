#!/bin/sh
# Upgrade the standard Linux Compose installation in place.
set -eu
umask 077
version=1.2.5
current=6e5a608e87c283d78af93cb327055dd9f26890c3c19f98a71600084e5aba00f4
checksum=$(sha256sum compose.yaml)
case "${checksum%% *}" in
    160e84e80d1bf602b76781159c509a9bc7b863012f232a63a946133e1846c3fb) legacy=yes ;;
    "$current") legacy=no ;;
    *) echo "Custom Compose file. Follow START.md for a manual update." >&2; exit 1 ;;
esac
if [ -n "${KOORDINATOR_VERSION:-}" ] || [ -L .env ] ||
   { [ -f .env ] && ! awk 'NR!=1 || !/^KOORDINATOR_VERSION=(0\.1\.0|0\.2\.[01]|1\.0\.[01]|1\.[12]\.0|1\.2\.[1234]|latest)$/ {exit 1}' .env; }; then
    echo "Custom version or environment. Follow START.md for a manual update." >&2
    exit 1
fi
compose() {
    if [ -f compose.override.yaml ]; then
        docker compose -f compose.yaml -f compose.override.yaml "$@"
    else
        docker compose -f compose.yaml "$@"
    fi
}
# Convert the verified pre-Drive installer without touching operator overrides.
if [ "$legacy" = yes ]; then
    next=$(mktemp ./compose.yaml.XXXXXXXX)
    sed '
/^      KOORDINATOR_SETUP:/i\
      KOORDINATOR_STORAGE: /storage
/^      - credentials:\/credentials:ro$/a\
      - storage:/storage
/^  pgdata:$/a\
  storage:
' compose.yaml > "$next"
    printf '%s  %s\n' "$current" "$next" | sha256sum -c -
fi
for service in db coordinator; do
    compose ps --status running --services | grep -qx "$service" || {
        echo "Run in the existing installation directory with both services running." >&2
        exit 1
    }
done
export KOORDINATOR_VERSION="$version"
compose pull coordinator
backup=$(mktemp -d "$HOME/koordinator-backup.XXXXXXXX")
echo "Private backup directory: $backup"
cp compose.yaml "$backup/"
if [ -f compose.override.yaml ]; then cp compose.override.yaml "$backup/"; fi
if [ -f .env ]; then cp .env "$backup/"; fi
compose exec -T db tar -C /credentials -cf - . > "$backup/credentials.tar"
pin=$(mktemp ./.env.XXXXXXXX)
echo "KOORDINATOR_VERSION=$version" > "$pin"
compose stop coordinator
trap 'echo "Backup incomplete. Restarting previous service." >&2; compose start coordinator' EXIT
compose exec -T db pg_dump -U postgres -d koordinator -Fc > "$backup/workspace.dump"
compose exec -T db pg_restore --list < "$backup/workspace.dump" > "$backup/inventory.txt"
if [ "$legacy" = yes ]; then mv "$next" compose.yaml; fi
mv "$pin" .env
trap - EXIT
if ! compose up -d --no-deps --wait --wait-timeout 180 coordinator; then
    echo "Check logs privately. Preserve volumes and backup. Do not downgrade against a migrated database." >&2
    exit 1
fi
compose ps
echo "Koordinator $version is healthy. Verify sign-in and existing projects."
