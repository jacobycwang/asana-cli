import json
import os
from pathlib import Path

import typer

from asn.output import emit, fail, hint, json_mode

DOCS_ENV = "ASANA_DOCS_DIR"
MAX_HITS = 50
SEARCH_KEYWORD = "search"


def docs_dir() -> Path | None:
    override = os.environ.get(DOCS_ENV)
    if override:
        return Path(override).expanduser()
    for candidate in (Path(__file__).parent.parent / "docs", Path(__file__).parent / "docs"):
        if candidate.is_dir():
            return candidate
    return None


def topics() -> list[dict[str, str]]:
    directory = docs_dir()
    if not directory or not directory.is_dir():
        return []
    return [{"topic": p.stem, "path": str(p)} for p in sorted(directory.glob("*.md"))]


def search(query: str) -> list[dict[str, object]]:
    needle = query.lower()
    hits: list[dict[str, object]] = []
    for t in topics():
        for n, line in enumerate(Path(t["path"]).read_text().splitlines(), 1):
            if needle in line.lower():
                hits.append({"topic": t["topic"], "line": n, "text": line})
                if len(hits) >= MAX_HITS:
                    return hits
    return hits


def docs(
    topic: str | None = typer.Argument(None, help="Topic name, or 'search'"),
    query: str | None = typer.Argument(None, help="Query when topic is 'search'"),
) -> None:
    """List bundled docs, print one topic, or `asana docs search QUERY`. Offline."""
    if topic == SEARCH_KEYWORD:
        if not query:
            fail("usage: asana docs search QUERY", 2)
        emit(search(query))
        return
    if topic is None:
        emit(topics())
        return
    available = topics()
    match = next((t for t in available if t["topic"] == topic), None)
    if match is None:
        hint(json.dumps(available, ensure_ascii=False))
        fail(f"unknown docs topic {topic!r}", 2)
    content = Path(match["path"]).read_text()
    if json_mode():
        emit({"topic": topic, "content": content})
    else:
        typer.echo(content, nl=False)
