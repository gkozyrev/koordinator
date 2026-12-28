"""Standalone CLI for isolated local environments."""
import argparse
import getpass
import json
import os
import time
from pathlib import Path

import uvicorn

from koordinator.directory import Directory
from koordinator.portal import portal
from koordinator.rehearsal import rehearse
from koordinator.workspace import ROLES, require


def main():
    os.umask(0o077)
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path(".local-coordinator"))
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("user").add_argument("username")
    commands.add_parser("org").add_argument("title")
    commands.add_parser("serve").add_argument("--port", type=int, default=8877)
    commands.add_parser("rehearse").add_argument("source", type=Path)
    commands.add_parser("demo")
    commands.add_parser("list")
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
    if args.command == "rehearse":
        print(json.dumps(rehearse(args.source)))
        return
    directory = Directory(args.root)
    match args.command:
        case "user":
            directory.accounts.save(args.username, getpass.getpass("Пароль (12+ символов): "))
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
        case "admin":
            directory.administrator(args.org, args.login, not args.disable)
        case "list":
            for key, org in directory.orgs.items():
                print(key, org.title, sorted(org.entries))
        case "import-copy":
            print(json.dumps(directory.import_copy(args.org, args.project, args.source)))
        case "demo":
            require(not directory.orgs, "Use a fresh directory")
            directory.accounts.save("demo", getpass.getpass("Пароль demo (12+ символов): "))
            directory.accounts.save("review", getpass.getpass("Пароль review (12+ символов): "))
            for index, title in enumerate(("Мастерская", "Редакция")):
                key = directory.create(title)
                db = directory.project(key, "pilot")
                directory.grant(key, "pilot", "owner", "lead", username="demo")
                directory.administrator(key, "owner", True)
                if not index:
                    directory.grant(key, "pilot", "review", "lead", username="review")
                user = db.bind("owner")
                user.claim("owner", "pilot-1", dict(summary=f"{title} · проверить результат", areas=["pilot"],
                                                   merge_requests=[], blocker=None))
                doc = user.apply("process", "Проверка", "Подготовка\nПриёмка")
                user.apply("publish", str(doc["result"]))
                user.apply("start", "pilot-1", ref=doc["result"])
                user.apply("report", "pilot-1", "Добавить подтверждение результата")
                print(title, key)
        case "serve":
            uvicorn.run(portal(directory, args.port), host="127.0.0.1", port=args.port,
                        proxy_headers=False, access_log=False)


if __name__ == "__main__":
    main()
