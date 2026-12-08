# Element, booster and assist catalogue

An element is anything a designer places or toggles per level: pieces, blockers/obstacles, special pieces,
goals, constraints (moves, timer, slots), board modifiers (bridges, tunnels, conveyors). Boosters are player
tools (pre-level, in-level, earned). Assists are hidden rules that keep levels fair. Catalogue all three.

## Find them all

1. Level schema: every field and every token in the decoded level records (`levels_summary.csv` columns come
   from here). An unknown field value is an element you have not named yet.
2. Code: class/module names per element (`vocab.py` "elements" + the dump/JS). One class per blocker is common.
3. Tutorials: guide/intro config (level -> card text/picture). Each card names an element and its intro level.
4. Play: what you saw that neither data nor code explained yet.

## Element card (one row per element in the report table)

| Field | What to write |
|---|---|
| Element | game's own name + yours |
| Rule | exactly how it behaves, including edge cases (from code: confirmed; from play: observed) |
| Counterplay | what the player must do to beat it; which booster clears it, which cannot |
| First level / levels using it | from `difficulty.py` intro + CSV counts; share per band |
| Tutorial treatment | card / finger guide / none; intro on an easy level? (intro_delta < 0 = teach) |
| What it tests | the skill or pressure: look-ahead, sequencing, slot pressure, uncertainty, timing |
| Difficulty contribution | lever rho vs the hard flag; is it used more or less on hard levels |
| Feedback | how it reacts when hit/cleared/blocked (link to the juice matrix row) |
| Evidence | data / code / play / inferred |

Pattern to look for: **teach -> test -> twist**. Intro level (alone, easy), 1–3 reinforcement levels, then the
first combination with another element (`first_combined`). Note where the game breaks the pattern.

## Booster card

| Field | What to write |
|---|---|
| Effect | what it does, targeting rules, what it cannot target |
| Unlock level, starting stock | config + first-use popup |
| Price | soft currency, ad, IAP bundle contents; per-unit price per bundle size |
| When it appears | offered on fail? on jam? auto-suggested? first use free? |
| Presentation | spotlight/dim, slow-mo, confirmation step, refund if no effect |
| Designed moment | which jam/spike it is the answer to (link to the difficulty section) |

## Assists and fairness rules (search the code, they are rarely documented)

Typical: first move always available, last piece tops up, rigged shuffle, guaranteed solvable refills,
dynamic difficulty after N fails, auto-speed when waiting, revive that targets the blocker, pity timers.
List each with the code reference, or write "searched X, Y, Z, none found". These explain why levels feel fair
and are among the most valuable things to copy.
