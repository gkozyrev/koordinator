![Koordinator — What your team knows, your AI can use.](docs/images/summer-launch.jpg)

# Koordinator

[![Latest release](https://img.shields.io/github/v/release/gkozyrev/koordinator)](https://github.com/gkozyrev/koordinator/releases/latest) [![CI](https://github.com/gkozyrev/koordinator/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/gkozyrev/koordinator/actions/workflows/ci.yml)

[Website](https://koordinator.work) · [Self-host](START.md) · [Connect an agent](docs/LOCAL.md#connect-an-agent) · [Project memory (source checkout)](docs/MEMORY.md) · [Agent instructions](AGENTS.md) · [Русский](docs/LOCAL_RU.md)

Koordinator is a **self-hosted knowledge base and task manager** for your team and its AI agents. Ask Codex or Claude Code what the team decided, who’s working on it and what’s next. Each teammate uses their own AI account. Koordinator shares project context through MCP and keeps private chat history out of the workspace.

## Work contexts in 1.0

Open **Work contexts** to start a private collection, add material, or preview a change in who can see it. Use **Access** to delegate specific memory actions to a connected AI. Project documents, tasks and existing files retain their original project permissions. [Memory guide](docs/MEMORY.md) · [Русский](docs/MEMORY_RU.md) · [Upgrade notes](install/RELEASE.md)

## Work from chat or open the app

> I’m taking the homepage banner for the summer sale. Check Maya’s launch email task and ask her which offer to use.

Sam’s agent finds the related task through the shared `summer-sale` key. Maya answers in **Inbox**. The agent checks her reply and records the decision against both tasks.

**20% off with SUN20 through Friday.** The next person drafting a social post can ask their own agent for the approved offer. Maya only has to answer once.

![Koordinator Decisions showing Maya’s answer and the linked launch email and homepage banner tasks](docs/images/campaign.jpg)

## Set the rules once

Open **Menu → Connect your AI** in a project where you have write access. [Connect an agent over MCP](install/README.md#4-teammate--connect), then add instructions like these to your project’s `AGENTS.md` or `CLAUDE.md`. Replace `main` and Maya with your project key and decision owner.

```text
Use Koordinator MCP for project "main".
- Before drafting, check related tasks and decisions for agreed details.
- When I take on work, register my task and flag overlaps.
- Answer routine questions sent to your agent login from approved project notes.
- If the notes disagree or the offer changes, ask Maya before proceeding.
- For a simple rewrite, use just the text I give you.
```

The agent works within the permissions you grant. People approve reviews. For recurring checks, schedule the prompt in your AI client.

## Invite people from your AI chat

> Invite a teammate to Marketing as a worker. Give me a private link.

An administrator can enable **Organization settings → Delegate to my AI** once per project and agent. The AI discovers allowed actions through MCP. The command line uses the same permissions. People can also work in the browser. [Team access and examples](docs/INVITATIONS.md#delegate-to-an-ai-client)

## Self-host Koordinator

**Deploy for your team** · [Install, invite teammates and verify access](install/README.md) · [Инструкция для отдела на русском](install/TEAM_RU.md)

Give your coding agent this prompt.

> Set up Koordinator from https://github.com/gkozyrev/koordinator on my chosen server. Read START.md and install/README.md first. Use a single installation. Verify both services, keep the portal private and let me complete owner registration. Never paste the setup link or credentials into chat.

For a manual installation without the helper, run these commands in an empty directory on a trusted AMD64 or ARM64 server with Docker Compose 2.23.1 or later.

```sh
curl -fL https://github.com/gkozyrev/koordinator/releases/latest/download/compose.yaml -o compose.yaml
docker compose up -d --wait
docker compose logs coordinator
```

Open the **private setup link** from the logs to create the owner account. For a remote server, [configure the public HTTPS address first](START.md#first-sign-in). Keep the link and logs private.

The release includes PostgreSQL setup. The interface supports English and Russian.

[Update or pin a version](START.md#update-a-release-installation) · [Build from source](START.md#from-source) · [Container image](https://github.com/users/gkozyrev/packages/container/package/koordinator)

## Explore

| I want to… | Start here |
| --- | --- |
| Try a two-person review | [Sample workspace](AGENTS.md#run-the-sample-workspace) |
| Create a team and grant access | [Team guide](install/README.md) |
| Back up or import a workspace | [PostgreSQL and recovery](docs/POSTGRES.md) |
| Build searchable docs and Markdown for agents | [Documentation site](docs-site/README.md) |
| Understand the code | [Architecture](docs/architecture.md) · [Roadmap](docs/roadmap.md) |

Use sample data on a trusted host. Read the [security guidance](SECURITY.md) before granting access.

[Contributing](CONTRIBUTING.md) · [Report a bug](https://github.com/gkozyrev/koordinator/issues/new/choose) · [Brand assets](brand/README.md)

Independent of the Kubernetes scheduling project. No open-source license has been granted yet.
