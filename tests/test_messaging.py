from cars_agent.messaging import MessageDrafter
from cars_agent.models import MessageKind
from cars_agent.sources.mock import MockSource

DRAFTER = MessageDrafter()
SRC = MockSource()


def test_opening_message_is_casual():
    msg = DRAFTER.opening(SRC.get("xv-001"))
    assert msg.kind is MessageKind.OPENING
    assert "אחי מה המצב" in msg.body
    assert "Subaru" in msg.body and "XV" in msg.body


def test_report_request_covers_the_playbook_documents():
    msg = DRAFTER.request_reports(SRC.get("xv-001"))
    assert msg.kind is MessageKind.REPORT_REQUEST
    for needle in ("רישיון", "סליקה", "טיפולים", "קומפיוטסט"):
        assert needle in msg.body


def test_report_request_asks_for_plate_when_missing():
    with_plate = DRAFTER.request_reports(SRC.get("xv-001"))  # has plate
    without_plate = DRAFTER.request_reports(SRC.get("xv-003"))  # plate is null
    assert "מספר הרישוי" in without_plate.body
    assert SRC.get("xv-001").plate in with_plate.body


def test_draft_dispatches_by_kind():
    assert DRAFTER.draft(SRC.get("xv-001"), MessageKind.OPENING).kind is MessageKind.OPENING
    assert (
        DRAFTER.draft(SRC.get("xv-001"), MessageKind.REPORT_REQUEST).kind
        is MessageKind.REPORT_REQUEST
    )
