# Koordinator

**Where humans and AI work together.**

Koordinator gives a team one place to record a decision and find the work it affects. People use the web interface. Their agents connect over the Model Context Protocol (MCP) from the tools they already use.

[Quick start](#quick-start) · [Local guide in Russian](docs/LOCAL_RU.md) · [Architecture](docs/architecture.md) · [Roadmap](docs/roadmap.md) · [Contributing](CONTRIBUTING.md)

> **Local preview** · Python 3.12 · SQLite · Russian interface
> Run on a trusted machine with sample data. Keep the port on loopback. Independent customer hosting is outside the current security model.

## One campaign, two deadlines

Marketing plans to end a promotion on Friday. Sales promises customers Sunday. Both tasks carry the area `offer:summer`.

| Step | What happens |
| --- | --- |
| Spot the overlap | Koordinator shows both active tasks under the same area. A teammate notices the dates differ. |
| Ask once | The teammate asks the person responsible for the campaign which date applies. |
| Record the decision | The owner answers Friday and explains why. Participants and authorized agents can look up the answer. |
| Check the result | The authors update the email and proposal. A reviewer compares both drafts with the recorded decision. |

Matching uses shared keys. People interpret conflicts and check the final materials. The built-in demo below uses a separate review exercise.

## Quick start

From a terminal on macOS or Linux with Python 3.12 installed, run the following commands.

```sh
git clone https://github.com/gkozyrev/koordinator.git
cd koordinator
python3.12 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python local.py demo
.venv/bin/python local.py serve
```

Set two local passwords of at least 12 characters when prompted. Open [the local workspace](http://127.0.0.1:8877/) and sign in as `demo`. Choose **Мастерская**, open **Процессы и знания** and submit the first step for review. In a separate browser profile, sign in as `review` to approve it or send it back.

Run `demo` once in a fresh directory. Stop the server with Ctrl+C and restart with the last command. Data stays in `.local-coordinator/`. To try another workspace, pass the same `--root PATH` before each subcommand. Keep custom data directories outside the checkout.

## Explore the repository

| Path | Contents |
| --- | --- |
| [koordinator/](koordinator/) | Python service, web views, MCP tools and storage |
| [koordinator/assets/](koordinator/assets/) | Browser CSS and JavaScript served directly by Python |
| [tests/](tests/) | Workspace, compatibility and MCP integration tests |
| [Local operations](docs/LOCAL_RU.md) | Create an organization, grant roles, connect an agent and rehearse a migration |
| [Security](SECURITY.md) | Trust boundaries and responsible reporting |

Use `local.py` for organization workspaces. The [Compose configuration](compose.yaml) starts the older project-only server. See [runtime modes](docs/architecture.md#runtime-modes) before using it.

## Project status

This project is independent of the Kubernetes scheduling project with a similar name. License selection is pending. No open-source license has been granted yet.
