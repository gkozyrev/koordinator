#!/bin/sh
# Koordinator v0.2.0, for a new release installation only.
set -eu
umask 077
state="${XDG_STATE_HOME:-$HOME/.local/state}/koordinator"
if [ -e "$state/runtime/compose.yaml" ]; then
  echo "Existing source installation detected. Keep the original installer and back up before migrating." >&2
  exit 1
fi
verify_release() {
  printf '%s  %s\n' 160e84e80d1bf602b76781159c509a9bc7b863012f232a63a946133e1846c3fb "$1" | sha256sum -c -
}
case "${1:-start}" in
  start)
    if [ ! -e compose.yaml ]; then
      tmp=$(mktemp ./koordinator-compose.XXXXXXXX)
      curl -fsSL https://github.com/gkozyrev/koordinator/releases/download/v0.2.0/compose.yaml -o "$tmp"
      verify_release "$tmp"
      mv -n "$tmp" compose.yaml
    fi
    verify_release "compose.yaml"
    if [ ! -e .env ]; then
      (set -C; echo KOORDINATOR_VERSION=0.2.0 > .env)
    fi
    docker compose -f compose.yaml up -d --wait
    docker compose -f compose.yaml ps
    echo 'For first sign-in, view the private setup link with: docker compose logs coordinator'
    ;;
  invite)
    login=${2:-}
    hours=${3:-168}
    case "$login" in ''|[!a-z0-9]*|*[!a-z0-9._-]*) echo "Invalid login." >&2; exit 1;; esac
    case "$hours" in ''|*[!0-9]*) echo "Specify hours." >&2; exit 1;; esac
    [ "${#login}" -le 63 ] && [ "$hours" -gt 0 ] || exit 1
    verify_release compose.yaml
    folder=$(mktemp -d ./invitation.XXXXXXXX)
    docker compose -f compose.yaml exec -T coordinator python - "$login" "$hours" > "$folder/koordinator.invite" <<'PYTHON'
"""Private provisioning helper for a single release workspace."""
import hashlib
import secrets
import sys
import time
from pathlib import Path

from koordinator.accounts import password_digest
from koordinator.directory import Directory
from koordinator.workspace import Workspace, rights


def issue(directory, login, hours):
    if hours <= 0:
        raise ValueError("Provide a positive lifetime.")
    if len(directory.orgs) != 1:
        raise ValueError("Complete first sign-in or use the multi-workspace CLI.")
    org, = directory.orgs.values()
    store = org.entries["main"]
    password = secrets.token_urlsafe(24)
    salt = secrets.token_bytes(16)
    token = secrets.token_hex(32)
    tool = "ai-" + secrets.token_hex(8)
    expires = int(time.time()) + hours * 3600
    with directory.path.connection(write=True) as db:
        member = db.execute("SELECT username FROM member WHERE org=? AND login=?", (org.key, login)).fetchone()
        if member:
            if member[0] != login:
                raise ValueError("Use the CLI for mapped logins.")
            password = "(unchanged)"
        else:
            if db.execute("SELECT 1 FROM agent WHERE org=? AND login=?", (org.key, login)).fetchone():
                raise ValueError("This login belongs to an agent.")
            db.execute("INSERT INTO password (username,salt,digest) VALUES (?,?,?)",
                       (login, salt, password_digest(password, salt)))
            db.execute("INSERT INTO member VALUES (?,?,?)", (org.key, login, login))
        if db.execute("SELECT 1 FROM member WHERE org=? AND login=?", (org.key, tool)).fetchone():
            raise ValueError("Agent name in use.")
        db.execute("INSERT INTO agent VALUES (?,?,?)", (org.key, tool, hashlib.sha256(token.encode()).hexdigest()))
        store.path.select(db, write=True)
        if not member:
            Workspace.set_access(db, "@operator", login, "worker", None, None)
        if "write" not in rights(db, login):
            raise ValueError("This member has no write access to main.")
        Workspace.set_access(db, "@operator", tool, "agent", login, expires)
    return org.key, token, login, password, tool


if __name__ == "__main__":
    try:
        directory = Directory(Path("/koordinator"))
        login, duration = sys.argv[1:]
        print(*issue(directory, login, int(duration)), sep="\n")
    except Exception as exc:
        sys.exit(f"Invitation failed ({type(exc).__name__}). Check setup, login and access to main.")
PYTHON
    printf 'Private invite for %s: %s/koordinator.invite\n' "$login" "$folder"
    ;;
  *) echo "Usage: sh koordinator.sh [start | invite LOGIN HOURS]" >&2; exit 1 ;;
esac
