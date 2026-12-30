# Local workspace guide

[Project memory and access](MEMORY.md)

For an existing release installation, [connect your team to main](../install/README.md). The examples below create separate development workspaces.

[Quick start](../AGENTS.md#run-the-sample-workspace) · [Русский](LOCAL_RU.md) · [Architecture](architecture.md)

Use a trusted machine with Python 3.12 and a dedicated local PostgreSQL database. The commands below assume a virtual environment with the repository requirements installed. Set `KOORDINATOR_DSN` in the server environment. The database role needs permission to create schemas. Keep credentials outside the repository. See [PostgreSQL and Compose](POSTGRES.md) for database creation, upgrades and backups.

## Try a review

Use the same database and workspace path across commands. A new path identifies a new workspace.

```sh
export KOORDINATOR_DSN='dbname=koordinator'
demo_root=$(mktemp -d "$HOME/koordinator-demo.XXXXXXXX")
.venv/bin/python local.py --root "$demo_root" demo
.venv/bin/python local.py --root "$demo_root" serve
```

The example assumes local PostgreSQL authentication and an existing database named `koordinator`. Set passwords of at least 12 characters for `demo` and `review`. Open [the workspace](http://127.0.0.1:8877/), sign in as `demo`, choose **Studio** and open **Review**. Submit the first step of `pilot-1` with evidence. In another browser profile, sign in as `review` to approve the step or request changes. Use Ctrl+C to stop the server. Restart with the last command only.

## Languages

English is the default. Choose **Русский** at sign-in or in the workspace menu. The browser remembers this setting. To create Russian sample content, use `--lang ru demo` in a fresh workspace. Changing the UI language leaves existing project names, documents and decisions intact.

## Create a team

Use a separate workspace for this example. Run the following in one shell from the repository root.

```sh
team_root=$(mktemp -d "$HOME/koordinator-team.XXXXXXXX")
team_cli() { .venv/bin/python local.py --root "$team_root" "$@"; }
team_cli user alex
team_cli user sam
org=$(team_cli org Studio)
team_cli project "$org" launch
team_cli grant "$org" launch manager lead --user alex
team_cli grant "$org" launch editor worker --user sam
team_cli admin "$org" manager
team_cli list
```

A login maps to a local member in each organization. Viewers read task cards. Workers manage their own tasks and attachments. Leads can assign tasks and review work. Organization administration is a separate grant. Use `team_cli revoke "$org" launch editor` to revoke project access or `team_cli admin "$org" manager --disable` to remove administrator status.

## Connect an agent

With the team above, grant an agent access for eight hours and start the workspace.

```sh
team_cli grant "$org" launch assistant agent --sponsor editor --hours 8 --token-file "$team_root/assistant.token"
team_cli serve --port 8890
```

Configure your MCP client with `http://127.0.0.1:8890/w/<organization-key>/mcp` and the token as a Bearer credential. Use the key printed by `team_cli list`. Keep the token in a secret store. Call `project_overview` with project `launch` to verify access. The agent can ask questions and propose updates. By default it can attach files to its own tasks. Downloading attachments and assigning work require separate grants. Approval stays with people.

To revoke access, run `team_cli revoke "$org" launch assistant`. An agent can have grants in several projects of one organization. Revoke all of them if the token leaks and provision a new identity.

## Migration

Follow the [offline import and rollback procedure](POSTGRES.md#sqlite-import). Use an unused workspace identifier. Run import before any command that initializes the target. For a single unmanaged legacy project see [the rehearsal guide](LOCAL_RU.md#репетиция-перехода).
