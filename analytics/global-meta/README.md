# Global meta: Disney Lorcana Challenges

Data and scripts behind the **Lorcana Challenge Meta** dashboards: every Disney Lorcana Challenge with 500+ players since May 2024, their top-cut decks, and the cards in them.

## Folder layout
| Path | What it is |
|---|---|
| `fetch_cards.py` | Downloads every card from the Lorcast API → `data/cards.csv` ([explained](fetch_cards_explained.md)) |
| `build_dataset.py` | Combines cards, decklists and reference tables → `data/tableau/*.csv` |
| `data/raw/decklists/` | One text file per event, in decklist format |
| `data/raw/topcut_counts.csv` | Archetype counts per top cut (aggregates) |
| `data/raw/field_meta.csv` | Field share per ink pair, where published |
| `data/reference/` | Events, set release dates, archetype names, franchise lookup |
| `data/tableau/` | **What Tableau reads.** Rebuilt by `build_dataset.py`; don't edit by hand |
| `docs/dashboard_spec.md` | The six dashboards, step by step |
| `docs/data_dictionary.md` | Every column in `data/tableau/` |

## Refreshing
```bash
cd ~/Documents/Claude/Projects/lorcana-tournament/analytics/global-meta
python3 fetch_cards.py      # after a new set releases
python3 build_dataset.py    # after any data change
```
Then open Tableau and choose Data → Refresh.

## Adding a new Challenge
1. Add a row to `data/reference/events.csv`. Use `event_id` in the form `YYYY-MM-city`.
2. Save its decklists as `data/raw/decklists/<event_id>.txt`:
   ```
   # source: https://link-to-the-recap
   ## 1st | Player Name | Amber/Steel | Steelsong
   4 Card Name - Version
   2 Another Card
   ```
   The header line is placement | player | inks | archetype name. Copy card names as published, and the script matches spelling and dashes.
3. Add top-cut counts or field shares to the CSVs in `data/raw/` if the recap has them.
4. Run `python3 build_dataset.py` and read `data/tableau/_data_quality.txt` for any card it couldn't match.

## Sources
Official Disney Lorcana recaps (disneylorcana.com), Spell Mana top-8 articles, Lorcana Player and lorcana.gg event coverage, inkdecks.com (aggregate counts only), Mushu Report, and the Lorcast card API. Each row keeps its source URL.
