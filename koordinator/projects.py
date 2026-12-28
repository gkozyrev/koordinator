import json
import re
import sqlite3
from contextlib import closing
from pathlib import Path

from koordinator.store import CoordinationError, Store


SLUG = r"^[a-z][a-z0-9-]{0,62}$"


def require_colleague(user, colleague, members):
    if colleague == user or colleague not in members:
        raise CoordinationError("Choose another member of the selected project.")


class Projects:
    def __init__(self, entries: dict[str, tuple[Store, set[str]]]):
        self.entries = entries

    @classmethod
    def load(cls, legacy_db: Path, accounts: set[str]):
        config = legacy_db.with_name("projects.json")
        if config.exists():
            members_by_project = json.loads(config.read_text())
        else:
            members_by_project = {"default": sorted(accounts)}
        if not isinstance(members_by_project, dict) or not members_by_project:
            raise ValueError("projects.json must map project slugs to lists of accounts.")
        entries = {}
        for name, members in members_by_project.items():
            if (not re.fullmatch(SLUG, name) or not isinstance(members, list) or not members
                    or any(not isinstance(member, str) or member not in accounts for member in members)):
                raise ValueError(f"Invalid project or unknown member in projects.json: {name!r}")
            path = legacy_db if name == "default" else legacy_db.with_name(f"project-{name}.sqlite3")
            if path.exists():
                with closing(sqlite3.connect(path.resolve().as_uri() + "?mode=ro", uri=True)) as db:
                    if db.execute("SELECT 1 FROM sqlite_master WHERE name='binding'").fetchone():
                        raise ValueError("Managed project requires the workspace portal.")
            store = Store(path)
            entries[name] = store, set(members)
        return cls(entries)

    def visible(self, user: str):
        return sorted(name for name, (_, members) in self.entries.items() if user in members)

    def members(self, name: str):
        return sorted(self.entries[name][1])

    def select(self, user: str, name: str | None):
        available = self.visible(user)
        if name is None and len(available) == 1:
            name = available[0]
        if name is None and available:
            raise CoordinationError("Select a project. Use coordination_projects to see your projects.")
        if name not in available:
            raise CoordinationError("Project unavailable.")
        return name, self.entries[name][0]
