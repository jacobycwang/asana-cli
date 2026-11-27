import json

import httpx
import respx
from typer.testing import CliRunner

from asn.__main__ import app
from tests.conftest import BASE

runner = CliRunner()


@respx.mock
def test_task_get_prints_data_with_opt_fields(token):
    route = respx.get(f"{BASE}/tasks/42").mock(
        return_value=httpx.Response(200, json={"data": {"gid": "42", "name": "N"}})
    )
    result = runner.invoke(app, ["task", "get", "42", "--opt-fields", "name"])
    assert result.exit_code == 0, result.output
    assert json.loads(result.stdout) == {"gid": "42", "name": "N"}
    assert route.calls[0].request.url.params["opt_fields"] == "name"


def test_task_get_without_token_exits_3():
    assert runner.invoke(app, ["task", "get", "42"]).exit_code == 3
