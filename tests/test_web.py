from fastapi.testclient import TestClient

from cars_agent.web.app import app

client = TestClient(app)


def test_health():
    r = client.get("/api/health")
    assert r.status_code == 200
    assert r.json()["source"] == "mock"


def test_index_page_served():
    r = client.get("/")
    assert r.status_code == 200
    assert "סוכן הרכב" in r.text


def test_search_endpoint_filters():
    r = client.post("/api/search", json={"model": "XV", "max_hand": 3})
    assert r.status_code == 200
    hits = r.json()
    assert hits and all(h["model"] == "XV" and h["hand"] <= 3 for h in hits)


def test_get_listing_and_404():
    assert client.get("/api/listing/xv-001").status_code == 200
    assert client.get("/api/listing/nope").status_code == 404


def test_vet_endpoint():
    r = client.post("/api/vet", json={"listing_id": "jazz-004"})
    assert r.status_code == 200
    assert r.json()["verdict"] == "avoid"


def test_draft_endpoints():
    opening = client.post("/api/draft", json={"listing_id": "xv-001", "kind": "opening"})
    assert opening.status_code == 200
    assert "אחי מה המצב" in opening.json()["body"]

    reports = client.post(
        "/api/draft", json={"listing_id": "xv-003", "kind": "report_request"}
    )
    assert reports.status_code == 200
    assert "סליקה" in reports.json()["body"]


def test_chat_without_api_key_degrades_gracefully(monkeypatch):
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    r = client.post("/api/chat", json={"messages": [{"role": "user", "content": "שלום"}]})
    assert r.status_code == 200
    assert r.json()["available"] is False
