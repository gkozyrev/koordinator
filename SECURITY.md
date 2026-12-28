# Security

Koordinator is a local preview. The current review target is the default branch. There are no supported production releases yet.

## Reporting a vulnerability

Use **Security → Report a vulnerability** on GitHub if available. If private reporting is unavailable, ask [the maintainer](https://github.com/gkozyrev) for a private channel in a public issue without describing the vulnerability.

In the private report, include the commit, runtime mode, roles involved, reproduction steps using synthetic data, expected access and observed impact. Omit tokens, passwords, private documents and database copies.

## Running the preview

- Keep the service on loopback and use a trusted computer. All organizations share a process and operating system account. The operator can read their files.
- Keep workspace directories, credential files and backups outside version control. Attachments are stored in the project database. Treat database copies as sensitive.
- Use a separate agent identity per organization. If a token is exposed, revoke all project grants for that identity and provision a new login. See [agent setup](docs/LOCAL.md#connect-an-agent).
- Test migrations on copies. Account for SQLite write-ahead logs when taking snapshots. Never use a live customer database as a test fixture.
