"""RegistryClient tests — no live network; the HTTP query is monkeypatched."""

from cars_agent.sources.registry import RegistryClient, _clean_plate


def test_clean_plate_strips_separators():
    assert _clean_plate("12-345-67") == "1234567"
    assert _clean_plate("abc") == ""


def test_enrich_rejects_empty_plate():
    out = RegistryClient().enrich_by_plate("--")
    assert out["found"] is False
    assert "error" in out


def test_enrich_maps_registry_fields(monkeypatch):
    client = RegistryClient()
    monkeypatch.setattr(
        client,
        "_query",
        lambda plate: {
            "tozeret_nm": "סובארו",
            "kinuy_mishari": "XV",
            "shnat_yitzur": 2018,
            "mivchan_acharon_dt": "2025-11-01",
            "sug_delek_nm": "בנזין",
        },
    )
    out = client.enrich_by_plate("12-345-67")
    assert out["found"] is True
    assert out["plate"] == "1234567"
    assert out["fields"]["make"] == "סובארו"
    assert out["fields"]["model"] == "XV"
    assert out["fields"]["year"] == 2018
    assert out["fields"]["last_test"] == "2025-11-01"


def test_enrich_handles_no_record(monkeypatch):
    client = RegistryClient()
    monkeypatch.setattr(client, "_query", lambda plate: None)
    out = client.enrich_by_plate("99-999-99")
    assert out["found"] is False
