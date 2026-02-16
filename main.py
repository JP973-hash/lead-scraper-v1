"""lead-scraper-v1 — Basic scraper template."""

import logging
import os
from datetime import datetime

import requests
from bs4 import BeautifulSoup
import pandas as pd

# --- Logging ---
os.makedirs("logs", exist_ok=True)
logging.basicConfig(
    level=logging.DEBUG,
    format="%(asctime)s [%(levelname)s] %(message)s",
    handlers=[
        logging.FileHandler(f"logs/scraper_{datetime.now():%Y%m%d_%H%M%S}.log"),
        logging.StreamHandler(),
    ],
)
log = logging.getLogger(__name__)

# --- Config ---
TARGET_URL = "https://example.com"  # TODO: set your target
HEADERS = {"User-Agent": "lead-scraper-v1/0.1"}


def fetch(url: str) -> BeautifulSoup | None:
    """Fetch a page and return parsed soup."""
    log.info("Fetching %s", url)
    try:
        resp = requests.get(url, headers=HEADERS, timeout=30)
        resp.raise_for_status()
        return BeautifulSoup(resp.text, "html.parser")
    except requests.RequestException as e:
        log.error("Request failed: %s", e)
        return None


def scrape(soup: BeautifulSoup) -> list[dict]:
    """Extract leads from parsed HTML. Customize this."""
    leads = []
    # TODO: implement your extraction logic
    # Example:
    # for item in soup.select(".lead-card"):
    #     leads.append({
    #         "name": item.select_one(".name").text.strip(),
    #         "email": item.select_one(".email").text.strip(),
    #         "company": item.select_one(".company").text.strip(),
    #     })
    return leads


def save(leads: list[dict], filename: str = None) -> str:
    """Save leads to CSV in outputs/."""
    os.makedirs("outputs", exist_ok=True)
    if not filename:
        filename = f"outputs/leads_{datetime.now():%Y%m%d_%H%M%S}.csv"
    df = pd.DataFrame(leads)
    df.to_csv(filename, index=False)
    log.info("Saved %d leads to %s", len(df), filename)
    return filename


def main():
    log.info("Starting lead-scraper-v1")
    soup = fetch(TARGET_URL)
    if not soup:
        log.error("Failed to fetch target. Exiting.")
        return

    leads = scrape(soup)
    if leads:
        save(leads)
    else:
        log.warning("No leads found.")

    log.info("Done.")


if __name__ == "__main__":
    main()
