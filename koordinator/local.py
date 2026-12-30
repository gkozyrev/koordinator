"""Standalone CLI for isolated local environments."""
import argparse
import getpass
import json
import os
import secrets
import time
from pathlib import Path

import psycopg
import uvicorn

from koordinator.i18n import LANGUAGES, language, tr
from koordinator.directory import Directory
from koordinator import team_cli
from koordinator.portal import portal
from koordinator.rehearsal import rehearse
from koordinator.workspace import CoordinationError, ROLES, require


def main():
    os.umask(0o077)
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path("/koordinator"), help="Stable PostgreSQL namespace path")
    parser.add_argument("--lang", choices=LANGUAGES, default="en", help="Language for prompts and demo content")
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("user").add_argument("username")
    commands.add_parser("org").add_argument("title")
    commands.add_parser("serve").add_argument("--port", type=int, default=8877)
    commands.add_parser("rehearse").add_argument("source", type=Path)
    commands.add_parser("demo")
    commands.add_parser("list")
    team_cli.configure(commands)
    files = commands.add_parser("migrate-files", help="Export legacy attachments or copy all files to a target")
    files.add_argument("org")
    files.add_argument("project")
    files.add_argument("--target")
    commands.add_parser("migrate")
    commands.add_parser("import-sqlite").add_argument("source", type=Path, help="Offline workspace with identity.sqlite3, directory.sqlite3 and organization folders")
    server_admin = commands.add_parser("server-admin")
    server_admin.add_argument("username")
    server_admin.add_argument("--disable", action="store_true")
    admin = commands.add_parser("admin")
    admin.add_argument("org")
    admin.add_argument("login")
    admin.add_argument("--disable", action="store_true")
    for action in ("project", "grant", "revoke", "import-copy"):
        sub = commands.add_parser(action)
        sub.add_argument("org")
        sub.add_argument("project")
        if action in ("grant", "revoke"):
            sub.add_argument("login")
        if action == "grant":
            sub.add_argument("role", choices=ROLES)
            sub.add_argument("--user")
            sub.add_argument("--sponsor")
            sub.add_argument("--hours", type=int)
            sub.add_argument("--token-file", type=Path)
        if action == "import-copy":
            sub.add_argument("source", type=Path)
    args = parser.parse_args()
    token = language.set(args.lang)
    try:
        run(args)
    except psycopg.Error as error:
        # Database DETAIL can contain credentials and imported records.
        parser.error(f"PostgreSQL: {type(error).__name__} (SQLSTATE {error.sqlstate})")
    except (CoordinationError, ValueError, RuntimeError) as error:
        parser.error(str(error))
    finally:
        language.reset(token)


def run(args):
    if args.command == "team":
        return team_cli.run(args)
    if args.command == "rehearse":
        print(json.dumps(rehearse(args.source)))
        return
    if args.command == "import-sqlite":
        from koordinator.sqlite_import import import_workspace
        print(json.dumps(import_workspace(args.source, args.root)))
        return
    directory = Directory(args.root)
    match args.command:
        case "migrate-files":
            from koordinator.drive import migrate
            require(args.org in directory.orgs and args.project in directory.orgs[args.org].entries)
            print(migrate(directory.orgs[args.org].entries[args.project].path, args.target))
        case "migrate":
            print(directory.path.name)
        case "user":
            directory.accounts.save(args.username, getpass.getpass(f"{tr('Password (12+ characters):')} "))
        case "org":
            print(directory.create(args.title))
        case "project":
            directory.project(args.org, args.project)
        case "grant":
            require(args.role != "agent" or (args.hours and args.hours > 0 and args.token_file and
                    not args.token_file.exists()), "Provide --hours and a new --token-file for agent")
            token = directory.grant(args.org, args.project, args.login, args.role, username=args.user,
                                    sponsor=args.sponsor, expires=int(time.time()) + args.hours*3600 if args.hours else None)
            if token:
                with args.token_file.open("x") as out:
                    out.write(token)
        case "revoke":
            directory.revoke(args.org, args.project, args.login)
        case "server-admin":
            directory.set_server_admin(args.username, not args.disable)
        case "admin":
            directory.administrator(args.org, args.login, not args.disable)
        case "list":
            for key, org in directory.orgs.items():
                print(key, org.title, sorted(org.entries))
        case "import-copy":
            print(json.dumps(directory.import_copy(args.org, args.project, args.source)))
        case "demo":
            require(not directory.orgs, "Use a fresh directory")
            directory.accounts.save("demo", getpass.getpass(f"{tr('Password for demo (12+ characters):')} "))
            directory.accounts.save("review", getpass.getpass(f"{tr('Password for review (12+ characters):')} "))
            for index, title in enumerate((tr('Studio'), tr('Editorial'))):
                key = directory.create(title)
                db = directory.project(key, "pilot")
                directory.grant(key, "pilot", "owner", "lead", username="demo")
                directory.administrator(key, "owner", True)
                if not index:
                    directory.grant(key, "pilot", "review", "lead", username="review")
                user = db.bind("owner")
                user.claim("owner", "pilot-1", dict(summary=f"{title} · {tr('review the result')}", areas=["pilot"],
                                                   merge_requests=[], blocker=None))
                doc = user.apply("process", tr('Review'), f"{tr('Preparation')}\n{tr('Acceptance')}")
                user.apply("publish", str(doc["result"]))
                user.apply("start", "pilot-1", ref=doc["result"])
                user.apply("report", "pilot-1", tr('Add evidence of completion'))
                print(title, key)
        case "serve":
            setup = None
            if os.getenv("KOORDINATOR_SETUP") == "1" and directory.needs_setup():
                setup = secrets.token_urlsafe(32)
                print(f"Private setup link: http://127.0.0.1:{args.port}/?setup={setup}", flush=True)
            uvicorn.run(portal(directory, args.port, setup=setup), host=os.getenv("KOORDINATOR_BIND", "127.0.0.1"), port=args.port,
                        proxy_headers=False, access_log=False)


if __name__ == "__main__":
    main()
