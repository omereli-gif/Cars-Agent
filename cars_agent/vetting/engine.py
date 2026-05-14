"""VettingEngine — runs the checklist and assembles a buyer-facing report."""

from __future__ import annotations

from cars_agent.models import Listing, Severity, Verdict, VettingFlag, VettingReport
from cars_agent.vetting import checklist

# The core actions the playbook says to take for *every* serious candidate.
BASE_ACTION_ITEMS = (
    'בקש מהמוכר דו"ח רישיון רכב עדכני.',
    'הוצא דו"ח סליקה (כ-12₪) לפי מספר הרישוי — חושף עבר תאונות וביטוח.',
    "בקש את היסטוריית הטיפולים המלאה (חשבוניות / חשבונית דיגיטלית).",
    "קבע בדיקה לפני קנייה — מומלץ קומפיוטסט, מסלול סטנדרט.",
)


class VettingEngine:
    """Stateless: feed it a Listing, get back a VettingReport."""

    def vet(self, listing: Listing) -> VettingReport:
        flags = checklist.run_all(listing)
        verdict = self._verdict(flags)
        action_items = self._action_items(listing, flags, verdict)
        summary = self._summary(listing, verdict, flags)
        return VettingReport(
            listing_id=listing.id,
            verdict=verdict,
            flags=flags,
            action_items=action_items,
            summary=summary,
        )

    @staticmethod
    def _verdict(flags: list[VettingFlag]) -> Verdict:
        if any(f.severity is Severity.CRITICAL for f in flags):
            return Verdict.AVOID
        if any(f.severity is Severity.WARNING for f in flags):
            return Verdict.CAUTION
        return Verdict.GOOD

    @staticmethod
    def _action_items(
        listing: Listing, flags: list[VettingFlag], verdict: Verdict
    ) -> list[str]:
        codes = {f.code for f in flags}
        items: list[str] = []
        if verdict is Verdict.AVOID:
            items.append("מומלץ לא להתקדם עם הרכב הזה — יש דגל אדום קריטי.")
        if "no_plate" in codes:
            items.append("בקש מהמוכר את מספר הרישוי — בלעדיו אי אפשר להוציא דוחות.")
        if "dealer" in codes:
            items.append("שקול לדלג לטובת מוכר פרטי, או היזהר במיוחד מול הסוחר.")
        items.extend(BASE_ACTION_ITEMS)
        return items

    @staticmethod
    def _summary(listing: Listing, verdict: Verdict, flags: list[VettingFlag]) -> str:
        headline = {
            Verdict.GOOD: "נראה מבטיח",
            Verdict.CAUTION: "אפשרי בזהירות",
            Verdict.AVOID: "מומלץ להימנע",
        }[verdict]
        warnings = [f.message for f in flags if f.severity is not Severity.INFO]
        detail = (" " + " ".join(warnings)) if warnings else " לא נמצאו דגלים אדומים בולטים במודעה."
        return f"{listing.short_label()} — {headline}.{detail}"
