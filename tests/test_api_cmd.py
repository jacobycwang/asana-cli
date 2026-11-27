import json

import httpx
import pytest
import respx
from typer.testing import CliRunner

from asn.__main__ import app
from tests.conftest import BASE, TOKEN
from tests.helpers import body, page

runner = CliRunner()


@pytest.fixture(autouse=True)
def _token(token):
    return token


@respx.mock
def test_get_prints_raw_response_and_sends_bearer():
    route = respx.get(f"{BASE}/tasks/42").mock(
        return_value=httpx.Response(200, json={"data": {"gid": "42", "name": "Fix login"}})
    )
    result = runner.invoke(app, ["api", "GET", "/tasks/42", "-q", "name,notes"])
    assert result.exit_code == 0, result.output
    assert json.loads(result.stdout) == {"data": {"gid": "42", "name": "Fix login"}}
    req = route.calls[0].request
    assert req.headers["Authorization"] == f"Bearer {TOKEN}"
    assert req.url.params["opt_fields"] == "name,notes"
    assert TOKEN not in result.output


@respx.mock
def test_get_fields_go_to_query_string():
    route = respx.get(f"{BASE}/tasks").mock(return_value=page([]))
    result = runner.invoke(
        app, ["api", "get", "tasks", "-f", "project=77", "-F", "completed_since=null"]
    )
    assert result.exit_code == 0, result.output
    params = route.calls[0].request.url.params
    assert params["project"] == "77"
    assert params["completed_since"] == "null"
    assert route.calls[0].request.content == b""


@respx.mock
def test_post_fields_are_wrapped_in_data():
    route = respx.post(f"{BASE}/tasks/9/setParent").mock(
        return_value=httpx.Response(200, json={"data": {"gid": "9"}})
    )
    result = runner.invoke(
        app,
        [
            "api",
            "POST",
            "/tasks/9/setParent",
            "-f",
            "parent=1",
            "-f",
            "insert_after=5",
            "-F",
            "liked=true",
        ],
    )
    assert result.exit_code == 0, result.output
    assert body(route.calls[0]) == {"data": {"parent": "1", "insert_after": "5", "liked": True}}


@respx.mock
def test_put_data_literal_is_wrapped():
    route = respx.put(f"{BASE}/tasks/9").mock(return_value=httpx.Response(200, json={"data": {}}))
    result = runner.invoke(app, ["api", "PUT", "/tasks/9", "--data", '{"name": "New"}'])
    assert result.exit_code == 0, result.output
    assert body(route.calls[0]) == {"data": {"name": "New"}}


@respx.mock
def test_already_wrapped_data_is_not_double_wrapped(tmp_path):
    f = tmp_path / "b.json"
    f.write_text(json.dumps({"data": {"name": "X"}}))
    route = respx.put(f"{BASE}/tasks/9").mock(return_value=httpx.Response(200, json={"data": {}}))
    result = runner.invoke(app, ["api", "PUT", "/tasks/9", "--data", f"@{f}", "-f", "notes=n"])
    assert result.exit_code == 0, result.output
    assert body(route.calls[0]) == {"data": {"name": "X", "notes": "n"}}


@respx.mock
def test_data_from_stdin():
    route = respx.post(f"{BASE}/tasks").mock(return_value=httpx.Response(201, json={"data": {}}))
    result = runner.invoke(app, ["api", "POST", "/tasks", "--data", "-"], input='{"name": "S"}')
    assert result.exit_code == 0, result.output
    assert body(route.calls[0]) == {"data": {"name": "S"}}


@respx.mock
def test_paginate_follows_offset_and_merges():
    route = respx.get(f"{BASE}/projects/7/tasks").mock(
        side_effect=[page([{"gid": "1"}, {"gid": "2"}], "tok2"), page([{"gid": "3"}])]
    )
    result = runner.invoke(app, ["api", "GET", "/projects/7/tasks", "--paginate"])
    assert result.exit_code == 0, result.output
    assert json.loads(result.stdout) == [{"gid": "1"}, {"gid": "2"}, {"gid": "3"}]
    first, second = (c.request.url.params for c in route.calls)
    assert first["limit"] == "100" and "offset" not in first
    assert second["offset"] == "tok2"


def test_paginate_rejects_non_get():
    result = runner.invoke(app, ["api", "POST", "/tasks", "--paginate"])
    assert result.exit_code == 2


def test_bad_method_and_bad_field_are_usage_errors():
    assert runner.invoke(app, ["api", "PATCHY", "/x"]).exit_code == 2
    assert runner.invoke(app, ["api", "POST", "/x", "-f", "novalue"]).exit_code == 2
    assert runner.invoke(app, ["api", "POST", "/x", "--data", "{nope"]).exit_code == 2


@respx.mock
def test_workspace_placeholder_expands(monkeypatch):
    monkeypatch.setenv("ASANA_WORKSPACE", "555")
    route = respx.get(f"{BASE}/workspaces/555/projects").mock(return_value=page([]))
    result = runner.invoke(app, ["api", "GET", "/workspaces/{workspace}/projects"])
    assert result.exit_code == 0, result.output
    assert route.called


def test_workspace_placeholder_without_env_is_usage_error():
    assert runner.invoke(app, ["api", "GET", "/workspaces/{workspace}/projects"]).exit_code == 2


@respx.mock
def test_api_error_prints_asana_messages_and_exits_1():
    respx.get(f"{BASE}/tasks/0").mock(
        return_value=httpx.Response(
            404, json={"errors": [{"message": "task: Unknown object: 0", "help": "docs..."}]}
        )
    )
    result = runner.invoke(app, ["api", "GET", "/tasks/0"])
    assert result.exit_code == 1
    assert "task: Unknown object: 0" in result.stderr
    assert result.stdout == ""


@respx.mock
def test_full_url_path_is_accepted():
    route = respx.get(f"{BASE}/users/me").mock(return_value=httpx.Response(200, json={}))
    result = runner.invoke(app, ["api", "GET", f"{BASE}/users/me"])
    assert result.exit_code == 0, result.output
    assert route.called
