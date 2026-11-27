import json

import httpx
import pytest
import respx
from typer.testing import CliRunner

from asn.__main__ import app
from tests.conftest import BASE
from tests.helpers import body, page

runner = CliRunner()


@pytest.fixture(autouse=True)
def _token(token):
    return token


def subs(*gids):
    return page([{"gid": g, "name": f"task {g}"} for g in gids])


def set_parent_route(gid):
    return respx.post(f"{BASE}/tasks/{gid}/setParent").mock(
        return_value=httpx.Response(200, json={"data": {"gid": gid}})
    )


@respx.mock
def test_list_prints_gid_and_name_in_order():
    route = respx.get(f"{BASE}/tasks/1/subtasks").mock(return_value=subs("a", "b"))
    result = runner.invoke(app, ["subtask", "list", "1"])
    assert result.exit_code == 0, result.output
    assert json.loads(result.stdout) == [
        {"gid": "a", "name": "task a"},
        {"gid": "b", "name": "task b"},
    ]
    assert route.calls[0].request.url.params["opt_fields"] == "name"


@respx.mock
def test_list_text():
    respx.get(f"{BASE}/tasks/1/subtasks").mock(return_value=subs("a", "b"))
    result = runner.invoke(app, ["subtask", "list", "1", "--text"])
    assert result.stdout.splitlines() == ["1. a  task a", "2. b  task b"]


@respx.mock
@pytest.mark.parametrize(
    "flag,expected",
    [
        (["--after", "c"], {"parent": "1", "insert_after": "c"}),
        (["--before", "c"], {"parent": "1", "insert_before": "c"}),
    ],
)
def test_move_after_before_is_one_call(flag, expected):
    route = set_parent_route("x")
    result = runner.invoke(app, ["subtask", "move", "x", "--parent", "1", *flag])
    assert result.exit_code == 0, result.output
    assert respx.calls.call_count == 1
    assert body(route.calls[0]) == {"data": expected}


@respx.mock
@pytest.mark.parametrize(
    "flag,expected",
    [
        ("--top", {"parent": "1", "insert_before": "a"}),
        ("--bottom", {"parent": "1", "insert_after": "c"}),
    ],
)
def test_move_top_bottom_anchor_on_current_ends(flag, expected):
    respx.get(f"{BASE}/tasks/1/subtasks").mock(return_value=subs("a", "b", "c", "x"))
    route = set_parent_route("x")
    result = runner.invoke(app, ["subtask", "move", "x", "--parent", "1", flag])
    assert result.exit_code == 0, result.output
    assert route.call_count == 1
    assert body(route.calls[0]) == {"data": expected}


@respx.mock
def test_move_bottom_into_empty_parent_sends_parent_only():
    respx.get(f"{BASE}/tasks/1/subtasks").mock(return_value=subs())
    route = set_parent_route("x")
    result = runner.invoke(app, ["subtask", "move", "x", "--parent", "1", "--bottom"])
    assert result.exit_code == 0, result.output
    assert body(route.calls[0]) == {"data": {"parent": "1"}}


@pytest.mark.parametrize(
    "flags",
    [[], ["--top", "--bottom"], ["--after", "a", "--top"], ["--after", "x"]],
)
def test_move_needs_exactly_one_valid_position(flags):
    result = runner.invoke(app, ["subtask", "move", "x", "--parent", "1", *flags])
    assert result.exit_code == 2


@respx.mock
def test_reorder_dry_run_prints_minimal_plan_and_writes_nothing():
    respx.get(f"{BASE}/tasks/1/subtasks").mock(return_value=subs("a", "b", "c", "d", "e"))
    result = runner.invoke(app, ["subtask", "reorder", "1", "e", "a", "b", "--dry-run"])
    assert result.exit_code == 0, result.output
    plan = json.loads(result.stdout)
    assert plan["target"] == ["e", "a", "b", "c", "d"]
    assert plan["kept"] == ["a", "b", "c", "d"]
    assert plan["moves"] == [{"task": "e", "insert_before": "a", "name": "task e"}]
    assert plan["dry_run"] is True
    assert respx.calls.call_count == 1  # only the read


@respx.mock
def test_reorder_applies_moves_and_verifies():
    respx.get(f"{BASE}/tasks/1/subtasks").mock(
        side_effect=[subs("a", "b", "c", "d"), subs("d", "c", "a", "b")]
    )
    rd = set_parent_route("d")
    rc = set_parent_route("c")
    result = runner.invoke(app, ["subtask", "reorder", "1", "d", "c"])
    assert result.exit_code == 0, result.output
    out = json.loads(result.stdout)
    assert out["verified"] is True
    assert out["final"] == ["d", "c", "a", "b"]
    assert body(rd.calls[0]) == {"data": {"parent": "1", "insert_before": "a"}}
    assert body(rc.calls[0]) == {"data": {"parent": "1", "insert_after": "d"}}


@respx.mock
def test_reorder_unlisted_before():
    respx.get(f"{BASE}/tasks/1/subtasks").mock(return_value=subs("a", "b", "c"))
    result = runner.invoke(
        app, ["subtask", "reorder", "1", "a", "--unlisted", "before", "--dry-run"]
    )
    plan = json.loads(result.stdout)
    assert plan["target"] == ["b", "c", "a"]
    assert [m["task"] for m in plan["moves"]] == ["a"]


@respx.mock
def test_reorder_already_ordered_makes_no_writes():
    respx.get(f"{BASE}/tasks/1/subtasks").mock(return_value=subs("a", "b", "c"))
    result = runner.invoke(app, ["subtask", "reorder", "1", "a", "b"])
    assert result.exit_code == 0, result.output
    out = json.loads(result.stdout)
    assert out["moves"] == [] and out["verified"] is True
    assert respx.calls.call_count == 1


@respx.mock
def test_reorder_verification_failure_exits_1():
    respx.get(f"{BASE}/tasks/1/subtasks").mock(
        side_effect=[subs("a", "b", "c"), subs("a", "b", "c")]
    )
    set_parent_route("c")
    result = runner.invoke(app, ["subtask", "reorder", "1", "c"])
    assert result.exit_code == 1
    out = json.loads(result.stdout)
    assert out["verified"] is False
    assert out["target"] == ["c", "a", "b"]
    assert out["final"] == ["a", "b", "c"]
    assert "differs" in result.stderr


@respx.mock
def test_reorder_rejects_unknown_and_duplicate_gids():
    respx.get(f"{BASE}/tasks/1/subtasks").mock(return_value=subs("a", "b"))
    assert runner.invoke(app, ["subtask", "reorder", "1", "zz"]).exit_code == 2
    assert runner.invoke(app, ["subtask", "reorder", "1", "a", "a"]).exit_code == 2


@respx.mock
def test_reorder_api_error_mid_run_exits_1():
    respx.get(f"{BASE}/tasks/1/subtasks").mock(return_value=subs("a", "b"))
    respx.post(url__regex=r".*/setParent").mock(
        return_value=httpx.Response(403, json={"errors": [{"message": "Forbidden"}]})
    )
    result = runner.invoke(app, ["subtask", "reorder", "1", "b"])
    assert result.exit_code == 1
    assert "Forbidden" in result.stderr
