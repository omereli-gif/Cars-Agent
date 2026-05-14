"""RegistryClient — enrich a listing with official data from data.gov.il.

data.gov.il runs CKAN; the vehicle registry is queried via ``datastore_search``.
This is registry data keyed by license plate (make/model/year/test dates) — NOT
for-sale listings. It only helps once a plate is known, which many listings omit.

The endpoint can return 403 to non-browser clients, so we send realistic headers
and retry with exponential backoff. Any failure degrades to ``{"found": False}``.
"""

from __future__ import annotations

import time
from typing import Any

from cars_agent import config

MAX_ATTEMPTS = 3

# CKAN record field -> our normalized key. Field names per the registry dataset.
_FIELD_MAP = {
    "tozeret_nm": "make",
    "kinuy_mishari": "model",
    "degem_nm": "model_code",
    "shnat_yitzur": "year",
    "mivchan_acharon_dt": "last_test",
    "tokef_dt": "test_valid_until",
    "tzeva_rechev": "color",
    "baalut": "ownership",
    "sug_delek_nm": "fuel",
    "moed_aliya_lakvish": "first_on_road",
}


def _clean_plate(plate: str) -> str:
    return "".join(ch for ch in str(plate) if ch.isdigit())


class RegistryClient:
    def __init__(self, resource_id: str | None = None, base_url: str | None = None):
        self.resource_id = resource_id or config.REGISTRY_RESOURCE_ID
        self.base_url = base_url or config.REGISTRY_BASE_URL

    def enrich_by_plate(self, plate: str) -> dict[str, Any]:
        """Return {'found': bool, 'plate', 'fields': {...}} — never raises."""
        cleaned = _clean_plate(plate)
        if not cleaned:
            return {"found": False, "error": "empty or invalid plate"}

        record = self._query(cleaned)
        if record is None:
            return {"found": False, "plate": cleaned}

        fields = {
            our_key: record[ckan_key]
            for ckan_key, our_key in _FIELD_MAP.items()
            if record.get(ckan_key) not in (None, "")
        }
        return {"found": True, "plate": cleaned, "fields": fields}

    def _query(self, plate: str) -> dict | None:
        params = {"resource_id": self.resource_id, "q": plate, "limit": 1}
        for attempt in range(MAX_ATTEMPTS):
            try:
                import httpx

                resp = httpx.get(
                    self.base_url,
                    params=params,
                    headers=config.BROWSER_HEADERS,
                    timeout=15.0,
                )
                if resp.status_code == 200:
                    records = resp.json().get("result", {}).get("records", [])
                    return records[0] if records else None
            except Exception:
                pass
            if attempt < MAX_ATTEMPTS - 1:
                time.sleep(2 ** attempt)  # 1s, 2s backoff
        return None
