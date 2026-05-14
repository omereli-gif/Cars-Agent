import json

from cars_agent.agent.core import ConversationAgent
from cars_agent.agent.tools import ToolKit
from cars_agent.sources.mock import MockSource

KIT = ToolKit(MockSource())


def test_search_tool_returns_listings():
    out = json.loads(KIT.dispatch("search_listings", {"model": "XV", "max_hand": 2}))
    assert out["count"] >= 1
    assert all("XV" in l["label"] for l in out["listings"])


def test_vet_tool_returns_verdict():
    out = json.loads(KIT.dispatch("vet_listing", {"listing_id": "jazz-004"}))
    assert out["verdict"] == "avoid"
    assert out["flags"]


def test_vet_tool_unknown_listing_returns_error():
    out = json.loads(KIT.dispatch("vet_listing", {"listing_id": "ghost"}))
    assert "error" in out


def test_draft_tools():
    opening = json.loads(KIT.dispatch("draft_opening_message", {"listing_id": "xv-001"}))
    assert "אחי מה המצב" in opening["message"]
    reports = json.loads(KIT.dispatch("draft_report_request", {"listing_id": "xv-001"}))
    assert "סליקה" in reports["message"]


def test_unknown_tool_returns_error():
    out = json.loads(KIT.dispatch("does_not_exist", {}))
    assert "error" in out


def test_agent_reports_unavailable_without_api_key(monkeypatch):
    monkeypatch.setattr("cars_agent.agent.core.config.ANTHROPIC_API_KEY", "")
    agent = ConversationAgent(MockSource())
    assert agent.is_available() is False
