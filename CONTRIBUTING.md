# Contributing to Koordinator

Start with the [local demo](AGENTS.md#run-the-sample-workspace) and [architecture guide](docs/architecture.md). Write UI labels in English, render them with `tr()` from `koordinator/i18n.py` and add Russian translations in `koordinator/ru.py`. Keep user content unchanged. Update the [operator guide](docs/LOCAL.md) for CLI changes.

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

Set `KOORDINATOR_TEST_DSN` to a disposable PostgreSQL 15+ database with schema creation rights. The portal and migration suites skip without this variable. Tests leave schemas in that database. Compatibility tests use temporary SQLite databases and loopback sockets. Run the organization suite with `.venv/bin/python -m unittest tests.test_workspace -v`. Check the portal image with `docker build -t ghcr.io/gkozyrev/koordinator:local .`.

- Add regression coverage for behavior changes. For permissions, cover both allowed and denied actions.
- For UI changes, include a screenshot with sample data. For storage changes, describe how to verify an existing database copy.
- Review staged files. Exclude credentials, local databases, logs, private notes and real customer material.

In the pull request, explain the user-visible result, tests run and remaining limitations. License selection is pending. Please discuss proposed code contributions with the maintainer before submitting them.

## Container releases

Use the [versioning rules](VERSIONING.md) to classify changes and choose the next release number.

For local development on a Docker host set `KOORDINATOR_VERSION=local` when running Compose against the image built above. To inspect the standalone release configuration run `python3 docker/release_compose.py`. The repository Compose file reads both PostgreSQL configs from disk. The release generator embeds them.

Publishing a stable GitHub Release tagged `vX.Y.Z` runs CI, builds Linux amd64 and arm64 images, publishes the numeric tag to GHCR and attaches the standalone compose.yaml. Only the release marked latest also updates the latest image tag. Prereleases are skipped.

On first publication set the [GHCR package visibility](https://docs.github.com/en/packages/working-with-a-github-packages-registry/working-with-the-container-registry) to public if distributing publicly. Verify an anonymous pull and the [installation steps](START.md) on a clean host before announcing availability. Include any Compose changes and backup instructions in release notes.
