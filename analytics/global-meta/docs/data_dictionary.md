# Data dictionary: `data/tableau/`

All files are UTF-8 CSV. `build_dataset.py` rebuilds them from `data/raw/`, `data/reference/` and `data/cards.csv`.

## events.csv: one row per Challenge
| Column | Meaning |
|---|---|
| event_id | `YYYY-MM-city`, the key used everywhere |
| event_name, city, country, region | Where it was |
| start_date | First day of the main event |
| players | Players reported (blank if not found) |
| players_note | Caveats, e.g. "approximate" |
| format | Core or Infinity (blank if unknown) |
| legal_through_set, legal_set_name, set_era | Newest legal set at the event |
| winner, winner_ink_pair | Champion and their inks |
| deck_data | What was found for this event |
| decklists_collected | Number of decklists in decks.csv |
| event_order, year | For sorting and grouping |
| is_large | True for 500+ players (or a Challenge whose count wasn't found) |
| source | Where the event facts came from |

## decks.csv: one row per collected decklist
| Column | Meaning |
|---|---|
| deck_id | `event_id--player` |
| placement, cut | As published (1st, Top8 ...) and as a number (1, 2, 4, 8, 16, 32, 64) |
| is_top8 | True if the deck finished in the top 8 |
| player | Player name as published |
| ink_pair | Two inks, alphabetical (Amber/Steel) |
| archetype | Ink pair plus a common archetype name (see `data/reference/archetype_aliases.csv`) |
| source_label | The archetype name the source used |
| personality | Rule-based style (see dashboard_spec.md) |
| n_cards | Deck size (60+) |
| avg_cost | Average ink cost, weighted by copies |
| pct_cost_2_or_less | Share of cards costing 2 or less |
| pct_inkable | Share of cards that can go in the inkwell |
| pct_character / pct_action / pct_song / pct_item / pct_location | Share of the deck by card type (songs counted separately from other actions) |
| avg_character_lore | Average lore of the deck's characters |
| top_franchise | Franchise with the most copies in the deck |
| pct_kw_* | Share of the deck's cards with each keyword |
| source | URL of the decklist |

## deck_cards.csv: one row per card per decklist
`deck_id`, `event_id`, `card_key` (matches `cards.full_name`), `copies`.

## deck_inks.csv: one row per ink per decklist
`deck_id`, `event_id`, `ink`, `is_top8`. Use this to count ink popularity, where each deck counts once for each of its two inks.

## cards.csv: one row per unique card
From the Lorcast API (first main-set printing): `full_name`, `name`, `version`, `ink`, `inks`, `types`, `primary_type` (Character, Action, Song, Item, Location), `cost`, `inkwell`, `classifications`, `keywords`, `strength`, `willpower`, `lore`, `move_cost`, `rarity`, `franchise` (from `franchise_map.csv`, "Unmapped" if not matched), `first_set_code`, `first_set_name`, `first_release`, `core_legal`, `infinity_legal`, `seen_in_decklists`, `text`.

## card_keywords.csv / card_classifications.csv
One row per card per keyword (Shift, Evasive ...) or classification (Hero, Villain, Princess ...).

## card_usage_by_event.csv: card play summary per event
| Column | Meaning |
|---|---|
| decks_running | Decklists at that event with 1+ copies |
| decks_in_sample | Decklists collected at that event |
| play_rate | decks_running ÷ decks_in_sample |
| avg_copies_when_played | Average copies in decks that run it |
| total_copies | Copies across all collected lists |
| top8_decks_running, top8_decks_in_sample | The same, for top-8 lists only |

## topcut_counts.csv: archetype tallies per cut
`event_id`, `cut` (Top 8 / Top 32), `decks_in_cut` (decks counted; below 8 or 32 means partial), `ink_pair`, `archetype`, `personality`, `count`, `share_of_cut`, `source`.
Counts from inkdecks.com are aggregates only. Its terms don't allow copying its tables, so no per-player rows are kept.

## field_meta.csv: share of the whole field
`event_id`, `segment` (Day 1, Day 2, Friday, Full field ...), `ink_pair`, `archetype`, `field_share` (0–1), `conversion_rate` (where published), `source`. "(verify)" in a segment means the source's labelling was ambiguous.

## _data_quality.txt
Problems found during the build: cards not matched, decklists with no event row, cards with no franchise yet.
