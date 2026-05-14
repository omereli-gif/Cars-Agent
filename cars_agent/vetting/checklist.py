"""Individual vetting rules, straight from the buyer's playbook.

Each rule takes a Listing and returns zero or more VettingFlag objects. The engine
collects them, derives a verdict, and assembles the action items.
"""

from __future__ import annotations

from datetime import date

from cars_agent.models import Listing, SellerType, Severity, VettingFlag

# --- keyword sets ---------------------------------------------------------
TOTAL_LOSS_TERMS = ("אובדן להלכה", "אובדן גמור", "אובדן מוחלט")
ACCIDENT_TERMS = ("תאונה", "תאונות", "נזק", "פגיעה")
NO_ACCIDENT_TERMS = ("ללא תאונות", "אין תאונות", "ללא תאונה")
REPAIR_TERMS = ("שופץ", "שיפוץ", "כריות אוויר", "כרית אוויר")
GARAGE_CHANGE_TERMS = ("החלפת מוסך", "החלפתי מוסך", "מוסך פרטי")
AS_IS_TERMS = ("as-is", "as is", "כמו שהוא", "ללא אחריות")
DEALER_NAME_TERMS = ("בע\"מ", "מגרש", "סוכנות", "מוטורס", "מוטור", "auto", "motors", "trade")

# --- thresholds -----------------------------------------------------------
ABSOLUTE_HIGH_KM = 120_000
PER_YEAR_HIGH_KM = 22_000
PER_YEAR_LOW_KM = 5_000
MAX_REASONABLE_HAND = 3


def _text(listing: Listing) -> str:
    return (listing.description or "").lower()


def _car_age(listing: Listing) -> int:
    return max(date.today().year - listing.year, 0)


def check_seller_type(listing: Listing) -> list[VettingFlag]:
    name = (listing.seller_name or "").lower()
    looks_like_dealer = listing.seller_type is SellerType.DEALER or any(
        t in name for t in DEALER_NAME_TERMS
    )
    if looks_like_dealer:
        return [
            VettingFlag(
                code="dealer",
                severity=Severity.WARNING,
                message="המוכר הוא סוחר/מגרש. לפי השיטה — עדיף אדם פרטי, אצל סוחרים יש הרבה קומבינות.",
            )
        ]
    return []


def check_hand(listing: Listing) -> list[VettingFlag]:
    if listing.hand > MAX_REASONABLE_HAND:
        return [
            VettingFlag(
                code="too_many_hands",
                severity=Severity.WARNING,
                message=f"יד {listing.hand} — מעבר ליד 3. ככל שיש יותר בעלים, קשה יותר לעקוב אחרי ההיסטוריה.",
            )
        ]
    return []


def check_mileage(listing: Listing) -> list[VettingFlag]:
    flags: list[VettingFlag] = []
    age = _car_age(listing)
    if listing.mileage_km > ABSOLUTE_HIGH_KM:
        flags.append(
            VettingFlag(
                code="high_mileage",
                severity=Severity.WARNING,
                message=f"קילומטראז' גבוה ({listing.mileage_km:,} ק\"מ) — חשוב לוודא היסטוריית טיפולים מסודרת.",
            )
        )
    if age >= 1:
        per_year = listing.mileage_km / age
        if per_year > PER_YEAR_HIGH_KM:
            flags.append(
                VettingFlag(
                    code="heavy_use",
                    severity=Severity.WARNING,
                    message=f"שימוש כבד — בערך {per_year:,.0f} ק\"מ בשנה.",
                )
            )
        elif age >= 3 and per_year < PER_YEAR_LOW_KM:
            flags.append(
                VettingFlag(
                    code="suspiciously_low_mileage",
                    severity=Severity.INFO,
                    message=f"קילומטראז' נמוך מאוד ליחס לשנתון (~{per_year:,.0f} ק\"מ בשנה) — כדאי לאמת שלא טופל מד הק\"מ.",
                )
            )
    return flags


def check_accident_history(listing: Listing) -> list[VettingFlag]:
    text = _text(listing)
    flags: list[VettingFlag] = []
    if any(t in text for t in TOTAL_LOSS_TERMS):
        flags.append(
            VettingFlag(
                code="total_loss",
                severity=Severity.CRITICAL,
                message="הרכב עבר אובדן להלכה/גמור — לפי השיטה לא מתקרבים. הנזק היה מעל 50% משווי הרכב.",
            )
        )
        return flags  # nothing else about accidents matters once it's a total loss

    claims_clean = any(t in text for t in NO_ACCIDENT_TERMS)
    mentions_accident = any(t in text for t in ACCIDENT_TERMS)
    if claims_clean:
        flags.append(
            VettingFlag(
                code="claims_no_accidents",
                severity=Severity.INFO,
                message="המוכר טוען שאין תאונות — עדיין חובה להוציא דו\"ח סליקה כדי לאמת.",
            )
        )
    elif mentions_accident:
        flags.append(
            VettingFlag(
                code="accident_mentioned",
                severity=Severity.WARNING,
                message="מוזכרת תאונה/נזק במודעה — ברר סוג ושווי התאונה, מתי קרתה ואצל איזה בעלים.",
            )
        )
    if any(t in text for t in REPAIR_TERMS):
        flags.append(
            VettingFlag(
                code="repaired",
                severity=Severity.WARNING,
                message="מוזכר שיפוץ/תיקון — ברר מה תוקן, האם נפתחו כריות אוויר ובאיזה מוסך.",
            )
        )
    return flags


def check_service_history(listing: Listing) -> list[VettingFlag]:
    if any(t in _text(listing) for t in GARAGE_CHANGE_TERMS):
        return [
            VettingFlag(
                code="garage_change",
                severity=Severity.INFO,
                message="היה מעבר בין מוסכים — היסטוריית הטיפולים עלולה להיות מפוצלת. בקש את כל החשבוניות.",
            )
        ]
    return []


def check_as_is(listing: Listing) -> list[VettingFlag]:
    if any(t in _text(listing) for t in AS_IS_TERMS):
        return [
            VettingFlag(
                code="sold_as_is",
                severity=Severity.WARNING,
                message="נמכר 'כמו שהוא' / ללא אחריות — חובה בדיקה יסודית לפני קנייה.",
            )
        ]
    return []


def check_plate_available(listing: Listing) -> list[VettingFlag]:
    if not listing.plate:
        return [
            VettingFlag(
                code="no_plate",
                severity=Severity.INFO,
                message="מספר רישוי לא מופיע במודעה — צריך לבקש אותו מהמוכר כדי להוציא דו\"ח סליקה ודו\"ח רישיון.",
            )
        ]
    return []


# Order matters only for readability of the resulting flag list.
RULES = (
    check_seller_type,
    check_hand,
    check_mileage,
    check_accident_history,
    check_service_history,
    check_as_is,
    check_plate_available,
)


def run_all(listing: Listing) -> list[VettingFlag]:
    flags: list[VettingFlag] = []
    for rule in RULES:
        flags.extend(rule(listing))
    return flags
