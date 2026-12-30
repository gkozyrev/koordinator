# First organization

Create a project with a lead and a worker, then check their separate permissions.

Using the release? [Connect teammates to the existing main project](@start). The example below uses a separate workspace.

## Provision a team

This independent example uses the database from [installation](@start) and a fresh namespace. Run in one shell from the repository root with KOORDINATOR_DSN set. Choose passwords privately at the prompts.

{{team}}

Save `echo "$team_root"` output. After reopening the shell restore that path, the DSN and the function definition. Find the organization key with `team_cli list` and set `org` to that key. Avoid re-running user creation.

## Check the logins

Run `team_cli serve --port 8890` and open `http://127.0.0.1:8890/` in two browser profiles. In Studio → launch, alex works as manager and sam as editor. Stop with Ctrl+C before [provisioning MCP](@mcp).

| Role | Scope |
| --- | --- |
| viewer | Read cards without downloading files |
| worker | Manage own tasks and attachments, ask questions and submit work |
| lead | Also assign, publish versions and review others' work |
| agent | Read, write and attach files to its own tasks by default, within the sponsor's rights. Download and assignment require separate grants. Only people can approve work. |

Organization administration is separate from project membership. Use `team_cli revoke "$org" launch editor` to remove that project grant. Check affected tasks and sponsored agents first.
