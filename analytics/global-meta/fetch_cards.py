"""Download every Disney Lorcana card from the free Lorcast API.

Saves two files in analytics/global-meta/data/:
  cards_lorcast.json  the raw data, exactly as Lorcast sent it
  cards.csv           one row per card, ready for Tableau

Run from the project folder:  python3 analytics/global-meta/fetch_cards.py
"""
import csv
import json
import time
import urllib.request
from pathlib import Path

API = "https://api.lorcast.com/v0"
OUT_DIR = Path(__file__).parent / "data"


def get_json(url):
    """Download one URL and turn the JSON reply into Python data."""
    request = urllib.request.Request(url, headers={"User-Agent": "lorcana-meta-project (personal use)"})
    with urllib.request.urlopen(request, timeout=30) as response:
        return json.load(response)


def join(values):
    """Turn a list like ['Hero', 'Princess'] into 'Hero+Princess' (empty if missing)."""
    return "+".join(values) if values else ""


def main():
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    sets = get_json(f"{API}/sets")["results"]
    print(f"Found {len(sets)} sets")

    cards = []
    for s in sets:
        set_cards = get_json(f"{API}/sets/{s['id']}/cards")
        if isinstance(set_cards, dict):  # in case the reply is wrapped as {"results": [...]}
            set_cards = set_cards["results"]
        print(f"  {s['code']:>8}  {s['name']}: {len(set_cards)} cards")
        cards.extend(set_cards)
        time.sleep(0.2)  # be polite: pause between requests

    (OUT_DIR / "cards_lorcast.json").write_text(json.dumps(cards, indent=1), encoding="utf-8")

    columns = ["card_id", "name", "version", "full_name", "ink", "inks", "types", "cost",
               "inkwell", "classifications", "keywords", "strength", "willpower", "lore",
               "move_cost", "rarity", "set_code", "set_name", "collector_number",
               "released_at", "core_legal", "infinity_legal", "text"]
    with open(OUT_DIR / "cards.csv", "w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(columns)
        for c in cards:
            full_name = f"{c['name']} - {c['version']}" if c.get("version") else c["name"]
            legal = c.get("legalities") or {}
            writer.writerow([
                c["id"], c["name"], c.get("version") or "", full_name,
                c.get("ink") or "", join(c.get("inks")), join(c.get("type")), c.get("cost"),
                c.get("inkwell"), join(c.get("classifications")), join(c.get("keywords")),
                c.get("strength"), c.get("willpower"), c.get("lore"), c.get("move_cost"),
                c.get("rarity"), c["set"]["code"], c["set"]["name"], c.get("collector_number"),
                c.get("released_at"), legal.get("core"), legal.get("infinity"),
                (c.get("text") or "").replace("\n", " "),
            ])

    print(f"Done: saved {len(cards)} cards to {OUT_DIR}")


if __name__ == "__main__":
    main()
