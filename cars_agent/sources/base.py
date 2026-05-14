"""The ListingSource abstraction. Everything downstream depends on this, not on Yad2."""

from __future__ import annotations

from abc import ABC, abstractmethod

from cars_agent.models import BuyerCriteria, Listing


class ListingSource(ABC):
    """A place to find used-car listings.

    Implementations must normalize their results into `Listing` so the vetting
    engine, agent, and web layer never care where a listing came from.
    """

    name: str = "base"

    @abstractmethod
    def search(self, criteria: BuyerCriteria, limit: int = 20) -> list[Listing]:
        """Return listings matching the buyer's criteria, best matches first."""

    @abstractmethod
    def get(self, listing_id: str) -> Listing | None:
        """Return a single listing by id, or None if it can't be found."""

    @staticmethod
    def matches(listing: Listing, criteria: BuyerCriteria) -> bool:
        """Shared filter logic — usable by any source that fetches a broad set first."""
        c = criteria
        if c.make and c.make.lower() not in listing.make.lower():
            return False
        if c.model and c.model.lower() not in listing.model.lower():
            return False
        if c.min_year is not None and listing.year < c.min_year:
            return False
        if c.max_year is not None and listing.year > c.max_year:
            return False
        if c.min_price is not None and listing.price < c.min_price:
            return False
        if c.max_price is not None and listing.price > c.max_price:
            return False
        if c.max_mileage_km is not None and listing.mileage_km > c.max_mileage_km:
            return False
        if c.max_hand is not None and listing.hand > c.max_hand:
            return False
        if c.seller_type is not None and listing.seller_type is not c.seller_type:
            return False
        if c.location and listing.location and c.location.lower() not in listing.location.lower():
            return False
        return True
