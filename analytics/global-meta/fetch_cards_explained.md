# How `fetch_cards.py` works

A line-by-line guide to the card download script, written to help you learn Python and to show exactly what the script does before you run it.

## What it does, in short

- Downloads every Disney Lorcana card from the free [Lorcast API](https://lorcast.com) (about 25 read-only requests, roughly 10–20 seconds).
- Saves two files in `analytics/global-meta/data/`:
  - `cards_lorcast.json`: the raw data, exactly as Lorcast sent it.
  - `cards.csv`: one row per card, ready for Tableau or Excel.
- Uses only tools built into Python. Nothing is installed.
- Never deletes or changes your other files, runs in the background or asks for passwords. The only file it ever replaces is its own `cards.csv` (and `cards_lorcast.json`) from a previous run.

## How to run it

Open Terminal (⌘ + Space, type "Terminal"), paste this line and press Return:

```bash
cd ~/Documents/Claude/Projects/lorcana-tournament && python3 analytics/global-meta/fetch_cards.py
```

`cd` moves into your project folder. `&&` means "if that worked, run the next part."

You should see `Found … sets`, one line per set, then `Done: saved … cards`.

If you see a `CERTIFICATE_VERIFY_FAILED` error, open **Applications → Python 3.x**, double-click **Install Certificates.command**, and run the line again.

Re-run it after each new set release to refresh the card data.

---

## Line-by-line breakdown

### Lines 1–8: the docstring

```python
"""Download every Disney Lorcana card from the free Lorcast API.
...
"""
```

Text between triple quotes at the top of a file is a description for humans. Python skips it.

### Lines 9–13: imports

```python
import csv
import json
import time
import urllib.request
from pathlib import Path
```

Python keeps most features in **modules** that you load by name. All five come with Python:

| Module | What it's used for here |
|---|---|
| `csv` | Writing spreadsheet-style files that Tableau and Excel can open |
| `json` | Reading and writing JSON, the text format Lorcast sends data in |
| `time` | Pausing between requests |
| `urllib.request` | Downloading web addresses (the only part that touches the internet) |
| `pathlib.Path` | Handling folder and file paths |

### Lines 15–16: constants

```python
API = "https://api.lorcast.com/v0"
OUT_DIR = Path(__file__).parent / "data"
```

- `API` is the base web address for every request. ALL-CAPS names are a Python convention for settings that don't change.
- `__file__` means "this script's own location", `.parent` means "the folder it's in", and `/ "data"` adds a subfolder name. The files always land in `analytics/global-meta/data/`, wherever you run the script from.

### Lines 19–23: the `get_json` function

```python
def get_json(url):
    """Download one URL and turn the JSON reply into Python data."""
    request = urllib.request.Request(url, headers={"User-Agent": "lorcana-meta-project (personal use)"})
    with urllib.request.urlopen(request, timeout=30) as response:
        return json.load(response)
```

`def` creates a **function**: a reusable set of steps you can call by name.

- Line 21 builds the request and attaches a label (`User-Agent`) saying who is asking. It's polite, and some sites reject requests without one.
- Line 22 opens the connection. `timeout=30` gives up after 30 seconds instead of hanging. `with ... as response:` closes the connection automatically when finished.
- Line 23 converts the JSON text into Python **lists** and **dictionaries**, and `return` hands the result back to whoever called the function.

### Lines 26–28: the `join` function

```python
def join(values):
    return "+".join(values) if values else ""
```

Some card fields are lists, such as `['Hero', 'Princess']`. A spreadsheet cell holds one value, so this joins them into `Hero+Princess`. The `if values else ""` part returns an empty cell when there's no list, so missing data doesn't crash the script.

### Line 31: `def main():`

The main sequence of steps, wrapped in one function.

### Line 32: create the output folder

```python
OUT_DIR.mkdir(parents=True, exist_ok=True)
```

Makes the `data` folder. `parents=True` also creates any missing folders above it. `exist_ok=True` means "if it's already there, that's fine." It creates folders and never deletes anything.

### Lines 33–34: download the list of sets

```python
sets = get_json(f"{API}/sets")["results"]
print(f"Found {len(sets)} sets")
```

Asks Lorcast for every set (The First Chapter, Rise of the Floodborn, …) and keeps the `"results"` part of the reply.

`f"..."` is an **f-string**: anything inside `{curly braces}` is filled in, so this prints something like `Found 26 sets`. `len()` counts the items in a list.

### Lines 36–43: the loop

```python
cards = []
for s in sets:
    set_cards = get_json(f"{API}/sets/{s['id']}/cards")
    if isinstance(set_cards, dict):
        set_cards = set_cards["results"]
    print(f"  {s['code']:>8}  {s['name']}: {len(set_cards)} cards")
    cards.extend(set_cards)
    time.sleep(0.2)
```

- `cards = []` starts an empty list to collect everything.
- `for s in sets:` repeats the indented lines once per set. `s` holds the current set each time round. **Indentation matters in Python**: it's how Python knows which lines belong inside the loop.
- `s['id']` reads the `id` value from the set's dictionary.
- The `isinstance` check is a safety net: if the reply comes back wrapped as `{"results": [...]}`, it unwraps it.
- `:>8` right-aligns the set code in 8 characters so the printed columns line up.
- `cards.extend(...)` adds this set's cards to the big list.
- `time.sleep(0.2)` pauses for 0.2 seconds, so the script doesn't overload Lorcast's free service.

### Line 45: save the raw data

```python
(OUT_DIR / "cards_lorcast.json").write_text(json.dumps(cards, indent=1), encoding="utf-8")
```

Writes everything exactly as received to `cards_lorcast.json`, as a backup. `json.dumps` turns Python data back into JSON text, and `indent=1` makes it readable for humans.

### Lines 47–50: column names

The header row for the spreadsheet: a list of 23 column names, in order.

### Lines 51–53: open the CSV file

```python
with open(OUT_DIR / "cards.csv", "w", newline="", encoding="utf-8") as f:
    writer = csv.writer(f)
    writer.writerow(columns)
```

- `"w"` opens the file for **writing**. If a `cards.csv` from an earlier run is in that `data` folder, it's replaced with the fresh one.
- `newline=""` prevents blank lines between rows, and `encoding="utf-8"` keeps accented characters from turning into garbled text.
- `writer.writerow(columns)` writes the header row.

### Lines 54–65: one row per card

```python
for c in cards:
    full_name = f"{c['name']} - {c['version']}" if c.get("version") else c["name"]
    legal = c.get("legalities") or {}
    writer.writerow([...])
```

- Line 55 builds the full name the way decklists write it, `Ariel - Spectacular Singer`. Cards without a version (like `Brawl`) keep just the name. This is a **conditional expression**: `A if condition else B`.
- Line 56 gets Core and Infinity legality, or an empty dictionary `{}` if it's missing.
- **`c["name"]` vs `c.get("strength")`**: square brackets mean "this value must exist" (the script stops with an error if it doesn't). `.get()` means "use it if it's there, otherwise give me nothing." Actions and items have no strength, so `.get()` keeps them from crashing the script.
- Line 64 replaces line breaks in the card text with spaces, so each card stays on one spreadsheet row.

### Line 67: final message

Prints the total card count and where the files were saved.

### Lines 70–71: the entry point

```python
if __name__ == "__main__":
    main()
```

A common Python pattern. It means "run `main()` only when this file is run directly." If another script loads this file later to reuse `get_json`, nothing downloads by accident.

---

## The columns in `cards.csv`

| Column | Meaning |
|---|---|
| `card_id` | Lorcast's unique ID for the card |
| `name`, `version`, `full_name` | e.g. `Ariel`, `Spectacular Singer`, `Ariel - Spectacular Singer` |
| `ink`, `inks` | The card's ink; `inks` lists both inks for dual-ink cards |
| `types` | Character, Action, Song, Item, Location (joined with `+`) |
| `cost` | Ink cost to play |
| `inkwell` | `True` if the card can be put in the inkwell |
| `classifications` | e.g. `Storyborn+Hero+Princess` |
| `keywords` | e.g. `Singer`, `Evasive`, `Shift` |
| `strength`, `willpower`, `lore`, `move_cost` | Character and location stats (blank for other cards) |
| `rarity` | Common through Enchanted |
| `set_code`, `set_name` | The printing Lorcast lists for the card |
| `collector_number`, `released_at` | Card number and release date |
| `core_legal`, `infinity_legal` | Current legality in each format |
| `text` | The card's rules text |
