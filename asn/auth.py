import os
import re
from collections.abc import Iterator
from contextlib import contextmanager
from typing import NoReturn

import typer

from asn.http import APIError, AsanaClient, base_url
from asn.output import emit, fail

TOKEN_ENV = "ASANA_ACCESS_TOKEN"
WORKSPACE_ENV = "ASANA_WORKSPACE"
USER_AUTH_URL_ENV = "ASANA_USER_AUTH_URL"
MCP_HINT = "The `asana` MCP server is still usable for Asana work: `mcpx call asana <tool> ...`."

PAT_RE = re.compile(r"^[0-9]/[0-9]+(/[0-9]+)?:[0-9a-zA-Z]+$")
JWT_RE = re.compile(r"^[\w-]+\.[\w-]+\.[\w-]+$")

app = typer.Typer(no_args_is_help=True, help="Inspect the Asana credential.")


def _reauth_sentence() -> str:
    url = os.environ.get(USER_AUTH_URL_ENV)
    if url:
        return (
            f"To add REST access, the user can re-authorize at {url} "
            "(send them that link; never ask for a token in chat)."
        )
    return (
        f"REST access needs {TOKEN_ENV} (an Asana API-app OAuth access token or a personal "
        "access token) set in the environment; never ask for a token in chat."
    )


def no_token_message() -> str:
    return (
        f"no Asana REST credential is available in this environment ({TOKEN_ENV} is not set). "
        f"{MCP_HINT} REST-only operations such as `asana subtask move/reorder` need the "
        f"credential. {_reauth_sentence()}"
    )


def mcp_token_message() -> str:
    return (
        f"the token in {TOKEN_ENV} is an Asana MCP-app token: Asana answered 'This endpoint "
        "requires an API app'. That token only works through the MCP server, not the REST API. "
        f"{MCP_HINT} {_reauth_sentence()}"
    )


def get_token() -> str:
    token = os.environ.get(TOKEN_ENV, "").strip()
    if not token:
        fail(no_token_message(), 3)
    return token


def token_kind(token: str) -> str:
    if PAT_RE.match(token):
        return "personal_access_token"
    if JWT_RE.match(token):
        return "oauth_access_token"
    return "unknown"


def default_workspace() -> str | None:
    return os.environ.get(WORKSPACE_ENV) or None


def api_failure(exc: APIError) -> NoReturn:
    if exc.is_mcp_app_token:
        fail(mcp_token_message(), 3)
    fail(str(exc), 1)


@contextmanager
def client() -> Iterator[AsanaClient]:
    """Yield an authenticated client; map API errors to exit codes (3 MCP token, else 1)."""
    c = AsanaClient(get_token())
    try:
        yield c
    except APIError as exc:
        api_failure(exc)
    finally:
        c.close()


@app.command()
def status() -> None:
    """Who am I (GET /users/me), which env var supplied the token, token kind. Never prints it."""
    token = get_token()
    with client() as c:
        me = c.get_data("/users/me", {"opt_fields": "name,email,workspaces.name"})
    emit(
        {
            "authenticated": True,
            "token_source": f"env:{TOKEN_ENV}",
            "token_kind": token_kind(token),
            "token_kind_basis": "guessed from the token format; MCP-app tokens show up as exit 3",
            "base_url": base_url(),
            "default_workspace": default_workspace(),
            "user": {"gid": me.get("gid"), "name": me.get("name"), "email": me.get("email")},
            "workspaces": me.get("workspaces") or [],
        }
    )
