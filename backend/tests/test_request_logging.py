from __future__ import annotations

import sys

from fastapi.testclient import TestClient

from app.main import app


class BrokenPipeStderr:
    def write(self, _message: str) -> None:
        raise BrokenPipeError("stderr pipe is closed")

    def flush(self) -> None:
        raise BrokenPipeError("stderr pipe is closed")


def test_request_logging_does_not_break_response_when_stderr_is_closed(monkeypatch) -> None:
    monkeypatch.setattr(sys, "stderr", BrokenPipeStderr())

    with TestClient(app, raise_server_exceptions=False) as client:
        response = client.get("/")

    assert response.status_code == 200
