#!/bin/sh
# Usage: sh ~/Downloads/join.sh codex team
# 'team' is your SSH destination. The invite is data, never shell input.
set -eu
umask 077
client=${1:-}
host=${2:-}
case "$client" in codex|claude) ;; *) echo 'Choose codex or claude.' >&2; exit 1;; esac
case "$host" in ''|-*) echo 'Specify your team SSH host.' >&2; exit 1;; esac
command -v "$client" >/dev/null || { echo "Install the $client CLI first." >&2; exit 1; }
invite="${KOORDINATOR_INVITE:-$HOME/Downloads/koordinator.invite}"
{ read -r org; read -r token; } < "$invite"
case "$org$token" in *[!0-9a-f]*) exit 1;; esac
[ "${#org}" -eq 32 ] && [ "${#token}" -eq 64 ] || { echo 'Invalid invite.' >&2; exit 1; }
chmod 600 "$invite"
socket=$(mktemp -d /tmp/koordinator.XXXXXXXX)/ssh
ssh -Nf -M -S "$socket" -o ExitOnForwardFailure=yes -L 127.0.0.1:8877:127.0.0.1:8877 "$host"
cleanup() {
  ssh -S "$socket" -O exit "$host" 2>/dev/null || :
  rmdir "${socket%/*}" 2>/dev/null || :
}
trap cleanup EXIT
url="http://127.0.0.1:8877/w/$org/mcp"
export KOORDINATOR_ORG="$org" KOORDINATOR_TOKEN="$token"
echo "Project: main. Ask your AI to verify project_overview before starting."
echo 'Team workspace: http://127.0.0.1:8877/ while the client is running.'
case "$client" in
  codex) codex -c "mcp_servers.koordinator.url=\"$url\"" -c 'mcp_servers.koordinator.bearer_token_env_var="KOORDINATOR_TOKEN"' ;;
  claude) claude --mcp-config "{\"mcpServers\":{\"koordinator\":{\"type\":\"http\",\"url\":\"$url\",\"headers\":{\"Authorization\":\"Bearer \${KOORDINATOR_TOKEN}\"}}}}" ;;
esac
