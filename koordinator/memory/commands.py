"""Typed commands used by both transports. Mutations run under the project writer lock."""
from itertools import islice
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, StringConstraints

from koordinator.authorization import require, resolve
from koordinator.schemas import Login, Title
from .access import Access


Key = Annotated[str, StringConstraints(pattern="^[0-9a-f]{32}$")]
Visibility = Literal["private", "restricted", "inherited", "organization"]
Action = Literal["read", "write", "share", "manage"]
Revision = Annotated[int, Field(gt=0)]
COMMANDS = {}


def command(name, label, *, write=False):
    def register(model):
        COMMANDS[name] = (model, label, write)
        return model
    return register


def execute(store, name, args):
    require(name in COMMANDS)
    model, _, write = COMMANDS[name]
    request = model.model_validate(args)
    if hasattr(request, "dispatch"):
        return request.dispatch(store)
    # A viewer can request access, without permission to modify a project resource.
    connection = store.path.connection if name == "request" else store.connection
    with connection(write=write) as db:
        access = Access(db, store.user)
        if access.actor.agent and write:
            require("memory_"+name in available(access))
        return request.run(access)


class Command(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class Page(Command):
    offset: int = Field(default=0, ge=0, le=2**31-1)
    limit: int = Field(default=25, ge=1, le=100)

    def page(self, items):
        rows = list(islice(items, self.offset, self.offset + self.limit + 1))
        return dict(items=rows[:self.limit], next=self.offset+self.limit if len(rows) > self.limit else None)


def describe(access, row):
    key = row["id"]
    result = {k: row[k] for k in ("id", "title", "kind", "visibility", "revision", "owner")}
    result.update(reason=access.decision(key), can_share=bool(access.decision(key, "share")),
                  can_write=bool(access.decision(key, "write")))
    if result["can_share"]:
        result.update(people=row["people"], teams=row["teams"])
    return result


@command("contexts", "Work contexts")
class Contexts(Page):
    """List visible work contexts. Use the context ID when syncing private material."""

    def run(self, access):
        return self.page(describe(access, item) for item in access.visible("context"))


@command("create_context", "New private context", write=True)
class CreateContext(Command):
    """Start a private context owned by the authenticated person or agent sponsor."""
    title: Title

    def run(self, access):
        key = access.create("context", self.title)
        return describe(access, access.get(key))


@command("inspect", "Check access")
class Inspect(Command):
    """Read resource metadata and the reason for your access. Unknown and hidden IDs look alike."""
    resource: Key

    def run(self, access):
        return describe(access, access.get(self.resource))


def validate_people(access, people):
    for login in people:
        person = resolve(access.db, login)
        require(not person.agent and "read" in person.permissions)


class Audience(Command):
    resource: Key
    revision: Revision
    visibility: Visibility
    people: list[Login] = []
    teams: list[Login] = []

    def changes(self, access):
        item = access.get(self.resource, "share")
        require(item["revision"] == self.revision, "Refresh and try again")
        require(self.visibility == "restricted" or not (self.people or self.teams))
        validate_people(access, self.people)
        require(set(self.teams) <= access.policy["teams"].keys())
        return item


@command("preview", "Preview audience")
class Preview(Audience):
    """Preview access changes for a resource without changing its visibility."""

    def run(self, access):
        item = self.changes(access)
        diff = {"added": [], "removed": [], "policy_revision": access.policy["revision"],
                "inherited_changes": {}}
        scoped = [row[0] for row in access.db.execute("SELECT id FROM memory_resource WHERE parent=?",
                                                     (self.resource,)) if access.decision(row[0])]
        for login, in access.db.execute("SELECT login FROM access WHERE role <> 'agent' ORDER BY login"):
            if not resolve(access.db, login).permissions:
                continue
            other = Access(access.db, login)
            before = bool(other.decision(self.resource))
            children = {key for key in scoped if other.decision(key)}
            other.resources[self.resource] = item | self.model_dump()
            other.decisions.clear()
            after = bool(other.decision(self.resource))
            updated = {key for key in scoped if other.decision(key)}
            if before != after:
                diff["added" if after else "removed"].append(login)
            if children != updated:
                diff["inherited_changes"][login] = dict(added=sorted(updated-children),
                                                         removed=sorted(children-updated))
        return diff


@command("share", "Set audience", write=True)
class Share(Audience):
    """Replace the audience. Supply policy_revision when applying a preview."""
    policy_revision: Revision | None = None

    def run(self, access):
        item = self.changes(access)
        require(self.policy_revision in (None, access.policy["revision"]), "Refresh and try again")
        access.db.execute("""UPDATE memory_resource SET visibility=?,people=?,teams=?,revision=revision+1
                             WHERE id=?""", (self.visibility, self.people, self.teams, self.resource))
        access.audit("share", self.resource, previous=item["visibility"], **self.model_dump())
        return dict(resource=self.resource, revision=self.revision+1, visibility=self.visibility)


@command("delegate", "Delegate memory access", write=True)
class Delegate(Command):
    """A sponsor may replace their own agent's grants. Empty actions revoke that scope."""
    agent: Login
    scope: Key | Literal["*"]
    actions: list[Action] = []

    def run(self, access):
        require(not access.actor.agent)
        agent = resolve(access.db, self.agent)
        require(agent.agent and agent.person == access.person)
        if self.actions:
            require("read" in self.actions)
            if "manage" in self.actions:
                require(self.scope == "*" and any(access.admin(a) for a in ("policies", "classification", "sources")))
            if self.scope != "*":
                require(access.get(self.scope)["kind"] in {"context", "source"})
        access.db.execute("""INSERT INTO memory_grant VALUES(?,?,?,?) ON CONFLICT(agent,scope)
                             DO UPDATE SET actions=excluded.actions,sponsor=excluded.sponsor""",
                          (self.agent, access.person, self.scope, self.actions))
        access.audit("delegate", **self.model_dump())
        return self.model_dump()


@command("capabilities", "Memory permissions")
class Capabilities(Command):
    """Show current actor, delegated scopes and permitted operations before using memory."""

    def run(self, access):
        scopes = access.grants if access.actor.agent else {
            agent: dict(access.db.execute("SELECT scope,actions FROM memory_grant WHERE agent=?", (agent,)))
            for agent, in access.db.execute("SELECT login FROM access WHERE role='agent' AND sponsor=?",
                                           (access.person,))}
        return dict(actor=access.actor.login, person=access.person, manage=access.admin(),
                    areas=[a for a in ("policies", "sources", "classification") if access.admin(a)],
                    revision=access.policy["revision"], scopes=scopes, tools=available(access))


ADMIN_AREAS = {
    "manager": None, "policy": "policies", "rule": "policies", "team": "policies",
    "category": "classification", "connect": "sources", "refresh": "sources",
    "configure_source": "sources",
}
ACTIONS = {
    "share": "share", "preview": "share", "review": "share", "request": "read",
    "catalog_entry": "share", "correct_tags": "share",
}


def available(access):
    tools = []
    for name, (_, _, write) in COMMANDS.items():
        if name == "delegate" and access.actor.agent:
            continue
        if name == "policy" and access.admin("classification"):
            tools.append("memory_policy")
            continue
        if name in ADMIN_AREAS and not access.admin(ADMIN_AREAS[name]):
            continue
        if write and name != "request" and "write" not in access.actor.permissions:
            continue
        if access.actor.agent and name != "capabilities":
            action = ACTIONS.get(name, "write" if write else "read")
            if name in {"create_context", "catalog", "request", "connect"}:
                if not access.delegated(action):
                    continue
            elif not any(action in acts for acts in access.grants.values()):
                continue
        tools.append("memory_"+name)
    if "memory_search" in tools:
        tools.append("memory_search_projects")
    return tools


@command("policy", "Access policies")
class Policy(Command):
    """Read team definitions, categories and rules with the current policy revision."""

    def run(self, access):
        if not access.admin("policies"):
            require(access.admin("classification"))
            return dict(categories=access.policy["categories"], revision=access.policy["revision"])
        # Do not expose references to private contexts through the rule editor.
        rules = [r for r in access.policy["rules"] if not r["context"] or access.decision(r["context"])]
        return dict(access.policy, rules=rules)


class PolicyChange(Command):
    revision: Revision
    name: Login
    preview: bool = True

    def apply(self, access, field, proposed):
        from psycopg.types.json import Jsonb
        require(access.admin("classification" if field == "categories" else "policies") and self.revision == access.policy["revision"], "Refresh and try again")
        if self.preview:
            visible = [r["id"] for kind in ("context", "source", "record", "result")
                       for r in access.visible(kind)]
            changes = {}
            actions = ("read", "write", "share")
            for login, in access.db.execute("SELECT login FROM access WHERE role <> 'agent'"):
                if not resolve(access.db, login).permissions:
                    continue
                other = Access(access.db, login)
                before = {action: {key for key in visible if other.decision(key, action)} for action in actions}
                other.policy[field] = proposed
                other.groups = {k for k, members in other.policy["teams"].items() if login in members}
                other.decisions.clear()
                after = {action: {key for key in visible if other.decision(key, action)} for action in actions}
                if before != after:
                    changes[login] = {
                        a: dict(added=sorted(after[a]-before[a]), removed=sorted(before[a]-after[a]))
                        for a in actions if before[a] != after[a]
                    }
            return dict(revision=self.revision, visible_changes=changes)
        # field is always a constant selected by a command, never supplied by a client.
        access.db.execute(f"UPDATE memory_policy SET {field}=?,revision=revision+1", (Jsonb(proposed),))
        access.audit(field, name=self.name, next_revision=self.revision+1)
        return dict(revision=self.revision+1)


@command("team", "Set team members", write=True)
class Team(PolicyChange):
    """Replace a project team's human members. Preview by default, set preview=false to apply."""
    members: list[Login]

    def run(self, access):
        require(access.admin("policies"))
        validate_people(access, self.members)
        return self.apply(access, "teams", access.policy["teams"] | {self.name: sorted(set(self.members))})


@command("rule", "Edit policy rule", write=True)
class Rule(PolicyChange):
    """Limit existing audiences by category, context and relationship. Deny wins. Preview by default."""
    effect: Literal["allow", "deny", "off"]
    action: Literal["read", "write", "share"]
    category: Login | None = None
    context: Key | None = None
    relationship: Literal["any", "owner", "team", "member"] = "any"
    people: list[Login] = []
    teams: list[Login] = []
    exceptions: list[Login] = []

    def run(self, access):
        require(access.admin("policies"))
        if self.context:
            require(access.get(self.context)["kind"] == "context")
        validate_people(access, self.people + self.exceptions)
        require(set(self.teams) <= access.policy["teams"].keys())
        for existing in access.policy["rules"]:
            if existing["name"] == self.name and existing["context"]:
                access.get(existing["context"])
        rules = [r for r in access.policy["rules"] if r["name"] != self.name]
        if self.effect != "off":
            rules.append(self.model_dump(exclude={"revision", "preview"}))
        return self.apply(access, "rules", rules)


@command("audit", "Memory activity")
class Audit(Page):
    """Read authorized history. Resource names and private event counts stay out of shared activity."""

    def run(self, access):
        def events():
            for row in access.db.execute("SELECT * FROM memory_audit ORDER BY seq DESC"):
                key = row["resource"]
                if key:
                    if not access.decision(key, "share"):
                        continue
                elif row["sponsor"] != access.person or access.actor.agent:
                    continue
                yield dict(at=row["at"].isoformat(), actor=row["actor"], operation=row["operation"],
                           resource=key, revision=row["revision"], details=row["details"])
        return self.page(events())


@command("catalog_entry", "Set catalog description", write=True)
class CatalogEntry(Command):
    """Publish only a separate project-visible description. Empty description hides the listing."""
    resource: Key
    revision: Revision
    description: Title = ""

    def run(self, access):
        item = access.get(self.resource, "share")
        require(item["kind"] in {"context", "source"} and item["revision"] == self.revision)
        access.db.execute("UPDATE memory_resource SET catalog_title=?,revision=revision+1 WHERE id=?",
                          (self.description or None, self.resource))
        access.audit("catalog_entry", self.resource, listed=bool(self.description))
        return dict(revision=self.revision+1)


@command("catalog", "Source catalog")
class Catalog(Page):
    """Search approved catalog descriptions only, never private content."""
    query: Title = ""

    def run(self, access):
        require(access.delegated("read"))
        rows = access.db.execute("""SELECT id,catalog_title FROM memory_resource
                                    WHERE catalog_title IS NOT NULL AND strpos(lower(catalog_title),lower(?))>0
                                    ORDER BY catalog_title,id LIMIT ? OFFSET ?""",
                                 (self.query, self.limit+1, self.offset)).fetchall()
        return dict(items=[dict(resource=k, description=t, readable=bool(access.decision(k)))
                           for k, t in rows[:self.limit]],
                    next=self.offset+self.limit if len(rows)>self.limit else None)


@command("request", "Request access", write=True)
class RequestAccess(Command):
    """Ask the owner for access using an approved catalog entry."""
    resource: Key

    def run(self, access):
        from secrets import token_hex
        require(access.delegated("read"))
        item = access.resource(self.resource)
        require(item and item["catalog_title"] and not access.decision(self.resource))
        row = access.db.execute("""INSERT INTO memory_request(id,resource,applicant) VALUES(?,?,?)
                ON CONFLICT(resource,applicant) WHERE state='pending' DO UPDATE SET state='pending'
                RETURNING id""", (token_hex(16), self.resource, access.person)).fetchone()
        return dict(request_id=row[0])


@command("requests", "Review queue")
class Requests(Page):
    """List pending requests you can review or have submitted."""
    def run(self, access):
        def pending():
            for row in access.db.execute("""SELECT q.id,q.resource,q.applicant,r.catalog_title
                    FROM memory_request q JOIN memory_resource r ON q.resource=r.id
                    WHERE state='pending' AND catalog_title IS NOT NULL ORDER BY q.created"""):
                if (access.decision(row["resource"], "share") or
                        (access.delegated("read") and row["applicant"] == access.person)):
                    yield dict(row)
        return self.page(pending())


@command("review", "Review access request", write=True)
class Review(Command):
    """Approve or reject one pending request. All category restrictions remain in effect."""
    request_id: Key
    decision: Literal["approved", "rejected"]

    def run(self, access):
        row = access.db.execute("SELECT * FROM memory_request WHERE id=? AND state='pending'",
                                (self.request_id,)).fetchone()
        require(row)
        key = row["resource"]
        item = access.get(key, "share")
        require(item["catalog_title"])
        if self.decision == "approved":
            validate_people(access, [row["applicant"]])
            if item["visibility"] in {"restricted", "private"}:
                access.db.execute("""UPDATE memory_resource SET visibility='restricted',
                                    people=array_append(people,?),revision=revision+1 WHERE id=?""",
                                  (row["applicant"], key))
            require(Access(access.db, row["applicant"]).decision(key))
        access.db.execute("UPDATE memory_request SET state=? WHERE id=?", (self.decision, self.request_id))
        access.audit("review", key, decision=self.decision, applicant=row["applicant"])
        return dict(state=self.decision)


@command("manager", "Delegate administration", write=True)
class Manager(Command):
    """Replace a project worker's management areas. Empty areas revoke the grant."""
    login: Login
    administration_areas: list[Literal["policies", "sources", "classification"]]
    revision: Revision

    def run(self, access):
        require(access.admin() and self.login != access.person)
        require(self.revision == access.policy["revision"], "Refresh and try again")
        member = resolve(access.db, self.login)
        require(not member.agent and "write" in member.permissions)
        access.db.execute("""INSERT INTO memory_manager VALUES(?,?,?) ON CONFLICT(login) DO UPDATE SET
                         sponsor=excluded.sponsor,areas=excluded.areas""",
                          (self.login, access.person, self.administration_areas))
        access.db.execute("UPDATE memory_policy SET revision=revision+1")
        access.audit("manager", login=self.login, areas=self.administration_areas)
        return dict(revision=self.revision+1)


@command("explain", "Explain member access")
class Explain(Command):
    """Check another project member's effective permissions on a resource you can administer or inspect."""
    resource: Key
    login: Login

    def run(self, access):
        item = access.get(self.resource)
        require(access.admin("policies") or access.decision(self.resource, "share"))
        subject = Access(access.db, self.login)
        allowed = [action for action in ("read", "write", "share") if subject.decision(self.resource, action)]
        if allowed:
            reason = subject.decision(self.resource)
        elif not subject.delegated("read", item["parent"] or self.resource):
            reason = "delegation"
        elif not subject.audience(item):
            reason = "audience"
        elif item["parent"] and not subject.decision(item["parent"]):
            reason = "parent"
        elif not subject.allowed(item, "read", subject.audience(item)):
            reason = "policy"
        else:
            reason = "restriction"
        return dict(actions=allowed, reason=reason, revision=item["revision"])
