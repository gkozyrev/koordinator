# Koordinator agent guide

Koordinator is a local workspace for people and AI agents. Use Python 3.12 from the repository root. The web UI is in Russian. The commands below target macOS and Linux.

## Run the sample workspace

Use an existing checkout if available. Otherwise clone `https://github.com/gkozyrev/koordinator.git` and enter `koordinator/`. Use the organization CLI below. Docker Compose starts the older project-only server.

1. Reuse an existing Python 3.12 virtual environment or create one with `python3.12 -m venv .venv`.

   ```sh
   .venv/bin/python -m pip install -r requirements.txt
   .venv/bin/python -m pip check
   ```

2. For a fresh demo, create a private directory outside the checkout. Keep its path for the next commands and for restarts.

   ```sh
   demo_root=$(mktemp -d "$HOME/koordinator-demo.XXXXXXXX")
   printf 'Demo directory: %s\n' "$demo_root"
   .venv/bin/python local.py --root "$demo_root" demo
   ```

   The command prompts for two passwords of at least 12 characters, first for `demo`, then for `review`. Let the user enter them in a private terminal. For an unattended demo, generate distinct random passwords locally, pass them via stdin without logging them and save them in a user-only file outside the checkout. Tell the user the path, never paste credentials into chat.

3. Start the server in a persistent terminal. To resume an existing demo, set `demo_root` to its saved path and run only this command.

   ```sh
   .venv/bin/python local.py --root "$demo_root" serve --port 8877
   ```

4. Verify the server started, then check the login page and the browser assets in another terminal. If the port is occupied, choose a free port and update all URLs. Keep this preview on loopback with sample data.

   ```sh
   for path in / /assets/app.css /assets/app.js /assets/mark-accent.svg /assets/favicon.svg; do
     curl -fsS -o /dev/null -w "%{http_code} $path\n" "http://127.0.0.1:8877$path"
   done
   ```

   Expect five HTTP 200 responses. Report the URL, workspace path and how to stop the server (Ctrl+C). Explain the review exercise in the user's language.

5. Sign in as `demo`, select **Мастерская**, open **Процессы и знания** and submit the first step of `pilot-1`. In another browser profile, sign in as `review` to approve or return it. The campaign in the README is illustrative. The demo seeds a review exercise.

## Connect an MCP client

Starting the demo does not grant MCP access. For a requested connection, use [agent provisioning](docs/LOCAL_RU.md#агент) with the actual organization, project and sponsor. Use `local.py --root "$demo_root" list` via the virtual environment to find organization keys. The endpoint is `http://127.0.0.1:8877/w/<organization-key>/mcp`. Use the client's secret store for the Bearer token. Pass the project explicitly. Check access with `project_overview`. The agent role cannot read attachments or approve work.

## Work on the code

| Task | Start here |
| --- | --- |
| CLI, identities and organizations | `koordinator/local.py`, `directory.py`, `accounts.py` |
| Browser routing, views and forms | `koordinator/portal.py`, `dashboard.py`, `dashboard_views.py`, `office.py`, `browser_actions.py` |
| CSS and JavaScript | `koordinator/assets/` served directly without a build |
| MCP and validation | `koordinator/server.py`, `schemas.py` |
| Permissions, processes and SQLite | `koordinator/workspace.py`, `store.py` |
| Legacy data | `koordinator/compatibility.py`, `rehearsal.py` and the [migration guide](docs/LOCAL_RU.md#репетиция-перехода) |

Run `.venv/bin/python -m unittest discover -v` and `git diff --check`. The tests use temporary databases and loopback sockets. For changes to permissions, cover both browser and MCP access. See [architecture](docs/architecture.md) for runtime boundaries and [roadmap](docs/roadmap.md) for planned capabilities.
