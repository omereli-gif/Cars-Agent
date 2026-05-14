"""Shared data shapes for the whole agent: listings, criteria, vetting, messages."""

from __future__ import annotations

from datetime import date
from enum import Enum
from typing import Optional

from pydantic import BaseModel, Field


class SellerType(str, Enum):
    PRIVATE = "private"
    DEALER = "dealer"


class Listing(BaseModel):
    """A single used-car listing, normalized across sources (Yad2, mock, ...)."""

    id: str
    source: str = "mock"
    url: Optional[str] = None

    make: str
    model: str
    year: int
    price: int  # NIS
    mileage_km: int
    hand: int = Field(description="Owner number — 'יד' in Hebrew. 1 = first owner.")

    seller_type: SellerType = SellerType.PRIVATE
    seller_name: Optional[str] = None
    seller_phone: Optional[str] = None
    location: Optional[str] = None

    plate: Optional[str] = Field(
        default=None, description="License plate / מספר רישוי, when published."
    )
    description: Optional[str] = None
    listed_date: Optional[date] = None
    images: list[str] = Field(default_factory=list)

    def short_label(self) -> str:
        return f"{self.make} {self.model} {self.year} — {self.price:,}₪, {self.mileage_km:,} ק\"מ, יד {self.hand}"


class BuyerCriteria(BaseModel):
    """What the buyer is looking for. All fields optional — absent means 'no filter'."""

    make: Optional[str] = None
    model: Optional[str] = None
    min_year: Optional[int] = None
    max_year: Optional[int] = None
    min_price: Optional[int] = None
    max_price: Optional[int] = None
    max_mileage_km: Optional[int] = None
    max_hand: Optional[int] = None
    seller_type: Optional[SellerType] = None
    location: Optional[str] = None


class Severity(str, Enum):
    INFO = "info"
    WARNING = "warning"
    CRITICAL = "critical"


class Verdict(str, Enum):
    GOOD = "good"
    CAUTION = "caution"
    AVOID = "avoid"


class VettingFlag(BaseModel):
    """One observation the vetting engine made about a listing."""

    code: str
    severity: Severity
    message: str  # Hebrew, buyer-facing


class VettingReport(BaseModel):
    """Structured result of running the playbook checklist against a listing."""

    listing_id: str
    verdict: Verdict
    flags: list[VettingFlag] = Field(default_factory=list)
    action_items: list[str] = Field(default_factory=list)
    summary: str = ""

    @property
    def has_critical(self) -> bool:
        return any(f.severity is Severity.CRITICAL for f in self.flags)


class MessageKind(str, Enum):
    OPENING = "opening"
    REPORT_REQUEST = "report_request"


class DraftMessage(BaseModel):
    """An editable Hebrew message the buyer can send to a seller. Never auto-sent."""

    listing_id: str
    kind: MessageKind
    body: str
