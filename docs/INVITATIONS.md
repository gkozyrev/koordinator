# Invite teammates from the browser

Available in v0.2.0 after the catalog migration. The v0.1.0 image still uses the [operator helper](../install/README.md). Back up the database before upgrading. No mail service is required.

Open **Manage access** as an organization administrator. Choose one option.

- **Invite a teammate** — select a project and role. Create a private one-use link. When email is enabled, enter an address to send it, or leave it blank to copy the link. If sending fails, copy the same link. Opening a link does not consume it. The first successful registration does. Email delivers the link but does not verify the recipient’s identity, so treat it like a credential.
- **Join link** — share the same link with several teammates. In **Join requests**, verify each username with the person, then choose a project and role and approve or decline. No project access is granted while a request is pending.

Copy the URL when it appears. Only a digest is retained in the catalog. A link remains active until revoked or used up. Revoking a shared link also cancels its pending requests. Existing members retain access until you change their project permissions separately.

The existing portal uses 127.0.0.1. Each recipient must connect to the same server through their own [SSH tunnel](../install/README.md#2-owner--register-in-the-browser) before opening the link. New users choose their own username and password. Existing users enter their current credentials. After joining or approval, sign in and choose the organization. Browser membership does not issue an AI token.

## Optional email

Configure the coordinator process with these environment variables. Restart it after changing the settings. For Compose, merge the following example into the coordinator service via a local override file. Keep the password file outside the repository and readable by the service user (UID 1000 in the release image).

```yaml
services:
  coordinator:
    environment:
      KOORDINATOR_SMTP_HOST: smtp.example.org
      KOORDINATOR_SMTP_PORT: "587"
      KOORDINATOR_SMTP_FROM: invitations@example.org
      KOORDINATOR_SMTP_USER: invitations@example.org
      KOORDINATOR_SMTP_PASSWORD_FILE: /run/secrets/mail_password
    secrets:
      - mail_password
secrets:
  mail_password:
    file: /private/path/to/mail_password
```

The relay must support STARTTLS with a trusted certificate. Port 587 is the default. For a trusted relay without authentication, omit the user, password file and secrets entries. Without both host and sender, the form offers a direct link only. Do not record invitation URLs in access logs.

## Delegate to an AI client

An organization administrator who sponsors an active project agent opens **Manage access → Delegate to my AI**. Enable the actions the agent needs and choose the highest role it may grant. Save once. Clear all options to withdraw this delegation. No permissions are enabled by default. Existing issued links can be revoked separately.

| What the user asks | What the agent does |
| --- | --- |
| Who can access Marketing? | Check the project and call `list_members`. |
| Invite a worker to Marketing by email. | Call `invite_member` with the specified email and role. Report `sent` only if SMTP accepted the message. For `link` or `failed`, provide the existing link privately. |
| Give me a link for everyone joining Marketing. | Call `create_join_link`. It accepts requests only for Marketing. |
| Approve Jo as a viewer. | Match Jo to a unique ID in `list_join_requests`, then use `approve_join_request`. |
| Reject Alex’s request. | Match the applicant and use `reject_join_request`. |
| Withdraw the invitation. | Use `revoke_invitation` with the returned invitation ID. |

Start with `coordination_projects` and `team_capabilities`. An agent can process only delegated links for the selected project. Organization-wide links created by people stay in the browser. Review permissions for join requests do not authorize the agent to approve project work.

For a client without integrated MCP tools, the repository CLI talks to the same loopback MCP endpoint using KOORDINATOR_ORG and KOORDINATOR_TOKEN from the launcher. Set the organization key with --org if needed. Keep the token out of command arguments. Use a private terminal for link output.

```sh
python local.py team main
python local.py team main list_join_requests
python local.py team main invite_member --role worker
```

The first command reports capabilities. The last creates a real one-use invitation. No database or administrator credentials are needed in the client environment.
