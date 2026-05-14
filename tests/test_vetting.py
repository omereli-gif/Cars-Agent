from cars_agent.models import Listing, SellerType, Severity, Verdict
from cars_agent.sources.mock import MockSource
from cars_agent.vetting.engine import VettingEngine

ENGINE = VettingEngine()


def _vet(listing_id: str):
    listing = MockSource().get(listing_id)
    assert listing is not None
    return ENGINE.vet(listing)


def test_total_loss_listing_is_avoid():
    report = _vet("jazz-004")  # description mentions אובדן להלכה
    assert report.verdict is Verdict.AVOID
    assert report.has_critical
    assert any(f.code == "total_loss" for f in report.flags)


def test_clean_private_listing_is_good():
    report = _vet("jazz-001")  # יד 1, no accidents, full service history
    assert report.verdict is Verdict.GOOD
    assert not report.has_critical


def test_dealer_listing_is_caution():
    report = _vet("xv-003")  # dealer
    assert report.verdict is Verdict.CAUTION
    assert any(f.code == "dealer" for f in report.flags)


def test_too_many_hands_flagged():
    report = _vet("xv-004")  # יד 4, high mileage
    codes = {f.code for f in report.flags}
    assert "too_many_hands" in codes
    assert "high_mileage" in codes


def test_accident_mention_flags_warning_not_critical():
    report = _vet("xv-002")  # mentions a minor accident
    assert report.verdict is Verdict.CAUTION
    assert not report.has_critical
    assert any(f.code == "accident_mentioned" for f in report.flags)


def test_missing_plate_flagged_as_info():
    report = _vet("xv-003")  # plate is null
    assert any(f.code == "no_plate" and f.severity is Severity.INFO for f in report.flags)


def test_action_items_always_include_clearing_report():
    report = _vet("jazz-001")
    joined = " ".join(report.action_items)
    assert "סליקה" in joined
    assert "קומפיוטסט" in joined


def test_avoid_listing_leads_action_items_with_walk_away():
    report = _vet("jazz-004")
    assert "לא להתקדם" in report.action_items[0]


def test_garage_change_flagged():
    report = _vet("jazz-002")  # description mentions החלפת מוסך
    assert any(f.code == "garage_change" for f in report.flags)


def test_engine_handles_listing_with_no_description():
    bare = Listing(
        id="bare", make="Mazda", model="3", year=2019,
        price=60000, mileage_km=50000, hand=1, seller_type=SellerType.PRIVATE,
        plate="11-111-11",
    )
    report = ENGINE.vet(bare)
    assert report.verdict is Verdict.GOOD
