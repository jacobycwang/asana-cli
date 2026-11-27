import json

import httpx
import respx
from typer.testing import CliRunner

from asn.__main__ import app
from asn.auth import token_kind
from tests.conftest import BASE, TOKEN

runner = CliRunner()

MCP_401 = httpx.Response(
    401,
    json={"errors": [{"message": "This endpoint requires an API app.", "help": "..."}]},
)


def test_no_token_exits_3_and_points_to_mcp():
    result = runner.invoke(app, ["auth", "status"])
    assert result.exit_code == 3
    err = result.stderr
    assert "no Asana REST credential is available" in err
    assert "mcpx call asana" in err
    assert result.stdout == ""


def test_no_token_mentions_reauth_link_when_set(monkeypatch):
    monkeypatch.setenv("ASANA_USER_AUTH_URL", "https://auth.example/asana")
    for argv in (["auth", "status"], ["subtask", "list", "1"], ["api", "GET", "/users/me"]):
        result = runner.invoke(app, argv)
        assert result.exit_code == 3
        assert "https://auth.example/asana" in result.stderr


@respx.mock
def test_status_reports_user_and_never_the_token(token, monkeypatch):
    monkeypatch.setenv("ASANA_WORKSPACE", "555")
    respx.get(f"{BASE}/users/me").mock(
        return_value=httpx.Response(
            200,
            json={
                "data": {
                    "gid": "9",
                    "name": "Bot",
                    "email": "b@x",
                    "workspaces": [{"gid": "555", "name": "WS"}],
                }
            },
        )
    )
    result = runner.invoke(app, ["auth", "status"])
    assert result.exit_code == 0, result.output
    out = json.loads(result.stdout)
    assert out["token_source"] == "env:ASANA_ACCESS_TOKEN"
    assert out["token_kind"] == "personal_access_token"
    assert out["user"] == {"gid": "9", "name": "Bot", "email": "b@x"}
    assert out["default_workspace"] == "555"
    assert TOKEN not in result.output


@respx.mock
def test_mcp_app_token_exits_3(token):
    respx.get(f"{BASE}/users/me").mock(return_value=MCP_401)
    result = runner.invoke(app, ["auth", "status"])
    assert result.exit_code == 3
    assert "MCP-app token" in result.stderr
    assert "mcpx call asana" in result.stderr
    assert TOKEN not in result.output


@respx.mock
def test_mcp_app_token_exits_3_on_any_command(token):
    respx.post(f"{BASE}/tasks/2/setParent").mock(return_value=MCP_401)
    result = runner.invoke(app, ["subtask", "move", "2", "--parent", "1", "--after", "3"])
    assert result.exit_code == 3
    assert "MCP-app token" in result.stderr


@respx.mock
def test_plain_401_is_a_normal_api_error(token):
    respx.get(f"{BASE}/users/me").mock(
        return_value=httpx.Response(401, json={"errors": [{"message": "Not Authorized"}]})
    )
    result = runner.invoke(app, ["auth", "status"])
    assert result.exit_code == 1
    assert "Not Authorized" in result.stderr


def test_token_kind():
    assert token_kind(TOKEN) == "personal_access_token"
    assert token_kind("2/1200/1300:abcdef") == "personal_access_token"
    assert token_kind("aaa.bbb.ccc") == "oauth_access_token"
    assert token_kind("something") == "unknown"
