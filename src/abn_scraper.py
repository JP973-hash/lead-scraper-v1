"""ABN Lookup scraper — find Australian tech/software companies."""

import csv
import logging
import os
import re
import time
from dataclasses import dataclass, field, asdict
from datetime import datetime
from typing import Optional

import requests
from bs4 import BeautifulSoup

# --- Logging ---
os.makedirs("logs", exist_ok=True)
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    handlers=[
        logging.FileHandler(f"logs/abn_scraper_{datetime.now():%Y%m%d_%H%M%S}.log"),
        logging.StreamHandler(),
    ],
)
log = logging.getLogger(__name__)

# --- Config ---
BASE_URL = "https://abr.business.gov.au"
SEARCH_URL = f"{BASE_URL}/Search/ResultsActive"
DETAIL_URL = f"{BASE_URL}/ABN/View"
HEADERS = {
    "User-Agent": "Mozilla/5.0 (compatible; lead-scraper-v1/0.1; research)",
    "Accept": "text/html",
}

# Search terms to find tech/software/IT companies
SEARCH_TERMS: list[str] = [
    "software development",
    "software solutions",
    "software engineering",
    "IT services",
    "IT solutions",
    "technology solutions",
    "cloud computing",
    "data analytics",
    "cybersecurity",
    "artificial intelligence",
    "machine learning",
    "SaaS",
    "web development",
    "app development",
    "digital technology",
]

# Polite delay between requests (seconds)
REQUEST_DELAY = 1.5


@dataclass
class Company:
    abn: str
    name: str
    name_type: str  # Entity Name, Business Name, Trading Name
    state: str
    postcode: str
    status: str = "Active"
    entity_type: str = ""
    location: str = ""
    acn: str = ""
    gst_registered: str = ""
    search_term: str = ""


def search_abn(term: str) -> list[Company]:
    """Search ABN Lookup for a given term, return list of companies."""
    params = {"SearchText": term, "SearchType": "OrgName"}
    log.info("Searching ABN Lookup: '%s'", term)

    try:
        resp = requests.get(SEARCH_URL, params=params, headers=HEADERS, timeout=30)
        resp.raise_for_status()
    except requests.RequestException as e:
        log.error("Search failed for '%s': %s", term, e)
        return []

    soup = BeautifulSoup(resp.text, "html.parser")
    companies: list[Company] = []

    # Find rows containing ABN links — structure: 4 cells per row
    # [0] ABN + status  [1] Company name  [2] Name type  [3] Postcode + State
    abn_links = soup.find_all("a", href=re.compile(r"/ABN/View\?abn=\d+"))
    if not abn_links:
        log.warning("No results found for '%s'", term)
        return []

    for link in abn_links:
        row = link.find_parent("tr")
        if not row:
            continue
        cells = row.find_all("td")
        if len(cells) < 4:
            continue

        abn = link.get_text(strip=True)
        name = cells[1].get_text(strip=True)
        name_type = cells[2].get_text(strip=True)
        location = cells[3].get_text(strip=True)

        # Parse state and postcode from location (e.g., "4500         QLD")
        loc_match = re.match(r"(\d{4})\s+(\w+)", location)
        postcode = loc_match.group(1) if loc_match else ""
        state = loc_match.group(2) if loc_match else location

        companies.append(
            Company(
                abn=abn,
                name=name,
                name_type=name_type,
                state=state,
                postcode=postcode,
                search_term=term,
            )
        )

    log.info("Found %d companies for '%s'", len(companies), term)
    return companies


def fetch_company_detail(abn: str) -> dict:
    """Fetch additional details for a single ABN (optional enrichment)."""
    abn_clean = abn.replace(" ", "")
    url = f"{DETAIL_URL}?abn={abn_clean}"

    try:
        resp = requests.get(url, headers=HEADERS, timeout=30)
        resp.raise_for_status()
    except requests.RequestException as e:
        log.error("Detail fetch failed for ABN %s: %s", abn, e)
        return {}

    soup = BeautifulSoup(resp.text, "html.parser")
    details: dict = {}

    # Extract key-value pairs from the detail page
    for row in soup.select("table tr"):
        cells = row.find_all("td")
        if len(cells) >= 2:
            key = cells[0].get_text(strip=True).rstrip(":")
            val = cells[1].get_text(strip=True)
            if key and val:
                details[key] = val

    return details


def deduplicate(companies: list[Company]) -> list[Company]:
    """Remove duplicate companies by ABN."""
    seen: set[str] = set()
    unique: list[Company] = []
    for c in companies:
        abn_key = c.abn.replace(" ", "")
        if abn_key not in seen:
            seen.add(abn_key)
            unique.append(c)
    return unique


def save_to_csv(companies: list[Company], filepath: str) -> None:
    """Save companies to CSV."""
    os.makedirs(os.path.dirname(filepath), exist_ok=True)

    fieldnames = [
        "abn", "name", "name_type", "state", "postcode",
        "status", "entity_type", "location", "acn",
        "gst_registered", "search_term",
    ]

    with open(filepath, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        for company in companies:
            writer.writerow(asdict(company))

    log.info("Saved %d companies to %s", len(companies), filepath)


def main(target_count: int = 200) -> None:
    """Run the ABN scraper."""
    log.info("Starting ABN scraper — target: %d companies", target_count)

    all_companies: list[Company] = []

    for term in SEARCH_TERMS:
        results = search_abn(term)
        all_companies.extend(results)

        # Deduplicate as we go
        unique = deduplicate(all_companies)
        log.info(
            "Progress: %d unique companies (from %d total)",
            len(unique), len(all_companies),
        )

        if len(unique) >= target_count:
            log.info("Reached target of %d companies", target_count)
            all_companies = unique
            break

        # Be polite
        time.sleep(REQUEST_DELAY)

    # Final dedup
    all_companies = deduplicate(all_companies)

    # Save
    output_path = "data/abn_companies.csv"
    save_to_csv(all_companies, output_path)

    log.info(
        "Done! %d unique Australian tech companies saved to %s",
        len(all_companies), output_path,
    )


if __name__ == "__main__":
    main()
