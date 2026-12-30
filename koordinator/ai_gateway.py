"""Project routing and accounting. Credentials never leave the operator file for the UI or database."""
import json
import os
import re
from decimal import Decimal, InvalidOperation
from pathlib import Path
from urllib.parse import urlsplit

from psycopg.types.json import Jsonb

from koordinator.authorization import require
from koordinator.store import CoordinationError

OPERATIONS = {"classification": "Memory classification", "files": "File descriptions and tags",
              "search": "Project query expansion", "vision": "Image recognition", "embeddings": "Embeddings and semantic search"}
MONTH = "started >= date_trunc('month',now(),'UTC')"
DEEPSEEK = "https://api.deepseek.com/chat/completions"


def project_config(db):
    filename = os.getenv("KOORDINATOR_PROVIDERS")
    if not filename:
        return {}
    org, project = db.execute("SELECT org,project FROM binding").fetchone()
    try:
        config = json.loads(Path(filename).read_text()).get(org, {}).get(project, {})
        require(isinstance(config, dict))
        return config
    except (OSError, ValueError, AttributeError, TypeError):
        raise CoordinationError("Invalid provider configuration") from None


def decimal(value):
    try:
        number = Decimal(str(value))
        require(number.is_finite() and number >= 0 and number.adjusted() < 131072 and number.as_tuple().exponent >= -16383)
        return number
    except InvalidOperation:
        raise CoordinationError("Invalid amount") from None


def profiles(db):
    data = project_config(db)
    active = {}
    legacy = data.get("models", {})
    entries = data.get("ai", {})
    require(isinstance(entries, dict) and isinstance(legacy, dict))
    for op in OPERATIONS:
        entry = legacy.get(op) if op != "search" else None
        if isinstance(entry, dict) and entry.get("enabled", op in ("classification", "embeddings")) is True:
            active["legacy-" + op] = dict(entry, operations=[op])
    for name, entry in entries.items():
        require(re.fullmatch(r"[a-z0-9_-]{1,64}", name) and not name.startswith("legacy-") and isinstance(entry, dict))
        if entry.get("enabled", True) is True:
            active[name] = dict(entry)
    for name, entry in active.items():
        ops = entry.get("operations")
        require(isinstance(ops, list) and ops and all(isinstance(op, str) and op in OPERATIONS for op in ops))
        provider = entry.get("provider", "compatible")
        require(provider in ("deepseek", "compatible", "ollama"))
        if provider == "deepseek":
            require("embeddings" not in ops and entry.get("token"))
            entry["url"] = DEEPSEEK
            entry.setdefault("model", "deepseek-flash")
            require("vision" not in ops or entry["model"] == "deepseek-flash")
        else:
            require("embeddings" not in ops or len(ops) == 1)
            if provider == "ollama":
                endpoint = "embeddings" if "embeddings" in ops else "chat/completions"
                entry.setdefault("url", "http://127.0.0.1:11434/v1/" + endpoint)
        require(isinstance(entry.get("url"), str) and isinstance(entry.get("model"), str) and entry["model"])
        for key in ("max_tokens", "max_chars"):
            if key in entry:
                require(type(entry[key]) is int and entry[key] > 0)
        target = urlsplit(entry["url"])
        local = target.hostname in ("localhost", "127.0.0.1")
        require(target.hostname and not target.username and not target.password and
                (target.scheme == "https" or (local and target.scheme == "http")))
        entry.update(local=local, enabled=True)
        for rate in ("input_usd", "output_usd"):
            if rate in entry:
                entry[rate] = decimal(entry[rate])
    return active


def policy(db):
    return dict(db.execute("SELECT * FROM ai_policy").fetchone())


def selected(routes, active, operation):
    legacy = "legacy-" + operation
    return routes.get(operation, legacy if legacy in active else "")


def configure(db, mode, routes, budget):
    routes = {"search": "", **routes}  # Older forms predate query expansion.
    require(mode in ("off", "local", "approved") and routes.keys() == OPERATIONS.keys())
    active = profiles(db) if any(routes.values()) else {}
    for op, name in routes.items():
        require(not name or (name in active and op in active[name]["operations"]))
    db.execute("UPDATE ai_policy SET mode=?,routes=?,monthly_usd=?",
               (mode, Jsonb(routes), decimal(budget) if budget != "" else None))


def resolve(db, operation, contexts=()):
    current = policy(db)
    require(current["mode"] != "off")
    active = profiles(db)
    name = selected(current["routes"], active, operation)
    require(name in active and operation in active[name]["operations"])
    config = active[name]
    modes = {current["mode"]}
    if contexts:
        modes.update(r[0] for r in db.execute("SELECT mode FROM ai_context WHERE resource=ANY(?)", (list(contexts),)))
    require("off" not in modes and ("local" not in modes or config["local"]))
    if operation == "embeddings":
        config["vector_space"] = config["model"] if name == "legacy-embeddings" else name + "/" + config["model"]
    return dict(config, _gateway=(db.scope, operation, name, tuple(contexts)))


def cost(config, inputs, outputs):
    if "input_usd" not in config or (outputs and "output_usd" not in config):
        return None
    return (inputs * config["input_usd"] + outputs * config.get("output_usd", 0)) / 1000000


def reserve(config, payload):
    scope, operation, profile, contexts = config["_gateway"]
    # Conservative estimate for text requests, including message framing. Provider usage wins on success.
    inputs = len(json.dumps(payload, ensure_ascii=False).encode()) + 64
    outputs = int(payload.get("max_tokens", 0))
    require(outputs >= 0)
    estimate = cost(config, inputs, outputs)
    with scope.connection(write=True) as db:
        require(resolve(db, operation, contexts) == config)
        budget = policy(db)["monthly_usd"]
        if budget is not None:
            require("input" in payload or outputs > 0, "AI budget needs an output limit")
            spent, unknown = db.execute(f"""SELECT coalesce(sum(estimated_usd),0),
                count(*) FILTER(WHERE estimated_usd IS NULL) FROM ai_usage WHERE {MONTH}""").fetchone()
            require(not unknown and estimate is not None and spent + estimate <= budget, "AI budget unavailable")
        return db.execute("""INSERT INTO ai_usage(operation,profile,model,estimated_usd)
            VALUES(?,?,?,?) RETURNING id""", (operation, profile, config["model"], estimate)).fetchone()[0]


def send(config, payload):
    from koordinator.memory.providers import request_json
    require("_gateway" in config)
    if "messages" in payload:
        if "max_tokens" in config:
            payload["max_tokens"] = int(config["max_tokens"])
        elif "max_tokens" not in payload and not config["_gateway"][2].startswith("legacy-"):
            payload["max_tokens"] = 4096
        if config.get("provider") == "deepseek":
            payload["thinking"] = {"type": "disabled"}
            payload["response_format"] = {"type": "json_object"}
    job = reserve(config, payload)
    status, inputs, outputs, amount = "failed", None, None, None
    try:
        result = request_json(config["url"], config.get("token"), payload=payload)
        require(isinstance(result, dict))
        status = "estimated"
        usage = result.get("usage")
        if isinstance(usage, dict):
            a = usage.get("prompt_tokens")
            b = usage.get("completion_tokens", 0 if "input" in payload else None)
            if all(type(t) is int and 0 <= t < 2**63 for t in (a, b)):
                inputs, outputs = a, b
                amount = cost(config, a, b)
                status = "reported"
        return result
    finally:
        with config["_gateway"][0].connection(write=True) as db:
            db.execute("""UPDATE ai_usage SET status=?,input_tokens=?,output_tokens=?,
                estimated_usd=coalesce(?,estimated_usd) WHERE id=?""", (status, inputs, outputs, amount, job))
