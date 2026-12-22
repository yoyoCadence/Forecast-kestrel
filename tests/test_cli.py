import json
import sys

import httpx
import pytest

from kestrel import cli


@pytest.fixture
def env(monkeypatch):
    monkeypatch.setenv("KESTREL_API_TOKEN", "secret-token")
    monkeypatch.setenv("KESTREL_API_URL", "https://kestrel.test/")


def invoke(monkeypatch, *argv):
    monkeypatch.setattr(sys, "argv", ["kestrel", *argv])
    cli.main()


def fake_request(monkeypatch, response=None, error=None):
    calls = []

    def request(method, url, **kwargs):
        calls.append((method, url, kwargs))
        if error:
            raise error
        return response

    monkeypatch.setattr(cli.httpx, "request", request)
    return calls


def test_rejects_paths_outside_the_api(monkeypatch, capsys, env):
    calls = fake_request(monkeypatch)
    with pytest.raises(SystemExit) as exit_info:
        invoke(monkeypatch, "GET", "/admin")
    assert exit_info.value.code == 2
    assert "/v1/" in capsys.readouterr().err
    assert calls == []


def test_requires_a_token(monkeypatch, capsys):
    monkeypatch.delenv("KESTREL_API_TOKEN", raising=False)
    calls = fake_request(monkeypatch)
    with pytest.raises(SystemExit) as exit_info:
        invoke(monkeypatch, "GET", "/v1/events")
    assert exit_info.value.code == 2
    assert "KESTREL_API_TOKEN" in capsys.readouterr().err
    assert calls == []


def test_sends_token_and_body_and_prints_json(monkeypatch, capsys, env, tmp_path):
    body = tmp_path / "event.json"
    body.write_text(json.dumps({"slug": "example"}))
    calls = fake_request(monkeypatch, httpx.Response(201, json={"slug": "example", "名": "值"}))

    invoke(monkeypatch, "POST", "/v1/events", "--json-file", str(body))

    method, url, kwargs = calls[0]
    assert (method, url) == ("POST", "https://kestrel.test/v1/events")
    assert kwargs["headers"] == {"Authorization": "Bearer secret-token"}
    assert kwargs["json"] == {"slug": "example"}
    out = capsys.readouterr().out
    assert json.loads(out) == {"slug": "example", "名": "值"}
    assert "值" in out


def test_default_url_and_no_body(monkeypatch, capsys):
    monkeypatch.setenv("KESTREL_API_TOKEN", "secret-token")
    monkeypatch.delenv("KESTREL_API_URL", raising=False)
    calls = fake_request(monkeypatch, httpx.Response(200, json=[]))
    invoke(monkeypatch, "GET", "/v1/events")
    _method, url, kwargs = calls[0]
    assert url == "http://127.0.0.1:8000/v1/events"
    assert kwargs["json"] is None
    assert json.loads(capsys.readouterr().out) == []


def test_error_response_exits_with_status(monkeypatch, capsys, env):
    fake_request(monkeypatch, httpx.Response(409, text="conflict"))
    with pytest.raises(SystemExit) as exit_info:
        invoke(monkeypatch, "PUT", "/v1/events/example")
    assert exit_info.value.code == 1
    assert "409 conflict" in capsys.readouterr().err


def test_network_error_exits_cleanly(monkeypatch, capsys, env):
    fake_request(monkeypatch, error=httpx.ConnectError("connection refused"))
    with pytest.raises(SystemExit) as exit_info:
        invoke(monkeypatch, "GET", "/v1/events")
    assert exit_info.value.code == 1
    assert "connection refused" in capsys.readouterr().err
