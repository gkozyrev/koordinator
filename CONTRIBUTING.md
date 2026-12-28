# Contributing to Koordinator

Start with the [local demo](AGENTS.md#run-the-sample-workspace) and [architecture guide](docs/architecture.md). Keep user-facing text consistent with the Russian interface. Update the [operator guide](docs/LOCAL_RU.md) for CLI changes.

## Reproduce a problem

Use a fresh workspace with fictional data. Include runtime mode, Python version, steps, expected behavior and actual result. For access problems, describe the role and whether the action came from the browser or MCP. Report sensitive findings [privately](SECURITY.md).

## Check a change

Run from the repository root after installing the dependencies in the quick start.

```sh
.venv/bin/python -m pip check
.venv/bin/python -m unittest discover -v
git diff --check
git diff --cached --check
```

Tests use temporary SQLite databases and local sockets. Run the organization suite with `.venv/bin/python -m unittest tests.test_workspace -v`. Check the legacy image with `docker build -t koordinator:local .`.

- Add regression coverage for behavior changes. For permissions, cover both allowed and denied actions.
- For UI changes, include a screenshot with sample data. For storage changes, describe how to verify an existing database copy.
- Review staged files. Exclude credentials, local databases, logs, private notes and real customer material.

In the pull request, explain the user-visible result, tests run and remaining limitations. License selection is pending. Please discuss proposed code contributions with the maintainer before submitting them.
