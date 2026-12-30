# Koordinator version numbers

Koordinator uses semantic versioning (`MAJOR.MINOR.PATCH`). The number tells
operators and client authors what they may need to change when upgrading.
The portal, MCP server, CLI, release image and installation bundle share one
product version.

The 0.x releases are the initial development series. Keep their existing
numbers. Release 1.0.0 establishes the first stable compatibility baseline.
Adding team memory alone would be a feature under the stable rules below.

## Choose the next number

Compare **all** changes since the last stable release on the line being updated.
Read from the top and use the first matching row. Examples start at 1.4.7.

| What changes for an existing installation? | Bump | Next version |
| --- | --- | --- |
| A supported workflow breaks or an existing client or installation must be adapted. | Major | 2.0.0 |
| Users gain a compatible capability, or a supported interface is deprecated but still works. | Minor | 1.5.0 |
| The release only restores documented behavior or improves reliability, performance or presentation compatibly. | Patch | 1.4.8 |
| Only repository documentation, tests or development tooling change and nothing needs distributing. | None | Keep 1.4.7 |

Increment once per release and reset all lower positions to zero. Ten fixes
and one compatible feature still give 1.5.0. After 1.9.4 the next minor is
1.10.0. A fix for 1.4.7 shipped while 1.5.0 is in development is 1.4.8.
Include the fix in 1.5.0 too.

## What counts as compatible?

Check the documented behavior of supported installations, user workflows
and integrations. Consider existing data, permissions and defaults as well
as command and field names.

| Area | Compatible examples | Major examples |
| --- | --- | --- |
| MCP and CLI | Fix incorrect filtering (patch), add a tool or optional flag with unchanged defaults (minor) | Remove a tool, require a new argument or change the meaning of a result field |
| Access | Close a bypass of documented permissions (patch), add an opt-in grant (minor) | Change the documented scope of an existing role or require reissuing working credentials |
| Portal | Fix a layout bug (patch), add saved searches (minor) | Remove a supported review workflow without an equivalent path |
| Installation and data | Repair an automatic migration (patch), add a feature with an automatic migration (minor) | Require manual data conversion, a new mandatory setting or a higher minimum PostgreSQL version |

A normal backup, restart or automatic forward migration that preserves
existing data and behavior does not by itself raise the major version.
Migration numbers are independent. Document recovery separately if rollback
requires restoring a backup. Internal Python modules, database tables and
CSS selectors are outside the public contract.

Classify security fixes by the same compatibility rules. Urgency determines
when to ship. For a breaking change, explain who is affected and how to
adapt in the release notes.

## Record and publish

- In the change description, give the proposed bump and one reason. For
  example, “Minor — adds an optional search filter. Existing queries return
  the same results.”
- Use decimal integers without leading zeros. For version `1.5.0`, use
  `v1.5.0` for Git and GitHub, and `1.5.0` for the image tag and
  `KOORDINATOR_VERSION`. The moving alias `latest` is never a version number.
- Check the target version in release notes, installer and updater, portal
  download links, workflow and installation guides. Keep historical versions
  in upgrade examples and tests where they identify the starting release.
- For a preview, use a tag such as `v1.5.0-rc.1`, then `v1.5.0-rc.2`.
  These are outside the stable publishing workflow. The final tag is
  `v1.5.0`.
- Keep published versions immutable. If a shipped installer needs a fix,
  issue a new patch release even if the application code is unchanged.
