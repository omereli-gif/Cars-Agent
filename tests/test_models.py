from cars_agent.models import BuyerCriteria, Listing, SellerType


def test_listing_round_trips_and_labels():
    listing = Listing(
        id="t-1", make="Subaru", model="XV", year=2018,
        price=78000, mileage_km=62000, hand=2,
    )
    assert listing.seller_type is SellerType.PRIVATE  # default
    assert "Subaru XV 2018" in listing.short_label()
    assert "78,000" in listing.short_label()


def test_buyer_criteria_all_optional():
    c = BuyerCriteria()
    assert c.make is None and c.max_hand is None
