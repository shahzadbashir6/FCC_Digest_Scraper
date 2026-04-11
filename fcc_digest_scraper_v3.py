"""
fcc_digest_scraper_v3.py

Fetches the FCC Daily Digest page for a given date using Playwright (headless
Chromium), saves the HTML locally, and extracts all .txt file URLs.

Usage:
    py fcc_digest_scraper_v3.py                              # defaults to 2026/04/07
    py fcc_digest_scraper_v3.py 2026/04/07                   # specific date
    py fcc_digest_scraper_v3.py --local 07.htm               # parse a local HTML file
"""

import argparse
import json
import sys
import time
from pathlib import Path

from bs4 import BeautifulSoup


BASE_URL = "https://www.fcc.gov/edocs/daily-digest/"
MAX_RETRIES = 3


def fetch_page(date_path: str) -> str:
    """Fetch the daily digest page using Playwright headless Chromium."""
    from playwright.sync_api import sync_playwright

    url = BASE_URL + date_path
    print(f"Fetching {url} ...")

    with sync_playwright() as p:
        browser = p.chromium.launch(
            headless=True,
            args=[
                "--disable-http2",           # force HTTP/1.1
                "--disable-blink-features=AutomationControlled",
            ],
        )
        context = browser.new_context(
            user_agent=(
                "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                "AppleWebKit/537.36 (KHTML, like Gecko) "
                "Chrome/124.0.0.0 Safari/537.36"
            ),
            java_script_enabled=True,
        )
        page = context.new_page()

        html = None
        for attempt in range(1, MAX_RETRIES + 1):
            try:
                print(f"  Attempt {attempt}/{MAX_RETRIES} ...")
                page.goto(url, wait_until="domcontentloaded", timeout=60000)
                # Give Cloudflare challenge time to resolve
                page.wait_for_timeout(5000)
                html = page.content()
                break
            except Exception as e:
                print(f"  Attempt {attempt} failed: {e}")
                if attempt < MAX_RETRIES:
                    wait = attempt * 5
                    print(f"  Retrying in {wait}s ...")
                    time.sleep(wait)

        browser.close()

    if html is None:
        print("Error: all fetch attempts failed.", file=sys.stderr)
        sys.exit(1)

    print("Page fetched successfully.")
    return html


def extract_txt_urls(html: str) -> list[str]:
    """Parse HTML and return a deduplicated list of .txt file URLs."""
    soup = BeautifulSoup(html, "html.parser")
    seen = set()
    urls = []
    for a in soup.find_all("a", href=True):
        href = a["href"]
        if href.lower().endswith(".txt"):
            if href not in seen:
                seen.add(href)
                urls.append(href)
    return urls


def main():
    parser = argparse.ArgumentParser(description="FCC Daily Digest .txt scraper (v3 - Playwright)")
    parser.add_argument("date", nargs="?", default="2026/04/07",
                        help="Date path, e.g. 2026/04/07")
    parser.add_argument("--local", metavar="FILE",
                        help="Parse a local HTML file instead of fetching")
    parser.add_argument("--output", default="txt_files.json",
                        help="Output JSON file (default: txt_files.json)")
    args = parser.parse_args()

    # --- Get the HTML ---
    if args.local:
        local_path = Path(args.local)
        if not local_path.exists():
            print(f"Error: file not found: {local_path}", file=sys.stderr)
            sys.exit(1)
        print(f"Reading local file: {local_path}")
        html = local_path.read_text(encoding="utf-8", errors="replace")
    else:
        html = fetch_page(args.date)
        # Save HTML locally
        safe_name = f"daily_digest_{args.date.replace('/', '-')}.html"
        Path(safe_name).write_text(html, encoding="utf-8")
        print(f"Saved HTML to {safe_name}")

    # --- Extract .txt URLs ---
    txt_urls = extract_txt_urls(html)

    # --- Output ---
    print(f"\nFound {len(txt_urls)} .txt file(s):\n")
    for i, url in enumerate(txt_urls, 1):
        print(f"  {i:2d}. {url}")

    Path(args.output).write_text(json.dumps(txt_urls, indent=2), encoding="utf-8")
    print(f"\nSaved list to {args.output}")


if __name__ == "__main__":
    main()
