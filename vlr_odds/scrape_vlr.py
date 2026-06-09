"""
Approach 1: Scrape betting odds directly from a VLR.gg match page.

VLR embeds affiliate odds widgets from a few bookmakers (GG.bet, Thunderpick, etc.)
on each match page. This parses those out of the HTML.

Usage:
    python scrape_vlr.py <match_id>
    python scrape_vlr.py 424175
"""

import sys
import re
import requests
from bs4 import BeautifulSoup


HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/124.0.0.0 Safari/537.36"
    ),
    "Accept-Language": "en-US,en;q=0.9",
    "Referer": "https://www.vlr.gg/",
}


def get_match_page_url(match_id: int) -> str:
    """Resolve the full VLR match URL (VLR redirects /<id> to /<id>/<slug>)."""
    resp = requests.get(
        f"https://www.vlr.gg/{match_id}",
        headers=HEADERS,
        allow_redirects=True,
        timeout=10,
    )
    resp.raise_for_status()
    return resp.url, resp.text


def parse_odds(html: str) -> dict:
    """
    Parse odds from VLR match page HTML.

    VLR shows odds in a section with class 'match-bet-item' or similar.
    Each entry has a bookmaker name and decimal odds for each team.
    """
    soup = BeautifulSoup(html, "html.parser")

    # Extract team names from the match header
    teams = []
    for el in soup.select(".match-header-vs-team-name"):
        teams.append(el.get_text(strip=True))

    result = {
        "teams": teams,
        "odds": [],
    }

    # VLR odds section — inspect with DevTools if classes change
    # Known selectors as of 2025:
    #   .match-bet-item        — one bookmaker row
    #   .match-bet-item-odds   — the odds values within a row
    #   .match-bet-item-name   — bookmaker name
    for item in soup.select(".match-bet-item"):
        bookmaker = item.select_one(".match-bet-item-name")
        odds_els = item.select(".match-bet-item-odds")

        if not bookmaker or not odds_els:
            continue

        odds_values = [el.get_text(strip=True) for el in odds_els]
        result["odds"].append({
            "bookmaker": bookmaker.get_text(strip=True),
            "odds": dict(zip(teams, odds_values)) if len(odds_values) == len(teams) else odds_values,
        })

    return result


def main(match_id: int):
    print(f"Fetching VLR match page for match ID {match_id}...")
    url, html = get_match_page_url(match_id)
    print(f"URL: {url}\n")

    data = parse_odds(html)

    if not data["teams"]:
        print("Could not find team names — page structure may have changed.")
        return

    print(f"Match: {' vs '.join(data['teams'])}\n")

    if not data["odds"]:
        print("No odds found on this page.")
        print("VLR may not show odds for this match, or the widget was removed.")
    else:
        print(f"{'Bookmaker':<20} {data['teams'][0]:<12} {data['teams'][1]:<12}")
        print("-" * 44)
        for entry in data["odds"]:
            bm = entry["bookmaker"]
            o = entry["odds"]
            if isinstance(o, dict):
                t1 = o.get(data["teams"][0], "N/A")
                t2 = o.get(data["teams"][1], "N/A")
            else:
                t1, t2 = (o + ["N/A", "N/A"])[:2]
            print(f"{bm:<20} {t1:<12} {t2:<12}")


if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("Usage: python scrape_vlr.py <match_id>")
        sys.exit(1)
    main(int(sys.argv[1]))
