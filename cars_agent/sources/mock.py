"""Mock listing source — reads data/sample_listings.json.

This is the development/fallback source. Keeping it faithful to real Yad2 shapes
(private + dealer sellers, accident histories, varied mileage/hand) lets us prove
the vetting engine, agent, and UI before fighting Yad2's anti-bot protection.
"""

from __future__ import annotations

import json

from cars_agent import config
from cars_agent.models import BuyerCriteria, Listing
from cars_agent.sources.base import ListingSource


class MockSource(ListingSource):
    name = "mock"

    def __init__(self, path=None):
        self._path = path or config.SAMPLE_LISTINGS_PATH
        self._listings: list[Listing] | None = None

    def _load(self) -> list[Listing]:
        if self._listings is None:
            raw = json.loads(self._path.read_text(encoding="utf-8"))
            self._listings = [Listing(**item) for item in raw]
        return self._listings

    def search(self, criteria: BuyerCriteria, limit: int = 20) -> list[Listing]:
        hits = [l for l in self._load() if self.matches(l, criteria)]
        # Cheaper + fewer owners + lower mileage first — a reasonable default ranking.
        hits.sort(key=lambda l: (l.hand, l.mileage_km, l.price))
        return hits[:limit]

    def get(self, listing_id: str) -> Listing | None:
        return next((l for l in self._load() if l.id == listing_id), None)
