"""Invitation permissions delegated by an administrator to their own project agent."""
from typing import Any

from koordinator.invitations import ROLES, check_admin
from koordinator.workspace import event, require, rights

TOOLS = {
    "list": ("list_members",),
    "invite": ("invite_member", "create_join_link", "revoke_invitation"),
    "review": ("list_join_requests", "approve_join_request", "reject_join_request"),
}
LEVELS = ("viewer", "worker", "lead")


def delegate(org, sponsor, project, agent, permissions, maximum):
    require(project in org.entries and maximum in ROLES and set(permissions) <= TOOLS.keys())
    with org.path.connection(write=True) as db:
        check_admin(db, org.key, sponsor)
        org.entries[project].path.select(db, write=True)
        require(db.execute("SELECT 1 FROM access WHERE role='agent' AND login=? AND sponsor=?",
                           (agent, sponsor)).fetchone())
        db.execute("DELETE FROM team_delegate WHERE agent=?", (agent,))
        if permissions:
            require("write" in rights(db, agent))
            db.execute("INSERT INTO team_delegate VALUES (?,?,?,?,?,?)",
                       (agent, sponsor, "list" in permissions, "invite" in permissions,
                        "review" in permissions, maximum))
        event(db, sponsor, "team_delegate", agent, ",".join(sorted(permissions)) + " / " + maximum)


def capabilities(db, org, project, agent, *, write=False):
    """Return to the catalog schema before the caller continues the transaction."""
    require(project in org.entries)
    org.entries[project].path.select(db, write=write)
    grant = db.execute("""SELECT d.* FROM team_delegate d JOIN access a ON a.login=d.agent
                          WHERE d.agent=? AND d.sponsor=a.sponsor AND a.role='agent'""", (agent,)).fetchone()
    active = grant and "write" in rights(db, agent)
    org.path.select(db)
    if not active or not db.execute("SELECT 1 FROM administrator WHERE org=? AND login=?",
                                    (org.key, grant["sponsor"])).fetchone():
        return {"tools": [], "roles": []}
    return {"tools": [tool for group, tools in TOOLS.items() if grant["can_" + group] for tool in tools],
            "roles": list(LEVELS[:LEVELS.index(grant["max_role"]) + 1]), "sponsor": grant["sponsor"]}


def authorize(db, org, project, agent, tool, role=None):
    info = capabilities(db, org, project, agent, write=True)
    require(tool in info["tools"] and (role is None or role in info["roles"]))
    org.entries[project].path.select(db, write=True)
    event(db, agent, tool, project, role or "")
    org.path.select(db)
    return info["sponsor"]


def register(server, org, origin, actor, read_only):
    """Expose the same invitation operations to MCP and the authenticated command line."""
    from koordinator import invitations

    @server.tool(structured_output=True, annotations=read_only)
    def team_capabilities(project: str) -> dict[str, Any]:
        """Discover delegated operations, role ceiling, delivery and private web entry for a project."""
        user = actor()
        require(project in org.visible(user))
        with org.path.connection() as db:
            info = capabilities(db, org, project, user)
        return dict(info, project=project, agent=user, email=invitations.mail_enabled(),
                    preferred="mcp",
                    interfaces={"mcp": "Use only the tools listed here.",
                                "cli": f"python local.py team {project} --org {org.key}",
                                "web": f"{origin}/w/{org.key}/team"},
                    delivery="With no email or SMTP, share the returned link privately. Recipients need a tunnel.",
                    delegation="Only your sponsoring organization administrator can delegate access in Organization settings.")

    def issue(project, role=None, email=None):
        token, number = invitations.create(org, actor(), project if role else None, role, email,
                                            delegated_project=project)
        url = f"{origin}/join/{token}"
        delivery = invitations.deliver(email, org.title, url)
        result = dict(project=project, invitation_id=number, delivery=delivery, approval_required=role is None,
                      role=role)
        if delivery != "sent":
            result["private_link"] = url
        return result

    @server.tool(structured_output=True)
    def invite_member(project: str, role: str, email: str | None = None) -> dict[str, Any]:
        """Issue one personal link. Use a permitted role. Email only when explicitly requested. Never resend on link fallback."""
        require(role in ROLES)
        return issue(project, role, email)

    @server.tool(structured_output=True)
    def create_join_link(project: str) -> dict[str, Any]:
        """Create a reusable project link. Each applicant needs approval."""
        return issue(project)

    @server.tool(structured_output=True, annotations=read_only)
    def list_join_requests(project: str) -> dict[str, Any]:
        """List pending requests from delegated links for this project."""
        with org.path.connection() as db:
            require("list_join_requests" in capabilities(db, org, project, actor())["tools"])
            rows = db.execute("""SELECT r.id,r.username FROM join_request r JOIN invitation i ON i.id=r.invitation_id
                                 WHERE i.org=? AND i.scope_project=? AND i.active ORDER BY r.id""",
                              (org.key, project))
            return {"requests": [dict(id=row[0], username=row[1]) for row in rows]}

    @server.tool(structured_output=True, annotations=read_only)
    def list_members(project: str) -> dict[str, Any]:
        """List active project members and their roles."""
        with org.path.connection() as db:
            require("list_members" in capabilities(db, org, project, actor())["tools"])
            org.entries[project].path.select(db)
            rows = db.execute("SELECT login,role FROM access ORDER BY login").fetchall()
            return {"members": [dict(login=name, role=role) for name, role in rows if rights(db, name)]}

    def resolve(project, action, item, role=None):
        invitations.manage_request(org, actor(), action, item, project, role, delegated=True)
        return {"project": project, "id": item, "action": action}

    @server.tool(structured_output=True)
    def approve_join_request(project: str, request_id: int, role: str) -> dict[str, Any]:
        """Approve the selected request with a permitted role. Check the applicant and ID first."""
        return resolve(project, "approve", request_id, role)

    @server.tool(structured_output=True)
    def reject_join_request(project: str, request_id: int) -> dict[str, Any]:
        """Decline a specific join request without granting access."""
        return resolve(project, "decline", request_id)

    @server.tool(structured_output=True)
    def revoke_invitation(project: str, invitation_id: int) -> dict[str, Any]:
        """Revoke a delegated link and cancel pending requests. Existing members are unaffected."""
        return resolve(project, "revoke", invitation_id)
