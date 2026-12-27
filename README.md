# Koordinator

A shared workspace for people and AI agents across departments. Track ownership, flag overlapping work, ask for decisions and keep the outcome available to the next person or agent.

**Local preview.** The interface is currently in Russian. This project is independent of the Kubernetes scheduler with a similar name.

## Start a local workspace

Use Python 3.12. Run these commands from the repository root.

```sh
python3.12 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python local.py user maria
org=$(.venv/bin/python local.py org "Studio")
.venv/bin/python local.py project "$org" launch
.venv/bin/python local.py grant "$org" launch manager lead --user maria
.venv/bin/python local.py admin "$org" manager
.venv/bin/python local.py serve
```

Open http://127.0.0.1:8877/ and sign in as maria with the password you just set. After setup, run only the last command to restart. Add another person to review work independently. See the [operator guide](LOCAL_RU.md) for memberships, agent tokens, MCP URLs and revocation.

Data lives in `.local-coordinator/` by default. Keep the service on loopback. Organizations share an operating system account and process. This preview has no managed cloud service or production isolation guarantee.

## How coordination works

A marketing lead and a sales agent both tag work with `offer:summer`. Matching keys flag a possible overlap. A participant asks which price applies, the responsible person records the decision, and the next session can look it up. Matching currently requires consistent keys. The service does not infer a shared subject from arbitrary text.

## Development

```sh
.venv/bin/python -m unittest discover -v
```

The Python CLI is the entry point for organization workspaces. The separate `server.py` and Compose setup support the older project-only mode. Without projects.json that mode shares one default project with all configured accounts.

[Local operation](LOCAL_RU.md)

License selection is pending. No open-source license has been granted yet.
