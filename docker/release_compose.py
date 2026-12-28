"""Embed the PostgreSQL configs so a release only needs one Compose file."""
from pathlib import Path
from textwrap import indent

root = Path(__file__).resolve().parents[1]
for line in (root / "compose.yaml").read_text().splitlines():
    if line.startswith("    file: ./docker/"):
        source = root / line.split(": ", 1)[1]
        print("    content: |")
        # Let the database shell expand variables, never the operator's Compose client.
        print(indent(source.read_text().replace("$", "$$").rstrip(), "      "))
    else:
        print(line)
