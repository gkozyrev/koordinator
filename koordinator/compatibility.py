"""Opt-in legacy bridge. Only the original project set can be addressed."""
import json
import re
from pathlib import Path

from koordinator.projects import Projects, SLUG
from koordinator.workspace import Workspace, require


class Bridge(Projects):
    def __init__(self, original, binding):
        self.original = original
        self.binding = binding
        self.entries = {}
        for project, members in binding.items():
            if project not in original.entries:
                continue
            legacy, current = original.entries[project]
            workspace = Workspace(legacy.path)
            with workspace.connection() as db:
                require(not db.execute("SELECT 1 FROM access WHERE role!='legacy'").fetchone(),
                        "This project has already moved to managed roles")
                require(not db.execute("SELECT 1 FROM run").fetchone(), "Managed processes require the portal")
                known = {row[0] for row in db.execute("SELECT login FROM access")}
            allowed = current.intersection(members)
            for login in allowed - known:
                workspace.grant("@bridge", login, "legacy")
            self.entries[project] = (workspace, allowed)

    @classmethod
    def open(cls, db: Path, accounts, organization):
        require(re.fullmatch(SLUG, organization), "Invalid organization")
        path = db.with_name("legacy-binding.json")
        if path.exists():
            saved = json.loads(path.read_text())
            require(saved["organization"] == organization and saved["database"] == db.name,
                    "Unexpected organization or database")
        original = Projects.load(db, accounts)
        if not path.exists():
            saved = {"organization": organization, "database": db.name,
                     "projects": {p: sorted(members) for p, (_, members) in original.entries.items()}}
            with path.open("x") as output:
                json.dump(saved, output)
        return cls(original, saved["projects"])

    def members(self, name):
        store, allowed = self.entries[name]
        return sorted(allowed.intersection(store.members()))

    def visible(self, user):
        return sorted(p for p in self.entries if user in self.members(p))

    def select(self, user, name):
        if name is None:
            initial = [p for p, members in self.binding.items() if user in members]
            require(len(initial) == 1, "Select a project. Use coordination_projects to see your projects.")
            name = initial[0]
        require(name in self.visible(user), "Project unavailable.")
        return name, self.entries[name][0].bind(user)
