# Lorcana Challenge Meta: Tableau dashboard spec and build guide

This guide turns the CSVs in `data/tableau/` into six Tableau dashboards. Every sheet lists its fields, marks and calculated fields, so you can build it step by step in Tableau Public.

An interactive preview of the same six pages lives in your Claude artifacts ("Lorcana Challenge Meta"). Use it to see the layout before building.

## What each question maps to

| Your question | Dashboard | Sheet(s) |
|---|---|---|
| Top decks that win at 500+ player events vs how many were entered | 2. Winners vs the field | Field vs top 8, Over/underperformers |
| How many decks use each card | 3. Card explorer | Card table, Card detail |
| Most powerful cards (most used across all decks) | 3. Card explorer | Card table sorted by play rate |
| Deck personality (ink + card types) | 4. Inks & personalities | Personality profile, Personality by era |
| Deck types that dominated across all years | 1. Meta over time · 4 | Top-8 mix by Challenge, Archetype table |
| Most popular inks and how that changed | 1. Meta over time | Ink share by set |
| Trends after every Challenge | 1. Meta over time | Top-8 mix by Challenge (one bar per Challenge, in order) |
| Most popular franchise | 5. Franchises & keywords | Franchise share |
| Most popular keywords | 5. Franchises & keywords | Keywords played vs printed |
| New metrics later | 6. Data coverage & sandbox | See "Adding a metric" |

---

## Step 1: Connect the data

1. Open Tableau Public. Under **Connect**, choose **Text file** and open `data/tableau/events.csv`.
2. Drag in the other files and let Tableau create **relationships** (the "noodles"). Use these fields to link them:

| From | To | Matching field |
|---|---|---|
| events | decks | `event_id` = `event_id` |
| decks | deck_cards | `deck_id` = `deck_id` |
| deck_cards | cards | `card_key` = `full_name` |
| cards | card_keywords | `full_name` = `full_name` |
| decks | deck_inks | `deck_id` = `deck_id` |
| events | topcut_counts | `event_id` = `event_id` |
| events | field_meta | `event_id` = `event_id` |

3. Add `card_usage_by_event.csv` as a **second data source**. It's already summarised per card per event, which keeps the card sheets simple.
4. On the Data Source page, check these field types:
   - `start_date` and `first_release` should be **Date**.
   - `is_top8` and `seen_in_decklists` should be **Boolean**.
   - `players`, `cut`, `count`, `decks_in_cut`, `copies` should be **Number (whole)**.
   - All `pct_*`, `share_*`, `play_rate`, `field_share`, `conversion_rate` should be **Number (decimal)**. Set their default format to Percentage (right-click the field, then Default Properties → Number Format).

> **Why relationships, not joins?** A deck has 15–25 card rows. A join would repeat each deck's numbers once per card and inflate counts. Relationships keep each table at its own level of detail, so `COUNTD([Deck Id])` and `SUM([Copies])` both stay correct.

## Step 2: Shared calculated fields

Create these once (Analysis → Create Calculated Field). Names are what the sheets below refer to.

| Name | Formula | Used for |
|---|---|---|
| **Event label** | `[City] + " ’" + RIGHT(STR(YEAR([Start Date])), 2)` | Short x-axis labels |
| **Set era** | already a column: `set_era` | Grouping by set |
| **Decks (count)** | `COUNTD([Deck Id])` | Any deck count |
| **Top-8 share of cut** | `SUM([Count]) / MIN([Decks In Cut])` (topcut_counts; MIN because every row of one event's cut carries the same total) | Share of a cut |
| **Personality (clean)** | `IF [Personality (Topcut Counts)] = "Not enough decklists" THEN "Unclassified" ELSE [Personality (Topcut Counts)] END` (use the topcut_counts Personality field; Tableau renames the second field with the same name) | Colour by personality |
| **Copies share** | `SUM([Copies]) / TOTAL(SUM([Copies]))` | Franchise and keyword shares |
| **Play rate (weighted)** | `SUM([Decks Running]) / SUM([Decks In Sample])` (card_usage source) | Card play rate across events |
| **Top-8 rate** | `SUM([Top8 Decks Running]) / SUM([Top8 Decks In Sample])` | Card success |
| **Power index** | `[Top-8 rate] - [Play rate (weighted)]` | Cards that appear more in winning lists than overall |
| **Sample flag** | `IF MIN([Decks In Cut]) < 8 THEN "Partial top cut" ELSE "Full" END` | Marking thin data |
| **Lift** | `[Top-8 share of cut] - AVG([Field Share])`, built after the Dashboard 2 blend | Over/underperformance |

**Ink colours.** Edit the colour legend for `Ink` once (Edit Colors → assign palette) and Tableau reuses it everywhere:

| Ink | Hex |
|---|---|
| Amber | `#D99A1E` |
| Amethyst | `#8A4FBF` |
| Emerald | `#2F9A5B` |
| Ruby | `#C73A3A` |
| Sapphire | `#2F74C0` |
| Steel | `#7B8794` |

Emerald and Ruby are hard to tell apart for red-green colour-blind viewers, so always label lines and bars with the ink name too.

**Parameter: Cut level.** Create a string parameter `Cut level` with values `Top 8` and `Top 32`, and a calculated field `Cut filter = [Cut] = [Cut level]`. Put `Cut filter` on Filters (True) in any topcut sheet, and show the parameter control.

---

## Dashboard 1: Meta over time

**Question:** what won, Challenge by Challenge, and how did inks shift with each set?

### Sheet 1a: Top-8 mix by Challenge (100% stacked bar)
- **Source:** topcut_counts (with `Cut level` = Top 8). For events without top-cut counts, add a second sheet from `decks` filtered to `Is Top8 = True` and place them side by side.
- **Columns:** `Event label`. Sort by `Start Date` ascending (right-click → Sort → Field → Start Date, Minimum).
- **Rows:** `SUM([Count])`. Then Quick Table Calculation → **Percent of Total**, computed using Table (Down) by Personality.
- **Color:** `Personality (clean)`.
- **Tooltip:** `Event Name`, `Start Date`, `Personality`, `SUM(Count)`, `Decks In Cut`.
- **Reading it:** each bar is one Challenge, so the change from one bar to the next is the "trend after every Challenge."

### Sheet 1b: Ink share of top-8 slots by set (line)
- **Source:** deck_inks (each deck appears once per ink) related to decks and events, filtered to `Is Top8 = True`.
- **Columns:** `Legal Through Set` (continuous) or `Set era` (discrete).
- **Rows:** `COUNTD([Deck Id])`, then Quick Table Calculation → Percent of Total, computed by Ink within each set.
- **Color:** `Ink` (use the palette above). **Label:** end of line, showing Ink and value.
- This counts decklists only. To use the larger top-cut counts too, split `topcut_counts.ink_pair` with `SPLIT([Ink Pair], "/", 1)` and `SPLIT([Ink Pair], "/", 2)` into two fields, then pivot them.

### Sheet 1c: Winners (text table)
- **Rows:** `Start Date` (exact date), `Event Name`, `Winner`, `Winner Ink Pair`, `Set era`. Sort descending by date.

**Layout:** 1a full width on top, then 1b and 1c side by side. Add a `Format` filter (Core / Infinity) applied to all sheets.

---

## Dashboard 2: Winners vs the field

**Question:** which decks win more (or less) often than their popularity suggests?

### Sheet 2a: Field vs top 8 (dumbbell)
- **Source:** a join of `field_meta` (first segment per event: Day 1 / Friday / Full field) and topcut top-8 shares by ink pair.
  - In Tableau, the easiest route is a **blend**. Use `field_meta` as the primary source and `topcut_counts` as the secondary, linked on `event_id` and `ink_pair`.
- **Rows:** `Ink Pair`, sorted by `AVG(Field Share)` descending.
- **Columns:** **Measure Values**, holding `AVG(Field Share)` and `Top-8 share of cut`. Mark type: Circle.
- Make it a dumbbell: duplicate the axis as a Line mark with `Measure Names` on Path, then Dual Axis → Synchronize.
- **Filter:** `Event Id` (single value list) shown as a dropdown.

### Sheet 2b: Over/underperformers (table)
- **Rows:** `Event`, `Ink Pair`. **Columns:** Field share, Top-8 share, `Lift`.
- **Color:** `Lift` on a diverging palette, with zero as the gray midpoint.
- **Reading it:** +10 points means the ink pair took 10% more of the top 8 than its share of the field.

> Field shares are only published for 8 Challenges, and some recaps list only the top three ink pairs. The table shows what exists. It doesn't fill gaps.

---

## Dashboard 3: Card explorer

**Question:** which cards does the meta rely on, and which ones show up in winning lists?

### Sheet 3a: Card table
- **Source:** card_usage_by_event.
- **Rows:** `Full Name`. Add `Ink`, `Primary Type`, `Franchise` as discrete columns.
- **Columns/Text:** `Play rate (weighted)`, `Top-8 rate`, `AVG([Avg Copies When Played])`, `COUNTD([Event Id])`.
- **Sort:** Play rate descending. Add a bar in the play-rate column (drag the measure to Columns and set the mark type to Bar), on one shared axis.
- **Filters (shown):** Ink, Primary Type, Event (multi-select), and a wildcard search on Full Name (Filter → Wildcard → Contains → Show filter).

### Sheet 3b: Card detail (bar per event)
- **Columns:** `Event label`. **Rows:** `SUM([Decks Running]) / SUM([Decks In Sample])`.
- Use a **dashboard action** (Filter, on Select) from 3a to 3b, so clicking a card shows its play rate at each Challenge.

**"Most powerful" note:** raw play rate rewards staples of popular inks. Show `Power index` too, the top-8 rate minus play rate. A card with a high power index shows up more in winning lists than in lists overall.

---

## Dashboard 4: Inks & personalities

**Question:** what styles of deck exist, and which dominated?

### How personality is decided
Each decklist gets one personality from its make-up. The thresholds are in `build_dataset.py`, in the `personality()` function, so you can tune them:

| Personality | Rule (checked in this order) |
|---|---|
| Item Engine | items ≥ 20% of the deck |
| Location | locations ≥ 10% |
| Song Tempo | songs ≥ 20% **and** Singer characters ≥ 10% |
| Aggro | average cost ≤ 2.9 **and** characters ≥ 80% |
| Control | actions + songs ≥ 25% **and** average cost ≥ 3.4 |
| Disruption | actions + songs ≥ 25% (cheaper) |
| Midrange | everything else |

An archetype seen only in top-cut counts (no decklist) takes the most common personality among its decklists. Where there are no decklists, it shows "Unclassified."

### Sheet 4a: Personality profile (highlight table)
- **Source:** decks. **Rows:** `Personality`. **Columns:** Measure Names.
- **Measures:** `COUNTD(Deck Id)`, `AVG(Avg Cost)`, `AVG(Pct Character)`, `AVG(Pct Action)+AVG(Pct Song)`, `AVG(Pct Item)`, `AVG(Pct Location)`.

### Sheet 4b: Personality by set era (stacked bar)
- **Columns:** `Set era`. **Rows:** `COUNTD(Deck Id)`, as Percent of Total within each era. **Color:** `Personality`.

### Sheet 4c: Archetype table
- **Source:** topcut_counts (Top 8 and Top 32) and decks (wins = `Placement = "1st"`).
- **Rows:** `Archetype`. **Columns:** wins, `SUM(Count)` for Top 8, `SUM(Count)` for Top 32, `COUNTD(Event Id)`.

### Sheet 4d: Ink-pair heatmap
- **Rows:** first ink, **Columns:** second ink (split `Ink Pair` on "/"). **Color:** `SUM(Count)` on a single-hue sequential palette.

---

## Dashboard 5: Franchises & keywords

### Sheet 5a: Franchise share (horizontal bar)
- **Source:** deck_cards related to cards.
- **Rows:** `Franchise` (exclude "Unmapped"), sorted descending. **Columns:** `Copies share`. Show the top 15 with a Top N filter.
- Colour the top bar with the accent and the rest gray.
- **Tooltip:** copies played, `COUNTD(Card Key)` distinct cards.

### Sheet 5b: Keywords played vs printed (paired bars)
- **Played share:** `SUM(IF CONTAINS([Keywords], [Keyword]) THEN [Copies] END) / SUM([Copies])`. The simpler route is card_keywords related to deck_cards: `SUM([Copies])` by Keyword ÷ `{FIXED : SUM([Copies])}`.
- **Printed share:** from cards + card_keywords, `COUNTD([Full Name])` by Keyword ÷ `{FIXED : COUNTD([Full Name])}` (cards table).
- Put both on Measure Values, with **Rows:** Keyword.
- **Reading it:** Shift, Evasive and Rush are played well above how often they're printed. Bodyguard and Support are played far less.

---

## Dashboard 6: Data coverage & sandbox

### Sheet 6a: Coverage table
- **Rows:** `Event Name`, `Start Date`, `Players`, `Format`, `Decklists Collected`, `Deck Data`.
- Keep this on every published version so readers know which events are thin.

### Adding a metric
1. **If it's about deck make-up** (for example "% of cards with Evasive" or "average lore"): add a line to `deck_profile()` in `build_dataset.py`, re-run it, and refresh the Tableau extract. The new column appears in `decks.csv`.
2. **If it's a ratio of existing fields:** create a calculated field in Tableau. No data change is needed.
3. **If it needs new data** (for example a new event or full-field archetype counts): add a decklist file or rows to `data/raw/`, then re-run the build.

Ideas that the data already supports:
- **Average lore per character** by archetype (`avg_character_lore`).
- **Curve:** share of cards costing 2 or less (`pct_cost_2_or_less`) by era.
- **Classification mix:** Hero vs Villain vs Princess share of copies (card_classifications).
- **Card longevity:** first release vs last event seen, per card.
- **Inkable share** by personality (`pct_inkable`).

---

## Publishing checklist
- [ ] Every sheet has a title and a one-line note saying what it shows
- [ ] Partial events are marked (Sample flag or the coverage table)
- [ ] Ink colours match the palette, and lines and bars are labelled with the ink name
- [ ] Format filter applies to all sheets on each dashboard
- [ ] Tooltips formatted (percentages with 0–1 decimals)
- [ ] Published to Tableau Public, with the link added to the repo README

## Known limits of the data
- **Top cuts only.** Most decklists are top-8 lists, so card play rates describe *successful* decks, not the whole field.
- **Field shares** exist for 8 Challenges, and some recaps list only the top three ink pairs.
- **2024 events** before Seattle have partial or no decklists (Lille, Atlanta, Chicago, Bochum and Bologna 2024 come from tallies only).
- **Japanese events** (Tokyo, Yokohama, Kobe) are in the events list, but no English decklists were found.
- **Franchise** is matched by character name from a hand-built table (`data/reference/franchise_map.csv`). About 9% of copies played are cards not yet mapped. They're listed in `data/tableau/_data_quality.txt`.
- No 500+ player Challenges in North America or Europe were found between October 2024 and October 2025 (that stretch ran smaller championships), so the timeline has a gap there.
