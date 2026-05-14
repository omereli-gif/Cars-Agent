"""Listing sources: a common interface plus mock and Yad2 implementations."""

from cars_agent.sources.base import ListingSource
from cars_agent.sources.mock import MockSource

__all__ = ["ListingSource", "MockSource", "get_source"]


def get_source(name: str | None = None) -> ListingSource:
    """Return a listing source by name. Defaults to config.LISTING_SOURCE.

    Yad2 is imported lazily so the mock path has no httpx/playwright dependency.
    """
    from cars_agent import config

    name = (name or config.LISTING_SOURCE).lower()
    if name == "mock":
        return MockSource()
    if name == "yad2":
        from cars_agent.sources.yad2 import Yad2Source

        return Yad2Source()
    raise ValueError(f"Unknown listing source: {name!r} (expected 'mock' or 'yad2')")
