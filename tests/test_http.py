import httpx
import respx

from asn.http import AsanaClient, normalize_path
from tests.conftest import BASE


@respx.mock
def test_429_honors_retry_after(no_sleep):
    route = respx.get(f"{BASE}/users/me").mock(
        side_effect=[
            httpx.Response(429, headers={"Retry-After": "7"}, json={"errors": []}),
            httpx.Response(200, json={"data": {"gid": "1"}}),
        ]
    )
    assert AsanaClient("t").get("/users/me") == {"data": {"gid": "1"}}
    assert route.call_count == 2
    assert no_sleep == [7.0]


@respx.mock
def test_5xx_backs_off_then_gives_up(no_sleep):
    respx.get(f"{BASE}/users/me").mock(return_value=httpx.Response(503, text="down"))
    client = AsanaClient("t", max_retries=3)
    try:
        client.get("/users/me")
        raise AssertionError("expected APIError")
    except Exception as exc:
        assert getattr(exc, "status", None) == 503
    assert no_sleep == [1.0, 2.0]


def test_normalize_path():
    assert normalize_path("tasks/1", BASE) == "/tasks/1"
    assert normalize_path("/api/1.0/tasks/1", BASE) == "/tasks/1"
    assert normalize_path(f"{BASE}/tasks/1", BASE) == "/tasks/1"
    assert normalize_path("https://app.asana.com/api/1.0/tasks/1", BASE) == "/tasks/1"
