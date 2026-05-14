# Cars-Agent 🚗

A used-car buying agent for the Israeli market. It **searches** listings, **vets**
each car against a buyer's playbook (the kind of advice a savvy friend gives you),
and helps you **make first contact** with the seller — in Hebrew.

It is *not* a payment or ownership-transfer tool. It finds cars and gets the
conversation started; the playbook points you to mygov for the actual transfer.

## The playbook it follows

Encoded from a real used-car buying guide:

- **Search**: target a specific model, owner "hand" 1–3, sane mileage, a price range.
  Prefer private sellers — dealers come with too many tricks.
- **Pull reports**: an updated vehicle license report + a דו״ח סליקה (clearing
  report, ~12₪) keyed by license plate — it reveals accident & insurance history.
- **Read accidents**: total loss (אובדן להלכה / אובדן גמור) → walk away. Regular
  accident → judge severity, dates, and which owner it happened under.
- **Service history**: ask for full maintenance records; watch for garage switches.
- **Pre-purchase inspection**: Computest, Standard track.
- **Contact etiquette**: open casually ("אחי מה המצב?"), *then* ask for the reports.

## Architecture

```
cars_agent/
  models.py            Listing, BuyerCriteria, VettingReport, DraftMessage (pydantic)
  config.py            env-driven settings
  sources/
    base.py            ListingSource ABC + shared filter logic
    mock.py            MockSource — reads data/sample_listings.json
    yad2.py            Yad2Source — internal JSON feed + Playwright fallback
    registry.py        RegistryClient — data.gov.il vehicle registry enrichment
  vetting/
    checklist.py       individual playbook rules
    engine.py          VettingEngine — verdict + flags + action items
  messaging/
    drafter.py         MessageDrafter — editable Hebrew messages (never auto-sent)
  agent/
    prompts.py         system prompt + the playbook text
    tools.py           tool schemas + dispatch (search / vet / draft / enrich)
    core.py            ConversationAgent — Claude tool-use loop
  web/
    app.py             FastAPI: /api/search /api/vet /api/draft /api/registry /api/chat
    static/            index.html + styles.css + app.js (the decision-flow UI)
data/sample_listings.json
tests/
```

Everything downstream depends on the `ListingSource` interface, never on Yad2
directly — so the mock source proves the whole system without fighting anti-bot.

## Setup

```bash
pip install -r requirements.txt
playwright install chromium   # only needed for the Yad2 fallback path
```

## Run the web app

```bash
uvicorn cars_agent.web.app:app --reload
# open http://127.0.0.1:8000/
```

The page walks the full decision flow: criteria → results → vetting (red flags) →
reports to pull → drafting the contact message. A chat panel talks to the Claude agent.

## Configuration

All optional, via environment variables:

| Variable | Default | Purpose |
|---|---|---|
| `CARS_AGENT_SOURCE` | `mock` | listing source — `mock` or `yad2` |
| `ANTHROPIC_API_KEY` | — | enables the conversational agent; without it the UI still does search/vet/draft |
| `CARS_AGENT_MODEL` | `claude-sonnet-4-6` | model for the agent |
| `CARS_AGENT_REGISTRY_RESOURCE_ID` | (vehicle registry) | data.gov.il CKAN resource id |

## Tests

```bash
pytest -q
```

Tests cover models, the mock source, the vetting rules, the web API, the agent
toolkit, message drafting, and Yad2/registry parsing. No test makes a live network
call — Yad2 and the registry are exercised through their pure parsing functions.

## Caveats

- **Yad2** has Datadome-style anti-bot protection and an undocumented JSON shape.
  `yad2.py` is best-effort scaffolding — verify its endpoint and field names against
  a live response (DevTools → Network → XHR) before depending on it, and respect
  Yad2's terms of service.
- **Registry enrichment** only works when a listing publishes a license plate, which
  many don't. The data.gov.il endpoint can rate-limit or 403; failures degrade quietly.
- The agent **drafts** messages — it never sends anything or moves money.
