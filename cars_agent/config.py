"""Runtime configuration. Values come from environment variables with sane defaults."""

import os
from pathlib import Path

PACKAGE_DIR = Path(__file__).resolve().parent
PROJECT_ROOT = PACKAGE_DIR.parent
DATA_DIR = PROJECT_ROOT / "data"
SAMPLE_LISTINGS_PATH = DATA_DIR / "sample_listings.json"

# Anthropic / Claude agent layer
ANTHROPIC_API_KEY = os.environ.get("ANTHROPIC_API_KEY", "")
AGENT_MODEL = os.environ.get("CARS_AGENT_MODEL", "claude-sonnet-4-6")
AGENT_MAX_TOKENS = int(os.environ.get("CARS_AGENT_MAX_TOKENS", "2048"))

# Which listing source to use by default: "mock" or "yad2"
LISTING_SOURCE = os.environ.get("CARS_AGENT_SOURCE", "mock")

# data.gov.il vehicle registry (CKAN datastore). Private + commercial vehicles dataset.
REGISTRY_BASE_URL = "https://data.gov.il/api/3/action/datastore_search"
REGISTRY_RESOURCE_ID = os.environ.get(
    "CARS_AGENT_REGISTRY_RESOURCE_ID", "053cea08-09bc-40ec-8f7a-156f0677aff3"
)

# Yad2 scraping
YAD2_BASE_URL = "https://www.yad2.co.il"
YAD2_TIMEOUT_SECONDS = float(os.environ.get("CARS_AGENT_YAD2_TIMEOUT", "20"))
YAD2_RATE_LIMIT_SECONDS = float(os.environ.get("CARS_AGENT_YAD2_RATE_LIMIT", "1.5"))

# A realistic browser header set, shared by the scraper and registry client.
BROWSER_HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
        "(KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36"
    ),
    "Accept": "application/json, text/plain, */*",
    "Accept-Language": "he-IL,he;q=0.9,en-US;q=0.8,en;q=0.7",
}
