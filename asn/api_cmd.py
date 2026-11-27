import json
import sys
from pathlib import Path
from typing import Any

import typer

from asn.auth import WORKSPACE_ENV, client, default_workspace
from asn.output import emit, fail

BODY_METHODS = frozenset({"POST", "PUT", "PATCH"})
METHODS = BODY_METHODS | {"GET", "DELETE"}
WORKSPACE_PLACEHOLDER = "{workspace}"


def parse_fields(raw: list[str] | None, typed: list[str] | None) -> dict[str, Any]:
    """-f key=value keeps strings; -F key=json parses the value as JSON (falls back to string)."""
    fields: dict[str, Any] = {}
    for item in raw or []:
        key, sep, value = item.partition("=")
        if not sep or not key:
            fail(f"bad -f item {item!r}; expected key=value", 2)
        fields[key] = value
    for item in typed or []:
        key, sep, value = item.partition("=")
        if not sep or not key:
            fail(f"bad -F item {item!r}; expected key=json", 2)
        try:
            fields[key] = json.loads(value)
        except json.JSONDecodeError:
            fields[key] = value
    return fields


def load_data(source: str) -> Any:
    if source == "-":
        raw = sys.stdin.read()
    elif source.startswith("@"):
        path = Path(source[1:]).expanduser()
        if not path.is_file():
            fail(f"--data file not found: {path}", 2)
        raw = path.read_text()
    else:
        raw = source
    try:
        return json.loads(raw)
    except json.JSONDecodeError as exc:
        fail(f"--data is not valid JSON ({exc}); pass @file, - for stdin, or a JSON literal", 2)


def build_body(data: Any, fields: dict[str, Any]) -> Any:
    """Merge fields into the body and wrap it in {"data": ...} unless the caller already did."""
    wrapped = isinstance(data, dict) and "data" in data
    if wrapped:
        if fields:
            if not isinstance(data["data"], dict):
                fail("cannot merge -f/-F fields into a non-object `data`", 2)
            data["data"].update(fields)
        return data
    if data is None:
        data = {}
    if fields:
        if not isinstance(data, dict):
            fail("cannot merge -f/-F fields into a non-object --data body", 2)
        data.update(fields)
    return {"data": data}


def query_value(value: Any) -> str:
    return value if isinstance(value, str) else json.dumps(value)


def resolve_path(path: str) -> str:
    if WORKSPACE_PLACEHOLDER in path:
        ws = default_workspace()
        if not ws:
            fail(f"path uses {WORKSPACE_PLACEHOLDER} but {WORKSPACE_ENV} is not set", 2)
        path = path.replace(WORKSPACE_PLACEHOLDER, ws)
    return path


def api(
    method: str = typer.Argument(..., metavar="METHOD", help="GET, POST, PUT, DELETE"),
    path: str = typer.Argument(..., metavar="PATH", help="e.g. /tasks/123; {workspace} expands"),
    raw_fields: list[str] = typer.Option(
        None, "-f", "--raw-field", help="key=value (string). GET/DELETE: query; else body"
    ),
    fields: list[str] = typer.Option(
        None, "-F", "--field", help="key=json (typed: true, 3, null, [..], {..})"
    ),
    data: str | None = typer.Option(
        None, "--data", "-d", help="Body: @file, - (stdin) or a JSON literal"
    ),
    opt_fields: str | None = typer.Option(
        None, "--opt-fields", "-q", help="Comma-separated opt_fields (query string)"
    ),
    paginate: bool = typer.Option(
        False, "--paginate", help="GET only: follow next_page, print one merged JSON array"
    ),
) -> None:
    """Call any Asana REST endpoint, like `gh api`. Prints Asana's JSON response."""
    verb = method.upper()
    if verb not in METHODS:
        fail(f"unsupported method {method!r}; use one of {', '.join(sorted(METHODS))}", 2)
    if paginate and verb != "GET":
        fail("--paginate only works with GET", 2)
    path = resolve_path(path)
    merged = parse_fields(raw_fields, fields)

    params: dict[str, Any] = {}
    body: Any = None
    if verb in BODY_METHODS:
        body = build_body(load_data(data) if data else None, merged)
    else:
        if data:
            fail(f"--data is not allowed with {verb}; use -f/-F for query parameters", 2)
        params = {k: query_value(v) for k, v in merged.items()}
    if opt_fields:
        params["opt_fields"] = opt_fields

    with client() as c:
        if paginate:
            result = c.paginate(path, params)
        else:
            result = c.request(verb, path, params=params, json=body)
    emit(result)
