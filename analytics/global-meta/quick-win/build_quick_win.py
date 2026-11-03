"""Build the three small CSVs behind the "Lorcana Challenge Meta – Top Cards" dashboard.

Reads (made by build_dataset.py):
  data/tableau/decks.csv        one row per decklist
  data/tableau/deck_cards.csv   one row per card in each decklist
  data/tableau/cards.csv        card details, including ink and franchise

Writes, next to this script:
  top_cards.csv        the 20 cards in the most decklists, plus any tied with #20
  top_franchises.csv   the 15 franchises with the most copies played
  franchise_cards.csv  every card played from those 15 franchises

Run after build_dataset.py:  python3 quick-win/build_quick_win.py
Then open the workbook in Tableau and choose Data → Refresh.
"""
import csv
from collections import Counter, defaultdict
from pathlib import Path

HERE = Path(__file__).parent
TABLEAU = HERE.parent / "data" / "tableau"

TOP_CARDS = 20
TOP_FRANCHISES = 15


def read(name):
    with open(TABLEAU / name, newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def write(name, rows, columns):
    with open(HERE / name, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=columns)
        w.writeheader()
        w.writerows(rows)
    print(f"  {name}: {len(rows)} rows")


def main():
    print("Building quick-win dashboard files...")
    total_decks = len(read("decks.csv"))
    cards = {c["full_name"]: c for c in read("cards.csv")}

    # Count decks and copies for every card that appears in a decklist
    decks_running, copies = Counter(), Counter()
    for r in read("deck_cards.csv"):
        decks_running[r["card_key"]] += 1
        copies[r["card_key"]] += int(r["copies"])
    total_copies = sum(copies.values())

    # Top cards: share of decklists that include the card.
    # Keeps every card tied with #20, so no card at the cutoff is dropped arbitrarily.
    ranked = sorted(decks_running, key=lambda k: (-decks_running[k], k))
    cutoff = decks_running[ranked[TOP_CARDS - 1]]
    ranked = [k for k in ranked if decks_running[k] >= cutoff]
    top_cards = [{"card": k, "ink": cards[k]["ink"], "card_type": cards[k]["primary_type"],
                  "franchise": cards[k]["franchise"], "decks_running": decks_running[k],
                  "total_decks": total_decks,
                  "play_rate": round(decks_running[k] / total_decks, 3),
                  "avg_copies": round(copies[k] / decks_running[k], 2)}
                 for k in ranked]
    write("top_cards.csv", top_cards, list(top_cards[0].keys()))

    # Top franchises: share of all card copies played (unmapped cards still count in the total)
    by_franchise = defaultdict(list)
    for k in copies:
        by_franchise[cards[k]["franchise"]].append(k)
    franchise_copies = {f: sum(copies[k] for k in ks) for f, ks in by_franchise.items() if f != "Unmapped"}
    top = sorted(franchise_copies, key=lambda f: (-franchise_copies[f], f))[:TOP_FRANCHISES]
    top_franchises = [{"franchise": f, "copies_played": franchise_copies[f],
                       "share_of_copies": round(franchise_copies[f] / total_copies, 3),
                       "different_cards": len(by_franchise[f])}
                      for f in top]
    write("top_franchises.csv", top_franchises, list(top_franchises[0].keys()))

    # Franchise cards: every card from the top franchises, most-played first
    franchise_cards = []
    for f in top:
        for k in sorted(by_franchise[f], key=lambda k: (-copies[k], k)):
            franchise_cards.append({"franchise": f, "card": k, "ink": cards[k]["ink"],
                                    "card_type": cards[k]["primary_type"],
                                    "copies_played": copies[k], "decks_running": decks_running[k]})
    write("franchise_cards.csv", franchise_cards, list(franchise_cards[0].keys()))
    print("Done.")


if __name__ == "__main__":
    main()
