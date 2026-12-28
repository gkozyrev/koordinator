"""Replay the original client contract through the optional migration bridge."""
from tests import test_coordination
from unittest.mock import patch

from koordinator.compatibility import Bridge
from koordinator.projects import Projects


class CompatibilityTests(test_coordination.MCPTests):
    async def asyncSetUp(self):
        load = Projects.load

        def bridged(path, accounts):
            projects = load(path, accounts)
            return Bridge(projects, {p: sorted(m) for p, (_, m) in projects.entries.items()})

        with patch.object(Projects, "load", side_effect=bridged):
            await super().asyncSetUp()
