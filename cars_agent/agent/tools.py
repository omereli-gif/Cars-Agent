"""Tool schemas exposed to Claude + the dispatcher that runs them.

The agent never touches the listing sources directly — it goes through these
tools, so the same code path serves both the chat agent and (conceptually) the UI.
"""

from __future__ import annotations

import json

from cars_agent.messaging import MessageDrafter
from cars_agent.models import BuyerCriteria, MessageKind, SellerType
from cars_agent.sources.base import ListingSource
from cars_agent.vetting import VettingEngine

TOOL_SCHEMAS = [
    {
        "name": "search_listings",
        "description": "חיפוש מודעות רכב יד שנייה לפי קריטריונים. כל השדות אופציונליים.",
        "input_schema": {
            "type": "object",
            "properties": {
                "make": {"type": "string", "description": "יצרן, למשל Subaru"},
                "model": {"type": "string", "description": "דגם, למשל XV"},
                "min_year": {"type": "integer"},
                "max_year": {"type": "integer"},
                "min_price": {"type": "integer", "description": "מחיר בשקלים"},
                "max_price": {"type": "integer", "description": "מחיר בשקלים"},
                "max_mileage_km": {"type": "integer"},
                "max_hand": {"type": "integer", "description": "מספר יד מקסימלי (1-3 מומלץ)"},
                "seller_type": {"type": "string", "enum": ["private", "dealer"]},
                "location": {"type": "string"},
            },
        },
    },
    {
        "name": "vet_listing",
        "description": "בדיקת רכב לפי השיטה — מחזיר ורדיקט, דגלים אדומים ורשימת פעולות.",
        "input_schema": {
            "type": "object",
            "properties": {"listing_id": {"type": "string"}},
            "required": ["listing_id"],
        },
    },
    {
        "name": "draft_opening_message",
        "description": 'ניסוח הודעת פתיחה קלילה למוכר ("אחי מה המצב?"). לא נשלח אוטומטית.',
        "input_schema": {
            "type": "object",
            "properties": {"listing_id": {"type": "string"}},
            "required": ["listing_id"],
        },
    },
    {
        "name": "draft_report_request",
        "description": 'ניסוח בקשה למוכר לדו"ח רישיון, דו"ח סליקה והיסטוריית טיפולים.',
        "input_schema": {
            "type": "object",
            "properties": {"listing_id": {"type": "string"}},
            "required": ["listing_id"],
        },
    },
    {
        "name": "enrich_with_registry",
        "description": "משיכת נתוני רישום רשמיים ממאגר משרד התחבורה לפי מספר רישוי.",
        "input_schema": {
            "type": "object",
            "properties": {"plate": {"type": "string"}},
            "required": ["plate"],
        },
    },
]


def _dump(obj) -> str:
    return json.dumps(obj, ensure_ascii=False, default=str)


class ToolKit:
    """Bundles the dependencies the tools need and dispatches tool calls by name."""

    def __init__(
        self,
        source: ListingSource,
        engine: VettingEngine | None = None,
        drafter: MessageDrafter | None = None,
    ):
        self.source = source
        self.engine = engine or VettingEngine()
        self.drafter = drafter or MessageDrafter()

    @property
    def schemas(self) -> list[dict]:
        return TOOL_SCHEMAS

    def dispatch(self, name: str, tool_input: dict) -> str:
        handler = getattr(self, f"_tool_{name}", None)
        if handler is None:
            return _dump({"error": f"unknown tool {name!r}"})
        try:
            return handler(tool_input)
        except Exception as exc:  # surface errors to the model rather than crashing
            return _dump({"error": str(exc)})

    # --- individual tools -------------------------------------------------
    def _tool_search_listings(self, i: dict) -> str:
        if i.get("seller_type"):
            i = {**i, "seller_type": SellerType(i["seller_type"])}
        criteria = BuyerCriteria(**i)
        listings = self.source.search(criteria, limit=10)
        return _dump(
            {
                "count": len(listings),
                "listings": [
                    {
                        "id": l.id,
                        "label": l.short_label(),
                        "seller_type": l.seller_type.value,
                        "location": l.location,
                        "has_plate": bool(l.plate),
                        "description": l.description,
                    }
                    for l in listings
                ],
            }
        )

    def _tool_vet_listing(self, i: dict) -> str:
        listing = self.source.get(i["listing_id"])
        if listing is None:
            return _dump({"error": f"listing {i['listing_id']!r} not found"})
        report = self.engine.vet(listing)
        return _dump(
            {
                "listing": listing.short_label(),
                "verdict": report.verdict.value,
                "summary": report.summary,
                "flags": [
                    {"severity": f.severity.value, "message": f.message}
                    for f in report.flags
                ],
                "action_items": report.action_items,
            }
        )

    def _tool_draft_opening_message(self, i: dict) -> str:
        listing = self.source.get(i["listing_id"])
        if listing is None:
            return _dump({"error": f"listing {i['listing_id']!r} not found"})
        return _dump({"message": self.drafter.opening(listing).body})

    def _tool_draft_report_request(self, i: dict) -> str:
        listing = self.source.get(i["listing_id"])
        if listing is None:
            return _dump({"error": f"listing {i['listing_id']!r} not found"})
        return _dump({"message": self.drafter.request_reports(listing).body})

    def _tool_enrich_with_registry(self, i: dict) -> str:
        try:
            from cars_agent.sources.registry import RegistryClient
        except Exception as exc:
            return _dump({"error": f"registry client unavailable: {exc}"})
        result = RegistryClient().enrich_by_plate(i["plate"])
        return _dump(result)
