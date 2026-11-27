import json

import httpx
import pytest
from typer.testing import CliRunner

from asn.__main__ import app

runner = CliRunner()


@pytest.fixture(autouse=True)
def no_network(monkeypatch):
    def boom(*args, **kwargs):
        raise AssertionError("docs must not touch the network")

    monkeypatch.setattr(httpx.Client, "send", boom)


def test_bundled_topics_listed():
    result = runner.invoke(app, ["docs"])
    assert result.exit_code == 0, result.output
    names = {t["topic"] for t in json.loads(result.stdout)}
    assert {"auth", "subtasks", "quirks"} <= names


def test_topic_prints_markdown():
    result = runner.invoke(app, ["docs", "quirks"])
    assert result.exit_code == 0
    assert "Retry-After" in result.stdout


def test_search_finds_lines():
    result = runner.invoke(app, ["docs", "search", "insert_after"])
    hits = json.loads(result.stdout)
    assert any(h["topic"] == "subtasks" for h in hits)


def test_unknown_topic_is_usage_error():
    assert runner.invoke(app, ["docs", "nope"]).exit_code == 2
