"""Run with python -m tests.benchmark_memory on a disposable local PostgreSQL database."""
import json
import os
import statistics
import tempfile
from pathlib import Path
from time import perf_counter

from koordinator.directory import Directory
from koordinator.memory.commands import execute
from koordinator.memory.worker import process_one


def profile(root, users, samples=100):
    directory = Directory(root)
    key = directory.create("Benchmark")
    project = directory.project(key, "pilot")
    for number in range(users):
        project.grant("@operator", f"user{number}", "worker")
    owner = project.bind("user0")
    context = execute(owner, "create_context", dict(title="Pilot"))["id"]
    execute(owner, "share", dict(resource=context, revision=1, visibility="inherited"))
    durations = {label: [] for label in ("intake", "index", "inspect", "search")}

    def measure(label, function, *args):
        start = perf_counter()
        result = function(*args)
        durations[label].append((perf_counter()-start)*1000)
        return result

    for number in range(samples):
        args = dict(title="Test", external_id=str(number), context=context, version=1,
                    private=number % 5 == 0, body=f"catalog {number}\nSearch example\nAPI release")
        record = measure("intake", execute, owner, "sync", args)
        if not measure("index", process_one, project.path):
            raise RuntimeError("Missing job")
    for n in range(samples):
        store = project.bind(f"user{n % users}")
        measure("inspect", execute, store, "inspect", dict(resource=record["resource"]))
        result = measure("search", execute, store, "search", dict(query="catalog", limit=100))
        expected = samples if n % users == 0 else samples - samples//5
        if len(result["items"]) != expected:
            raise RuntimeError("Wrong result count")
    return {label: dict(median_ms=round(statistics.median(times), 2),
                        p95_ms=round(statistics.quantiles(times, n=20, method="inclusive")[-1], 2))
            for label, times in durations.items()}


if __name__ == "__main__":
    os.environ["KOORDINATOR_DSN"] = os.environ["KOORDINATOR_TEST_DSN"]
    for size in (2, 50):
        with tempfile.TemporaryDirectory() as temp:
            print(json.dumps({size: profile(Path(temp), size)}), flush=True)
