"""Build the Tableau-ready Lorcana meta dataset.

Reads:
  data/cards.csv                      every card printing (made by fetch_cards.py)
  data/raw/decklists/*.txt            decklists, one file per event
  data/raw/topcut_counts.csv          how many top-cut decks each archetype had
  data/raw/field_meta.csv             share of the whole field per ink pair
  data/reference/*.csv                events, set releases, archetype names, franchises

Writes data/tableau/*.csv (see docs/data_dictionary.md for every column).

Run from this folder:  python3 build_dataset.py
Uses only Python's standard library.
"""
import csv
import re
import unicodedata
from collections import Counter, defaultdict
from pathlib import Path

HERE = Path(__file__).parent
DATA = HERE / "data"
RAW = DATA / "raw"
REF = DATA / "reference"
OUT = DATA / "tableau"

INKS = ["Amber", "Amethyst", "Emerald", "Ruby", "Sapphire", "Steel"]
CUT_RANK = {"1st": 1, "2nd": 2, "3rd": 4, "4th": 4, "Top4": 4, "5th": 8, "6th": 8, "7th": 8,
            "8th": 8, "Top8": 8, "Top16": 16, "Top32": 32, "Top64": 64}
KEYWORDS = ["Bodyguard", "Boost", "Challenger", "Evasive", "Reckless", "Resist", "Rush",
            "Shift", "Sing Together", "Singer", "Support", "Vanish", "Ward"]


# ---------- small helpers ----------

def norm(text):
    """Lower-case, plain-ASCII version of a card name, so spellings match."""
    text = text.replace("–", "-").replace("—", "-").replace("’", "'").replace("‘", "'")
    text = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode()
    return re.sub(r"\s+", " ", text).strip().lower()


def ink_pair(text):
    """'Steel/Amber' -> 'Amber/Steel' (always alphabetical, so pairs group together)."""
    inks = [i.strip().capitalize() for i in re.split(r"[/,]", text or "") if i.strip()]
    inks = [i for i in inks if i in INKS]
    return "/".join(sorted(set(inks), key=INKS.index))


def read(path):
    with open(path, newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def write(name, rows, columns):
    OUT.mkdir(parents=True, exist_ok=True)
    with open(OUT / name, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=columns, extrasaction="ignore")
        w.writeheader()
        w.writerows(rows)
    print(f"  {name}: {len(rows)} rows")


def slug(text):
    return re.sub(r"[^a-z0-9]+", "-", norm(text)).strip("-")


def num(value):
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


# ---------- cards ----------

def load_cards():
    """One row per unique card (name + version), using its first main-set printing."""
    sets = {r["set_code"]: r for r in read(REF / "set_releases.csv")}
    best = {}
    for r in read(DATA / "cards.csv"):
        key = norm(r["full_name"])
        main = r["set_code"] in sets
        rank = (0 if main else 1, r["released_at"] or "9999")
        if key not in best or rank < best[key][0]:
            best[key] = (rank, r)
    cards = {}
    for key, (_, r) in best.items():
        types = r["types"].split("+") if r["types"] else []
        if "Song" in types:
            primary = "Song"
        elif types:
            primary = types[0]
        else:
            primary = "Unknown"
        # Dual-ink cards have no single ink; show both, e.g. "Amethyst/Sapphire"
        ink = r["ink"] or "/".join(sorted(set(r["inks"].split("+")) & set(INKS), key=INKS.index))
        cards[key] = dict(r, ink=ink, primary_type=primary,
                          first_set_code=r["set_code"], first_set_name=r["set_name"],
                          first_release=r["released_at"])
    return cards


def add_franchises(cards):
    by_char, by_card, by_full = {}, {}, {}
    for r in read(REF / "franchise_map.csv"):
        target = {"character_name": by_char, "card_name": by_card, "full_name": by_full}[r["match_on"]]
        target[norm(r["key"])] = r["franchise"]
    for c in cards.values():
        franchise = by_full.get(norm(c["full_name"]))
        if not franchise and c["primary_type"] == "Character":
            franchise = by_char.get(norm(c["name"]))
        if not franchise:
            franchise = by_card.get(norm(c["name"])) or by_char.get(norm(c["name"]))
        c["franchise"] = franchise or "Unmapped"


# ---------- decklists ----------

def load_decklists(cards):
    """Parse data/raw/decklists/*.txt. Header lines: '## placement | player | inks | archetype'."""
    decks, deck_cards, problems = [], [], []
    for path in sorted((RAW / "decklists").glob("*.txt")):
        event_id = path.stem
        source = ""
        deck = None
        for line in path.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if line.startswith("# source:"):
                source = line.split(":", 1)[1].strip()
            elif line.startswith("## "):
                parts = [p.strip() for p in line[3:].split("|")] + ["", "", "", ""]
                placement, player, inks, label = parts[:4]
                deck = {"deck_id": f"{event_id}--{slug(player)}", "event_id": event_id,
                        "placement": placement, "cut": CUT_RANK.get(placement, 99),
                        "player": player, "ink_pair": ink_pair(inks), "source_label": label,
                        "source": source}
                decks.append(deck)
            elif re.match(r"^\d+\s", line) and deck:
                qty, name = line.split(" ", 1)
                card = cards.get(norm(name))
                if not card:
                    problems.append(f"{event_id}: card not found: {name}")
                    continue
                deck_cards.append({"deck_id": deck["deck_id"], "event_id": event_id,
                                   "card_key": card["full_name"], "copies": int(qty)})
    return decks, deck_cards, problems


def archetype_lookup():
    table = {}
    for r in read(REF / "archetype_aliases.csv"):
        table[(ink_pair(r["ink_pair"]), r["source_label"].strip().lower())] = r["archetype"]
    return table


def canonical_archetype(pair, label, table):
    name = table.get((pair, (label or "").strip().lower()))
    if name:
        return f"{pair} {name}"
    if label:
        return f"{pair} {label}"
    return f"{pair} (unlabeled)" if pair else "Unknown"


# ---------- deck personality ----------

def deck_profile(deck_id, rows, cards):
    """Composition numbers for one deck, used to describe its personality."""
    total = sum(r["copies"] for r in rows)
    by_type, kw = Counter(), Counter()
    cost_sum = cheap = inkable = char_copies = lore_sum = 0
    franchises = Counter()
    for r in rows:
        c = cards[norm(r["card_key"])]
        n = r["copies"]
        by_type[c["primary_type"]] += n
        cost = num(c["cost"]) or 0
        cost_sum += cost * n
        cheap += n if cost <= 2 else 0
        inkable += n if c["inkwell"] == "True" else 0
        for k in (c["keywords"].split("+") if c["keywords"] else []):
            kw[k.strip().title() if k.strip().lower() != "sing together" else "Sing Together"] += n
        if c["primary_type"] == "Character":
            char_copies += n
            lore_sum += (num(c["lore"]) or 0) * n
        franchises[c["franchise"]] += n
    pct = lambda x: round(x / total, 3) if total else 0
    p = {"n_cards": total,
         "avg_cost": round(cost_sum / total, 2) if total else 0,
         "pct_cost_2_or_less": pct(cheap),
         "pct_inkable": pct(inkable),
         "pct_character": pct(by_type["Character"]),
         "pct_action": pct(by_type["Action"]),
         "pct_song": pct(by_type["Song"]),
         "pct_item": pct(by_type["Item"]),
         "pct_location": pct(by_type["Location"]),
         "avg_character_lore": round(lore_sum / char_copies, 2) if char_copies else 0,
         "top_franchise": next((f for f, _ in franchises.most_common() if f != "Unmapped"), "Unmapped")}
    for k in KEYWORDS:
        p["pct_kw_" + k.lower().replace(" ", "_")] = pct(kw[k])
    p["personality"] = personality(p)
    return p


def personality(p):
    """Rule-based personality label. Edit the thresholds here to change how decks are grouped."""
    spells = p["pct_action"] + p["pct_song"]          # share of the deck that isn't a permanent
    if p["pct_item"] >= 0.20:
        return "Item Engine"        # wins through items (Pawpsicle, Fishbone Quill, ...)
    if p["pct_location"] >= 0.10:
        return "Location"           # builds around locations
    if p["pct_song"] >= 0.20 and p["pct_kw_singer"] >= 0.10:
        return "Song Tempo"         # many songs plus Singer characters to play them free
    if p["avg_cost"] <= 2.9 and p["pct_character"] >= 0.80:
        return "Aggro"              # cheap characters, quest fast
    if spells >= 0.25 and p["avg_cost"] >= 3.4:
        return "Control"            # removal and card advantage, expensive top end
    if spells >= 0.25:
        return "Disruption"         # cheaper decks built on removal/discard spells
    return "Midrange"               # everything balanced in between


# ---------- main ----------

def main():
    print("Building Lorcana meta dataset...")
    cards = load_cards()
    add_franchises(cards)
    events = {r["event_id"]: r for r in read(REF / "events.csv")}
    sets = {r["set_code"]: r for r in read(REF / "set_releases.csv")}
    arch = archetype_lookup()

    decks, deck_cards, problems = load_decklists(cards)
    rows_by_deck = defaultdict(list)
    for r in deck_cards:
        rows_by_deck[r["deck_id"]].append(r)
    for d in decks:
        d["archetype"] = canonical_archetype(d["ink_pair"], d["source_label"], arch)
        d.update(deck_profile(d["deck_id"], rows_by_deck[d["deck_id"]], cards))
        d["is_top8"] = d["cut"] <= 8
        ev = events.get(d["event_id"])
        if not ev:
            problems.append(f"decklist file has no row in events.csv: {d['event_id']}")

    # Personality of an archetype = most common personality among its decklists.
    arch_personality = {}
    by_arch = defaultdict(Counter)
    for d in decks:
        by_arch[d["archetype"]][d["personality"]] += 1
    for a, c in by_arch.items():
        arch_personality[a] = c.most_common(1)[0][0]

    # Events
    event_rows = []
    ordered = sorted(events.values(), key=lambda e: e["start_date"])
    for i, e in enumerate(ordered, 1):
        s = sets.get(e["legal_through_set"], {})
        players = num(e["players"])
        n_lists = sum(1 for d in decks if d["event_id"] == e["event_id"])
        event_rows.append(dict(e, event_order=i, year=e["start_date"][:4],
                               legal_set_name=s.get("set_name", ""),
                               set_era=f"Set {e['legal_through_set']}: {s.get('set_name', '')}" if s else "",
                               is_large=bool(players and players >= 500) or "approximate" in e["players_note"] or "not" in e["players_note"],
                               decklists_collected=n_lists,
                               winner_ink_pair=ink_pair(e["winner_ink_pair"])))
    write("events.csv", event_rows, list(event_rows[0].keys()))

    # Decks
    deck_cols = ["deck_id", "event_id", "placement", "cut", "is_top8", "player", "ink_pair",
                 "archetype", "source_label", "personality", "n_cards", "avg_cost",
                 "pct_cost_2_or_less", "pct_inkable", "pct_character", "pct_action", "pct_song",
                 "pct_item", "pct_location", "avg_character_lore", "top_franchise"] + \
                ["pct_kw_" + k.lower().replace(" ", "_") for k in KEYWORDS] + ["source"]
    write("decks.csv", decks, deck_cols)

    # Deck inks (each deck once per ink, for ink popularity)
    deck_inks = [{"deck_id": d["deck_id"], "event_id": d["event_id"], "ink": ink, "is_top8": d["is_top8"]}
                 for d in decks for ink in d["ink_pair"].split("/") if ink]
    write("deck_inks.csv", deck_inks, ["deck_id", "event_id", "ink", "is_top8"])

    # Deck cards
    write("deck_cards.csv", deck_cards, ["deck_id", "event_id", "card_key", "copies"])

    # Cards (only ones that appear in a decklist get usage; all cards listed for comparisons)
    used = {norm(r["card_key"]) for r in deck_cards}
    card_cols = ["full_name", "name", "version", "ink", "inks", "types", "primary_type", "cost",
                 "inkwell", "classifications", "keywords", "strength", "willpower", "lore",
                 "move_cost", "rarity", "franchise", "first_set_code", "first_set_name",
                 "first_release", "core_legal", "infinity_legal", "seen_in_decklists", "text"]
    card_rows = []
    for key, c in sorted(cards.items()):
        card_rows.append(dict(c, seen_in_decklists=key in used))
    write("cards.csv", card_rows, card_cols)

    # Card keywords and classifications (one row per card per tag)
    kw_rows, cls_rows = [], []
    for c in card_rows:
        for k in filter(None, (c["keywords"] or "").split("+")):
            kw_rows.append({"full_name": c["full_name"], "keyword": k.strip().title() if k.strip().lower() != "sing together" else "Sing Together"})
        for k in filter(None, (c["classifications"] or "").split("+")):
            cls_rows.append({"full_name": c["full_name"], "classification": k.strip()})
    write("card_keywords.csv", kw_rows, ["full_name", "keyword"])
    write("card_classifications.csv", cls_rows, ["full_name", "classification"])

    # Card usage per event (pre-computed so Tableau doesn't need complex calculations)
    decks_per_event = Counter(d["event_id"] for d in decks)
    top8_per_event = Counter(d["event_id"] for d in decks if d["is_top8"])
    deck_top8 = {d["deck_id"]: d["is_top8"] for d in decks}
    usage = defaultdict(lambda: {"decks": 0, "top8_decks": 0, "copies": 0})
    for r in deck_cards:
        u = usage[(r["event_id"], r["card_key"])]
        u["decks"] += 1
        u["copies"] += r["copies"]
        u["top8_decks"] += 1 if deck_top8[r["deck_id"]] else 0
    usage_rows = []
    for (ev, card), u in sorted(usage.items()):
        c = cards[norm(card)]
        usage_rows.append({"event_id": ev, "full_name": card, "ink": c["ink"], "primary_type": c["primary_type"],
                           "franchise": c["franchise"], "decks_running": u["decks"],
                           "decks_in_sample": decks_per_event[ev],
                           "play_rate": round(u["decks"] / decks_per_event[ev], 3),
                           "avg_copies_when_played": round(u["copies"] / u["decks"], 2),
                           "total_copies": u["copies"],
                           "top8_decks_running": u["top8_decks"],
                           "top8_decks_in_sample": top8_per_event[ev]})
    write("card_usage_by_event.csv", usage_rows, list(usage_rows[0].keys()))

    # Top-cut counts and field meta, with the same archetype names
    topcut = []
    for r in read(RAW / "topcut_counts.csv"):
        pair = ink_pair(r["ink_pair"])
        a = canonical_archetype(pair, r["archetype"], arch)
        topcut.append(dict(r, ink_pair=pair, archetype=a,
                           personality=arch_personality.get(a, "Not enough decklists"),
                           share_of_cut=round(int(r["count"]) / int(r["decks_in_cut"]), 3)))
    write("topcut_counts.csv", topcut, ["event_id", "cut", "decks_in_cut", "ink_pair", "archetype",
                                        "personality", "count", "share_of_cut", "source"])

    field = []
    for r in read(RAW / "field_meta.csv"):
        field.append(dict(r, ink_pair=ink_pair(r["ink_pair"]),
                          field_share=num(r["field_share"]), conversion_rate=num(r["conversion_rate"])))
    write("field_meta.csv", field, ["event_id", "segment", "ink_pair", "archetype", "field_share",
                                    "conversion_rate", "source"])

    # Data-quality report
    unmapped = sorted({c["full_name"] for c in card_rows if c["seen_in_decklists"] and c["franchise"] == "Unmapped"})
    with open(OUT / "_data_quality.txt", "w", encoding="utf-8") as f:
        f.write("Problems found while building\n")
        f.writelines(p + "\n" for p in problems or ["none"])
        f.write("\nDecklist cards with no franchise yet (add them to data/reference/franchise_map.csv)\n")
        f.writelines(u + "\n" for u in unmapped)
        short = [d["deck_id"] for d in decks if d["n_cards"] < 60]
        f.write("\nDecks under 60 cards (check the source)\n")
        f.writelines(s + "\n" for s in short or ["none"])
    print(f"  _data_quality.txt: {len(problems)} problems, {len(unmapped)} unmapped decklist cards")
    print("Done.")


if __name__ == "__main__":
    main()
