"""FastAPI app: search / vet / draft / chat endpoints + the static SPA.

Run it:  uvicorn cars_agent.web.app:app --reload
Then open http://127.0.0.1:8000/
"""

from __future__ import annotations

from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from cars_agent.messaging import MessageDrafter
from cars_agent.models import BuyerCriteria, DraftMessage, Listing, MessageKind, VettingReport
from cars_agent.sources import get_source
from cars_agent.vetting import VettingEngine

STATIC_DIR = Path(__file__).resolve().parent / "static"

app = FastAPI(title="Cars-Agent", version="0.1.0")

_source = get_source()
_engine = VettingEngine()
_drafter = MessageDrafter()


class VetRequest(BaseModel):
    listing_id: str


class DraftRequest(BaseModel):
    listing_id: str
    kind: MessageKind = MessageKind.OPENING


class ChatRequest(BaseModel):
    messages: list[dict]


class ChatReply(BaseModel):
    reply: str
    available: bool = True


def _require_listing(listing_id: str) -> Listing:
    listing = _source.get(listing_id)
    if listing is None:
        raise HTTPException(status_code=404, detail=f"Listing {listing_id!r} not found")
    return listing


@app.get("/api/health")
def health() -> dict:
    return {"status": "ok", "source": _source.name}


@app.post("/api/search", response_model=list[Listing])
def search(criteria: BuyerCriteria, limit: int = 20) -> list[Listing]:
    return _source.search(criteria, limit=limit)


@app.get("/api/listing/{listing_id}", response_model=Listing)
def get_listing(listing_id: str) -> Listing:
    return _require_listing(listing_id)


@app.post("/api/vet", response_model=VettingReport)
def vet(req: VetRequest) -> VettingReport:
    return _engine.vet(_require_listing(req.listing_id))


@app.post("/api/draft", response_model=DraftMessage)
def draft(req: DraftRequest) -> DraftMessage:
    return _drafter.draft(_require_listing(req.listing_id), req.kind)


@app.get("/api/registry/{plate}")
def registry(plate: str) -> dict:
    """Enrich with official data.gov.il registry data. Degrades to found=false."""
    from cars_agent.sources.registry import RegistryClient

    return RegistryClient().enrich_by_plate(plate)


@app.post("/api/chat", response_model=ChatReply)
def chat(req: ChatRequest) -> ChatReply:
    """Conversational agent. Falls back gracefully when no ANTHROPIC_API_KEY is set."""
    try:
        from cars_agent.agent.core import ConversationAgent
    except Exception as exc:  # pragma: no cover - import-time safety net
        return ChatReply(reply=f"סוכן השיחה לא זמין: {exc}", available=False)

    agent = ConversationAgent(source=_source, engine=_engine, drafter=_drafter)
    if not agent.is_available():
        return ChatReply(
            reply="כדי להפעיל את סוכן השיחה צריך להגדיר ANTHROPIC_API_KEY. "
            "בינתיים אפשר להשתמש בחיפוש, בבדיקת הרכב ובניסוח ההודעות.",
            available=False,
        )
    return ChatReply(reply=agent.reply(req.messages), available=True)


# Static SPA / decision-flow mockup. Mounted last so /api/* wins.
app.mount("/", StaticFiles(directory=STATIC_DIR, html=True), name="static")
