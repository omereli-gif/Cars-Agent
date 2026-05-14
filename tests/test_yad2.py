"""Yad2Source tests — pure parsing/normalization only, no live network calls."""

from cars_agent.models import BuyerCriteria, SellerType
from cars_agent.sources import get_source
from cars_agent.sources.yad2 import Yad2Source, _first


def test_get_source_returns_yad2():
    assert isinstance(get_source("yad2"), Yad2Source)


def test_first_walks_dotted_paths_and_skips_empty():
    d = {"a": {"b": 0}, "c": "", "d": "hit", "nested": {"x": {"y": 5}}}
    assert _first(d, "missing", "d") == "hit"
    assert _first(d, "nested.x.y") == 5
    assert _first(d, "c", "d") == "hit"  # empty string is skipped
    assert _first(d, "nope", default="fallback") == "fallback"


def test_build_params_emits_only_numeric_ranges():
    params = Yad2Source._build_params(
        BuyerCriteria(min_price=30000, max_price=80000, max_mileage_km=100000, max_hand=3)
    )
    assert params["price"] == "30000-80000"
    assert params["km"] == "0-100000"
    assert params["hand"] == "0-3"


def test_extract_items_handles_multiple_shapes():
    assert Yad2Source._extract_items(None) == []
    assert Yad2Source._extract_items([{"id": 1}, "junk"]) == [{"id": 1}]
    nested = {"data": {"feed": {"feed_items": [{"id": 1}, {"id": 2}]}}}
    assert len(Yad2Source._extract_items(nested)) == 2


def test_normalize_maps_a_realistic_item():
    raw = {
        "id": 778899,
        "manufacturer_he": "סובארו",
        "model_he": "XV",
        "year": 2018,
        "price": 78000,
        "km": 62000,
        "hand": 2,
        "merchant": True,
        "city": "תל אביב",
        "info_text": "רכב שמור",
    }
    listing = Yad2Source._normalize(raw)
    assert listing is not None
    assert listing.id == "778899"
    assert listing.source == "yad2"
    assert listing.make == "סובארו" and listing.model == "XV"
    assert listing.year == 2018 and listing.price == 78000
    assert listing.seller_type is SellerType.DEALER


def test_normalize_returns_none_without_id():
    assert Yad2Source._normalize({"price": 50000}) is None


def test_search_degrades_to_empty_when_feed_unavailable(monkeypatch):
    src = Yad2Source()
    monkeypatch.setattr(src, "_http_get_json", lambda *a, **k: None)
    monkeypatch.setattr(src, "_fetch_feed_playwright", lambda *a, **k: None)
    assert src.search(BuyerCriteria(make="Subaru")) == []
