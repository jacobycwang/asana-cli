import json

import httpx

from tests.conftest import BASE


def body(call) -> dict:
    return json.loads(call.request.content)


def page(items, offset=None) -> httpx.Response:
    nxt = {"offset": offset, "path": "/x", "uri": f"{BASE}/x"} if offset else None
    return httpx.Response(200, json={"data": items, "next_page": nxt})
