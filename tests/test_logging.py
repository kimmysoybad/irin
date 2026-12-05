import logging

import httpx

from irin import __main__ as cli
from irin.config import settings


def test_brief_log_never_contains_request_urls(tmp_path, monkeypatch):
    """The scheduled run logs to a file; the secret calendar URL must not end up there."""
    monkeypatch.setattr(cli, "LOG_DIR", tmp_path)
    secret = "https://calendar.example.com/private-SECRET123/basic.ics"

    class StopAfterLogging(Exception):
        pass

    def fake_connect(wait_seconds=0):
        # Simulate an HTTP request being logged, then stop the run.
        logging.getLogger("httpx").info("HTTP Request: GET %s", secret)
        cli.log.info("probe line")  # proves the log file itself is being written
        raise StopAfterLogging

    monkeypatch.setattr(cli, "connect_store", fake_connect)
    root = logging.getLogger()
    old_handlers, old_level = root.handlers[:], root.level
    root.handlers = []
    try:
        try:
            cli.main(["brief", "--log"])
        except StopAfterLogging:
            pass
        for h in root.handlers:
            h.flush()
    finally:
        for h in root.handlers:
            h.close()
        root.handlers, root.level = old_handlers, old_level
        logging.getLogger("httpx").setLevel(logging.NOTSET)
    log_text = (tmp_path / "brief.log").read_text() if (tmp_path / "brief.log").exists() else ""
    assert "probe line" in log_text
    assert "SECRET123" not in log_text
    assert settings is not None and httpx is not None
