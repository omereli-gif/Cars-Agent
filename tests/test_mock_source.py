from cars_agent.models import BuyerCriteria, SellerType
from cars_agent.sources.mock import MockSource


def test_get_returns_known_listing():
    src = MockSource()
    listing = src.get("xv-001")
    assert listing is not None
    assert listing.make == "Subaru" and listing.model == "XV"
    assert src.get("does-not-exist") is None


def test_search_filters_by_model_and_price():
    src = MockSource()
    hits = src.search(BuyerCriteria(model="Jazz", max_price=50000))
    assert hits, "expected at least one Jazz under 50k"
    assert all(h.model == "Jazz" and h.price <= 50000 for h in hits)


def test_search_filters_by_hand_and_seller_type():
    src = MockSource()
    hits = src.search(BuyerCriteria(max_hand=2, seller_type=SellerType.PRIVATE))
    assert hits
    assert all(h.hand <= 2 and h.seller_type is SellerType.PRIVATE for h in hits)


def test_search_ranks_lower_hand_first():
    src = MockSource()
    hits = src.search(BuyerCriteria(make="Subaru"))
    hands = [h.hand for h in hits]
    assert hands == sorted(hands), "results should be ranked by owner count ascending"


def test_search_respects_limit():
    src = MockSource()
    assert len(src.search(BuyerCriteria(), limit=3)) == 3
