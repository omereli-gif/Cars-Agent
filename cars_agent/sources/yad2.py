"""Yad2 listing source — the real Israeli data path.

This is the highest-risk component: Yad2 has Datadome-style anti-bot protection and
its internal JSON shape changes without notice. The design keeps it isolated behind
`ListingSource` so the rest of the system never depends on it working.

Strategy, in order:
  1. Yad2's internal JSON feed endpoint (fast, structured) with realistic browser headers.
  2. Playwright headless fallback — renders the search page and extracts the embedded
     ``__NEXT_DATA__`` JSON when the direct endpoint is blocked.

Both paths normalize into `Listing` via `_normalize`, which is deliberately defensive:
field names below are best-effort and SHOULD be verified against a live response
(DevTools -> Network -> XHR) before relying on this in production.
"""

from __future__ import annotations

import time
from typing import Any

from cars_agent import config
from cars_agent.models import BuyerCriteria, Listing, SellerType
from cars_agent.sources.base import ListingSource

# Yad2's gateway feed endpoint for car listings. Verify/adjust against a live request.
FEED_URL = "https://gw.yad2.co.il/feed-search-legacy/vehicles/cars"
CACHE_TTL_SECONDS = 300


def _first(d: dict, *keys: str, default: Any = None) -> Any:
    """Return the first present, non-empty value among dotted-path keys."""
    for key in keys:
        cur: Any = d
        for part in key.split("."):
            if isinstance(cur, dict) and part in cur:
                cur = cur[part]
            else:
                cur = None
                break
        if cur not in (None, "", []):
            return cur
    return default


class Yad2Source(ListingSource):
    name = "yad2"

    def __init__(self, feed_url: str = FEED_URL):
        self._feed_url = feed_url
        self._last_request = 0.0
        self._cache: dict[str, tuple[float, Any]] = {}

    # --- public API -------------------------------------------------------
    def search(self, criteria: BuyerCriteria, limit: int = 20) -> list[Listing]:
        params = self._build_params(criteria)
        raw_items = self._fetch_feed(params)
        listings: list[Listing] = []
        for raw in raw_items:
            listing = self._normalize(raw)
            # Make/model/seller filters run client-side: the feed's manufacturer codes
            # are not reliably mappable from free text, so we over-fetch and filter.
            if listing and self.matches(listing, criteria):
                listings.append(listing)
        return listings[:limit]

    def get(self, listing_id: str) -> Listing | None:
        data = self._http_get_json(
            "https://gw.yad2.co.il/feed-search-legacy/item",
            params={"token": listing_id},
        )
        if not data:
            return None
        item = data.get("data", data) if isinstance(data, dict) else data
        return self._normalize(item) if isinstance(item, dict) else None

    # --- params -----------------------------------------------------------
    @staticmethod
    def _build_params(c: BuyerCriteria) -> dict[str, str]:
        """Only the numeric ranges Yad2 reliably accepts; the rest is post-filtered."""
        params: dict[str, str] = {"page": "1"}
        if c.min_price is not None or c.max_price is not None:
            params["price"] = f"{c.min_price or 0}-{c.max_price or 9_999_999}"
        if c.max_mileage_km is not None:
            params["km"] = f"0-{c.max_mileage_km}"
        if c.min_year is not None or c.max_year is not None:
            params["year"] = f"{c.min_year or 1990}-{c.max_year or 2100}"
        if c.max_hand is not None:
            params["hand"] = f"0-{c.max_hand}"
        return params

    # --- fetching ---------------------------------------------------------
    def _fetch_feed(self, params: dict[str, str]) -> list[dict]:
        data = self._http_get_json(self._feed_url, params=params)
        if data is None:
            data = self._fetch_feed_playwright(params)
        return self._extract_items(data)

    def _http_get_json(self, url: str, params: dict[str, str]) -> Any:
        cache_key = url + "?" + "&".join(f"{k}={v}" for k, v in sorted(params.items()))
        cached = self._cache.get(cache_key)
        if cached and (time.time() - cached[0]) < CACHE_TTL_SECONDS:
            return cached[1]

        self._respect_rate_limit()
        try:
            import httpx

            resp = httpx.get(
                url,
                params=params,
                headers=config.BROWSER_HEADERS,
                timeout=config.YAD2_TIMEOUT_SECONDS,
                follow_redirects=True,
            )
            if resp.status_code != 200:
                return None
            data = resp.json()
        except Exception:
            # Network error, anti-bot block, or non-JSON body — let the caller fall back.
            return None
        self._cache[cache_key] = (time.time(), data)
        return data

    def _fetch_feed_playwright(self, params: dict[str, str]) -> Any:
        """Render the public search page and pull the embedded __NEXT_DATA__ JSON."""
        try:
            import json

            from playwright.sync_api import sync_playwright
        except Exception:
            return None

        query = "&".join(f"{k}={v}" for k, v in params.items())
        url = f"{config.YAD2_BASE_URL}/vehicles/cars?{query}"
        try:
            with sync_playwright() as p:
                browser = p.chromium.launch(headless=True)
                page = browser.new_context(
                    user_agent=config.BROWSER_HEADERS["User-Agent"],
                    locale="he-IL",
                ).new_page()
                page.goto(url, timeout=config.YAD2_TIMEOUT_SECONDS * 1000)
                raw = page.locator("#__NEXT_DATA__").inner_text(timeout=5000)
                browser.close()
            return json.loads(raw)
        except Exception:
            return None

    def _respect_rate_limit(self) -> None:
        elapsed = time.time() - self._last_request
        wait = config.YAD2_RATE_LIMIT_SECONDS - elapsed
        if wait > 0:
            time.sleep(wait)
        self._last_request = time.time()

    # --- parsing ----------------------------------------------------------
    @staticmethod
    def _extract_items(data: Any) -> list[dict]:
        """Find the list of listing dicts in whatever shape Yad2 returned."""
        if data is None:
            return []
        if isinstance(data, list):
            return [x for x in data if isinstance(x, dict)]
        if isinstance(data, dict):
            for path in ("data.feed.feed_items", "data.feed_items", "feed.feed_items",
                         "data.items", "items"):
                found = _first(data, path)
                if isinstance(found, list):
                    return [x for x in found if isinstance(x, dict)]
        return []

    @staticmethod
    def _normalize(raw: dict) -> Listing | None:
        """Best-effort map of a Yad2 feed item -> Listing. Verify keys against live data."""
        listing_id = _first(raw, "id", "token", "adNumber", "ad_number")
        if listing_id is None:
            return None
        listing_id = str(listing_id)

        is_merchant = bool(
            _first(raw, "merchant", "is_merchant", "isMerchant", default=False)
        )
        try:
            return Listing(
                id=listing_id,
                source="yad2",
                url=_first(raw, "url")
                or f"{config.YAD2_BASE_URL}/vehicles/cars/{listing_id}",
                make=str(_first(raw, "manufacturer_he", "manufacturer", "make",
                                default="")),
                model=str(_first(raw, "model_he", "model", "commercial_nickname",
                                 default="")),
                year=int(_first(raw, "year", "vehicleDates.yearOfProduction",
                                default=0) or 0),
                price=int(_first(raw, "price", "priceValue", default=0) or 0),
                mileage_km=int(_first(raw, "km", "kilometers", "mileage",
                                      default=0) or 0),
                hand=int(_first(raw, "hand", "hand_id", "currentOwner",
                                default=1) or 1),
                seller_type=SellerType.DEALER if is_merchant else SellerType.PRIVATE,
                seller_name=_first(raw, "customer_name", "merchant_name", "contact_name"),
                seller_phone=_first(raw, "phone", "cell_phone", "contact_phone"),
                location=_first(raw, "city", "address.city.text", "city_text"),
                plate=_first(raw, "plate", "license_number", "license_plate"),
                description=_first(raw, "info_text", "description", "search_text"),
                images=[
                    img for img in (_first(raw, "images", "media.images", default=[]) or [])
                    if isinstance(img, str)
                ],
            )
        except Exception:
            return None
