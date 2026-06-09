"""
Approach 2: Get prematch odds via vlrggapi + OddsPapi.

Steps:
  1. Fetch match metadata (teams + datetime) from vlrggapi
  2. Query OddsPapi for upcoming/historical Valorant fixtures within a time window
  3. Fuzzy-match team names to find the corresponding fixture
  4. Return prematch odds from 350+ bookmakers

Setup:
  pip install requests rapidfuzz
  Get a free OddsPapi key at https://oddspapi.io

Usage:
    ODDSPAPI_KEY=your_key python oddspapi_odds.py <match_id>
"""

import os
import sys
from datetime import datetime, timezone, timedelta

import requests
from rapidfuzz import fuzz, process


VLRGGAPI_BASE = "https://vlrggapi.vercel.app"
ODDSPAPI_BASE = "https://api.oddspapi.io/v4"
VALORANT_SPORT_ID = 61

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/124.0.0.0 Safari/537.36"
    ),
}


# --- Step 1: Get match metadata from vlrggapi ---

def get_vlr_match(match_id: int) -> dict:
    url = f"{VLRGGAPI_BASE}/v2/match/details?match_id={match_id}"
    resp = requests.get(url, headers=HEADERS, timeout=10)
    resp.raise_for_status()
    return resp.json()


def extract_match_info(vlr_data: dict) -> dict:
    """Pull team names and match datetime out of vlrggapi response."""
    # vlrggapi v2 shape: {"data": {"teams": [...], "match": {...}}}
    data = vlr_data.get("data", vlr_data)

    teams_raw = data.get("teams", [])
    team_names = [t.get("name", t) if isinstance(t, dict) else t for t in teams_raw]

    # Try to get the match start time
    match_info = data.get("match", {})
    date_str = match_info.get("date") or data.get("date")
    dt = None
    if date_str:
        for fmt in ("%Y-%m-%dT%H:%M:%S%z", "%Y-%m-%d %H:%M:%S", "%Y-%m-%d"):
            try:
                dt = datetime.strptime(date_str, fmt)
                if dt.tzinfo is None:
                    dt = dt.replace(tzinfo=timezone.utc)
                break
            except ValueError:
                continue

    return {"teams": team_names, "datetime": dt, "raw": data}


# --- Step 2: Query OddsPapi ---

def get_valorant_fixtures(api_key: str, from_dt: datetime, to_dt: datetime) -> list:
    """Fetch Valorant fixtures from OddsPapi within a time window."""
    params = {
        "sportId": VALORANT_SPORT_ID,
        "apiKey": api_key,
        "from": from_dt.strftime("%Y-%m-%d"),
        "to": to_dt.strftime("%Y-%m-%d"),
    }
    resp = requests.get(f"{ODDSPAPI_BASE}/fixtures", params=params, timeout=10)
    resp.raise_for_status()
    return resp.json().get("data", resp.json())


def get_historical_odds(api_key: str, fixture_id: str) -> list:
    params = {
        "fixtureId": fixture_id,
        "apiKey": api_key,
    }
    resp = requests.get(f"{ODDSPAPI_BASE}/historical-odds", params=params, timeout=10)
    resp.raise_for_status()
    return resp.json().get("data", resp.json())


# --- Step 3: Fuzzy-match teams ---

def match_fixture(fixtures: list, team_names: list, match_dt: datetime) -> dict | None:
    """
    Find the OddsPapi fixture that best matches our VLR team names and datetime.
    Scores both teams and picks the fixture with the highest combined fuzzy score.
    """
    if not team_names or len(team_names) < 2:
        return None

    best_fixture = None
    best_score = 0

    for fixture in fixtures:
        # OddsPapi fixture shape may vary; try common key names
        f_teams = fixture.get("participants") or fixture.get("teams") or []
        f_names = [
            t.get("name", t) if isinstance(t, dict) else t for t in f_teams
        ]
        if len(f_names) < 2:
            continue

        # Score each pairing direction and take the best
        score_a = (
            fuzz.token_sort_ratio(team_names[0], f_names[0])
            + fuzz.token_sort_ratio(team_names[1], f_names[1])
        )
        score_b = (
            fuzz.token_sort_ratio(team_names[0], f_names[1])
            + fuzz.token_sort_ratio(team_names[1], f_names[0])
        )
        score = max(score_a, score_b)

        # Penalise if the fixture date is far from our match datetime
        if match_dt:
            f_date_str = fixture.get("date") or fixture.get("startDate")
            if f_date_str:
                try:
                    f_dt = datetime.fromisoformat(f_date_str)
                    if f_dt.tzinfo is None:
                        f_dt = f_dt.replace(tzinfo=timezone.utc)
                    diff_hours = abs((f_dt - match_dt).total_seconds()) / 3600
                    if diff_hours > 48:
                        score -= 30  # strong penalty for far-off dates
                except ValueError:
                    pass

        if score > best_score:
            best_score = score
            best_fixture = fixture

    # Require at least a reasonable match confidence
    if best_score < 120:
        return None
    return best_fixture


# --- Main ---

def main(match_id: int, api_key: str):
    print(f"[1/4] Fetching VLR match metadata for match ID {match_id}...")
    vlr_data = get_vlr_match(match_id)
    info = extract_match_info(vlr_data)
    teams = info["teams"]
    match_dt = info["datetime"]

    if not teams:
        print("Could not parse team names from vlrggapi response.")
        print("Raw response:", vlr_data)
        return

    print(f"       Teams : {' vs '.join(teams)}")
    print(f"       Date  : {match_dt}\n")

    # Search a ±3-day window around the match date (or today if unknown)
    centre = match_dt or datetime.now(timezone.utc)
    from_dt = centre - timedelta(days=3)
    to_dt = centre + timedelta(days=3)

    print(f"[2/4] Querying OddsPapi for Valorant fixtures ({from_dt.date()} → {to_dt.date()})...")
    fixtures = get_valorant_fixtures(api_key, from_dt, to_dt)
    print(f"       Found {len(fixtures)} fixture(s)\n")

    print("[3/4] Fuzzy-matching team names...")
    fixture = match_fixture(fixtures, teams, match_dt)

    if not fixture:
        print("Could not find a matching fixture in OddsPapi.")
        print("Try expanding the date window or check team name spellings.")
        return

    fixture_id = fixture.get("id") or fixture.get("fixtureId")
    f_teams = fixture.get("participants") or fixture.get("teams") or []
    f_names = [t.get("name", t) if isinstance(t, dict) else t for t in f_teams]
    print(f"       Matched: {' vs '.join(f_names)} (fixture ID: {fixture_id})\n")

    print("[4/4] Fetching prematch odds...")
    odds_data = get_historical_odds(api_key, fixture_id)

    if not odds_data:
        print("No historical odds found for this fixture.")
        return

    # odds_data is a list of {bookmaker, markets: [{name, outcomes: [{name, price}]}]}
    print(f"\n{'Bookmaker':<25} {f_names[0]:<18} {f_names[1]:<18}")
    print("-" * 61)

    for entry in odds_data:
        bm = entry.get("bookmaker") or entry.get("name", "Unknown")
        markets = entry.get("markets") or entry.get("odds") or []
        for market in markets:
            if market.get("name") in ("h2h", "match_winner", "moneyline", "1x2"):
                outcomes = market.get("outcomes", [])
                prices = {o["name"]: o["price"] for o in outcomes if "name" in o and "price" in o}
                p1 = prices.get(f_names[0], prices.get(teams[0], "N/A"))
                p2 = prices.get(f_names[1], prices.get(teams[1], "N/A"))
                print(f"{bm:<25} {str(p1):<18} {str(p2):<18}")
                break


if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("Usage: ODDSPAPI_KEY=<key> python oddspapi_odds.py <match_id>")
        sys.exit(1)

    key = os.environ.get("ODDSPAPI_KEY")
    if not key:
        print("Error: set ODDSPAPI_KEY environment variable.")
        print("Get a free key at https://oddspapi.io")
        sys.exit(1)

    main(int(sys.argv[1]), key)
