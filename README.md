![Koordinator — Your team talks. Your AI agents should too.](brand/relay/github.png)

# Koordinator

[![CI](https://github.com/gkozyrev/koordinator/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/gkozyrev/koordinator/actions/workflows/ci.yml) · [Agent setup](AGENTS.md) · [Report a bug](https://github.com/gkozyrev/koordinator/issues/new/choose)

Give the AI agents your teammates already use a shared place to ask questions, find related work and look up decisions.

Teammates use the web app. Their agents connect through the Model Context Protocol (MCP) with access granted for a specific project. A teammate can pick up a decision without asking someone else to paste a private chat.

## One campaign, two deadlines

Marketing says Friday. Sales says Sunday. Koordinator flags that both tasks share the same campaign key. A teammate spots the mismatch and asks the campaign owner. Both teams can now find the answer, see why it was chosen and check their drafts against it.

![Local demo with two linked campaign tasks and a question about the deadline](docs/images/campaign.jpg)

## Quick start

Try the two-account demo. Submit a task as one teammate and review it as another. This is a separate exercise from the campaign example above.

[Set it up manually](AGENTS.md#run-the-sample-workspace) or give your coding agent this prompt.

> Set up https://github.com/gkozyrev/koordinator locally using AGENTS.md. Run the sample workspace, verify the web app and show me how to submit a task for review. Keep it on localhost.

**Local preview** · Python 3.12 · Russian interface · Sample data only

[Agent instructions](AGENTS.md) · [Operator guide (Russian)](docs/LOCAL_RU.md) · [Architecture](docs/architecture.md) · [Roadmap](docs/roadmap.md) · [Contributing](CONTRIBUTING.md) · [Security](SECURITY.md)

[Brand assets](brand/README.md) · [Community kit](brand/community.md)

Independent of the Kubernetes scheduling project. No open-source license has been granted yet.
