from __future__ import annotations

import requests

from scripts import run_pipeline


class FakeResponse:
    def __init__(self, status_code: int, payload: dict | None = None, headers: dict | None = None):
        self.status_code = status_code
        self._payload = payload or {"ok": True}
        self.headers = headers or {}

    def raise_for_status(self) -> None:
        if self.status_code >= 400:
            error = requests.HTTPError(f"HTTP {self.status_code}")
            error.response = self
            raise error

    def json(self) -> dict:
        return self._payload


def test_request_json_retries_rate_limit(monkeypatch):
    responses = iter([FakeResponse(429, headers={"Retry-After": "1"}), FakeResponse(200, {"jobs": []})])
    sleeps: list[float] = []

    monkeypatch.setattr(run_pipeline.requests, "request", lambda *args, **kwargs: next(responses))
    monkeypatch.setattr(run_pipeline.time, "sleep", sleeps.append)

    assert run_pipeline._request_json("GET", "https://example.com") == {"jobs": []}
    assert sleeps == [1.0]


def test_workday_does_not_treat_rate_limit_as_page_size_error(monkeypatch):
    def fail(*args, **kwargs):
        response = FakeResponse(429)
        error = requests.HTTPError("HTTP 429")
        error.response = response
        raise error

    monkeypatch.setattr(run_pipeline, "_request_json", fail)

    source = {
        "endpoint": "https://example.com/jobs",
        "site_base": "https://example.com",
        "site_path": "External",
    }

    try:
        run_pipeline._workday_payload(source)
    except requests.HTTPError as error:
        assert error.response.status_code == 429
    else:
        raise AssertionError("HTTP 429 should remain a source failure")
