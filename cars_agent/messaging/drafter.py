"""MessageDrafter — editable Hebrew messages for first contact with a seller.

Template-based by design: predictable, instant, and works with no API key. The
Claude agent layer (agent/) can refine these per-listing when a key is present,
but the templates are always the floor.
"""

from __future__ import annotations

from cars_agent.models import DraftMessage, Listing, MessageKind


class MessageDrafter:
    def opening(self, listing: Listing) -> DraftMessage:
        """The casual opener — 'feel the vibe' first, per the playbook."""
        body = (
            f"אחי מה המצב? ראיתי את המודעה על ה{listing.make} {listing.model} "
            f"{listing.year}, נראה רכב יפה. עדיין למכירה? "
            f"אשמח לדעת אם הרכב במצב טוב ומתי אפשר לבוא לראות. תודה!"
        )
        return DraftMessage(listing_id=listing.id, kind=MessageKind.OPENING, body=body)

    def request_reports(self, listing: Listing) -> DraftMessage:
        """The follow-up: ask for the documents the playbook relies on."""
        items = ['דו"ח רישיון רכב עדכני.']
        if not listing.plate:
            items.append('מספר הרישוי של הרכב — כדי שאוכל להוציא דו"ח סליקה (עבר תאונות/ביטוח).')
        else:
            items.append(f'אאמת מול דו"ח סליקה לפי מספר הרישוי {listing.plate}.')
        items.append("היסטוריית טיפולים / חשבוניות.")

        intro = "תודה! לפני שאני מתקדם אשמח לכמה דברים כדי לבדוק את הרכב כמו שצריך:"
        numbered = "\n".join(f"{i}. {item}" for i, item in enumerate(items, start=1))
        closing = "ואשמח לתאם בדיקה בקומפיוטסט (מסלול סטנדרט) לפני סגירה. מתאים לך?"
        body = f"{intro}\n{numbered}\n{closing}"
        return DraftMessage(
            listing_id=listing.id, kind=MessageKind.REPORT_REQUEST, body=body
        )

    def draft(self, listing: Listing, kind: MessageKind) -> DraftMessage:
        if kind is MessageKind.OPENING:
            return self.opening(listing)
        return self.request_reports(listing)
