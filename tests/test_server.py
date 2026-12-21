"""Tests that run without a real GoHighLevel account: the GHL API is replaced with fake data."""
import os
from datetime import datetime, timedelta, timezone

os.environ.setdefault("GHL_TOKEN", "test")
os.environ.setdefault("GHL_LOCATION_ID", "test")

import server  # noqa: E402


def iso(days_ago: int) -> str:
    return (datetime.now(timezone.utc) - timedelta(days=days_ago)).strftime("%Y-%m-%dT%H:%M:%S.000Z")


FAKE_OPPS = [
    {"name": "Old lead", "updatedAt": iso(30), "pipelineStageId": "s1", "monetaryValue": 500, "contact": {"id": "c1", "name": "Old lead"}},
    {"name": "Fresh lead", "updatedAt": iso(1), "pipelineStageId": "s2", "monetaryValue": 300, "contact": {"id": "c2", "name": "Fresh lead"}},
]


def fake_setup(monkeypatch, calls):
    monkeypatch.setattr(server, "open_opportunities", lambda: FAKE_OPPS)
    monkeypatch.setattr(server, "stage_names", lambda: {"s1": ("Sales", "New"), "s2": ("Sales", "Quoted")})

    def fake_ghl(path, version="2021-07-28", body=None, **params):
        calls.append((path, body))
        return {}
    monkeypatch.setattr(server, "ghl", fake_ghl)


def test_parse_time_handles_utc_and_business_time():
    assert server.parse_time("2026-12-01T10:00:00.000Z").tzinfo is not None
    assert server.parse_time("2026-12-01T10:00:00").tzinfo == server.TZ


def test_stale_leads_only_lists_old_opportunities(monkeypatch):
    fake_setup(monkeypatch, [])
    result = server.stale_leads(days=7)
    assert "Old lead" in result and "Fresh lead" not in result


def test_pipeline_summary_totals(monkeypatch):
    fake_setup(monkeypatch, [])
    result = server.pipeline_summary()
    assert "Total: 2 open deals worth $800" in result


def test_follow_up_preview_writes_nothing(monkeypatch):
    calls = []
    fake_setup(monkeypatch, calls)
    result = server.create_follow_up_tasks(days=7, confirm=False)
    assert "PREVIEW ONLY" in result and calls == []


def test_read_only_blocks_writes(monkeypatch):
    calls = []
    fake_setup(monkeypatch, calls)
    monkeypatch.setattr(server, "READ_ONLY", True)
    result = server.create_follow_up_tasks(days=7, confirm=True)
    assert "READ_ONLY" in result and calls == []
