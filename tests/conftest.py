import pytest

ENV_KEYS = (
    "ASANA_ACCESS_TOKEN",
    "ASANA_WORKSPACE",
    "ASANA_BASE_URL",
    "ASANA_USER_AUTH_URL",
    "ASANA_DOCS_DIR",
)
BASE = "https://asana.test/api/1.0"
TOKEN = "test-token-not-a-real-asana-pat"


@pytest.fixture(autouse=True)
def isolated_env(monkeypatch):
    for key in ENV_KEYS:
        monkeypatch.delenv(key, raising=False)
    monkeypatch.setenv("ASANA_BASE_URL", BASE)
    yield


@pytest.fixture
def token(monkeypatch):
    monkeypatch.setenv("ASANA_ACCESS_TOKEN", TOKEN)
    return TOKEN


@pytest.fixture
def no_sleep(monkeypatch):
    import asn.http

    slept: list[float] = []
    monkeypatch.setattr(asn.http.time, "sleep", slept.append)
    return slept
