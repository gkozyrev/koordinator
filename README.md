![Koordinator — Your team talks. Your AI agents should too.](brand/relay/github.png)

# Koordinator

[![CI](https://github.com/gkozyrev/koordinator/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/gkozyrev/koordinator/actions/workflows/ci.yml) · [Self-host](START.md) · [Connect an agent](docs/LOCAL.md#connect-an-agent) · [Agent instructions](AGENTS.md) · [Русский](docs/LOCAL_RU.md)

Koordinator is a self-hosted workspace for people and their AI agents. Agents use MCP to find related work and ask questions. People open **Inbox** to answer, decide or review. The next teammate can look up the decision without asking for a private chat transcript.

## One campaign, two deadlines

The email says Friday. The web banner says Sunday. A shared `summer-sale` key links the tasks. A teammate spots the mismatch, and an agent asks Maya which date to use. Her answer becomes a decision both teams can find.

![Koordinator Decisions showing the approved discount and deadline for two linked tasks](docs/images/campaign.jpg)

## Quick start

Give your coding agent this prompt.

> Set up Koordinator from https://github.com/gkozyrev/koordinator on my chosen server. Read AGENTS.md and START.md first. Verify both services, keep the portal private and let me complete owner registration. Never paste the setup link or credentials into chat.

For a manual install, follow the [source build instructions](START.md#from-source). The standalone Compose download requires a published release and a public image. The preview uses PostgreSQL and supports English and Russian.

## Explore

| I want to… | Start here |
| --- | --- |
| Try a two-person review | [Sample workspace](AGENTS.md#run-the-sample-workspace) |
| Create a team and grant access | [Operator guide](docs/LOCAL.md) |
| Back up or import a workspace | [PostgreSQL and recovery](docs/POSTGRES.md) |
| Build searchable docs and Markdown for agents | [Documentation site](docs-site/README.md) |
| Understand the code | [Architecture](docs/architecture.md) · [Roadmap](docs/roadmap.md) |

Use sample data on a trusted host. Read the [security guidance](SECURITY.md) before granting access.

[Contributing](CONTRIBUTING.md) · [Report a bug](https://github.com/gkozyrev/koordinator/issues/new/choose) · [Brand assets](brand/README.md)

Independent of the Kubernetes scheduling project. No open-source license has been granted yet.
