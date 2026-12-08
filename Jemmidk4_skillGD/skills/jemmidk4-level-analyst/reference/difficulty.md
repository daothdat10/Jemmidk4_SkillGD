# Difficulty curve and pacing

## Inputs

`levels_summary.csv` in live play order (never asset or id order) with: size metric, variety metric, resource
metric (moves/ammo/slots, as slack if you can compute it), one column per element, the game's difficulty flag.
Add the game-specific structure that really drives difficulty once you understand the puzzle (buried depth of the
critical colour, required order length, slack = resources - minimum needed). The best lever is often one you
had to compute, not one stored in the level file.

## Run

```
py -3 <skill>/scripts/difficulty.py --csv levels_summary.csv --order order --levers "a:+,b:+,slack:-" \
   --flag difficulty --elements e1,e2,e3 --out <export>/difficulty
```
It prints per-band lever medians over normal levels (the plateau shows here: "44 buses from L51 to L500") and
writes every number to the JSON. jemmidk4-unity-extractor's `build_report.py` is not needed on top of it.

## What to report

| Question | Where | How to write it |
|---|---|---|
| What makes a hard level hard? | `lever_vs_flag` | table of medians per tier + rho; "hard levels have +36% buses and fewer blockers" |
| Does the index track the game's own tiers? | `index_vs_flag` | if rho < 0.5, a lever is missing: find it before writing the curve |
| Shape of the curve | `bands`, `difficulty.html` (zoomable, one panel per lever) | ramp, plateau, sawtooth; the level where growth stops |
| Rhythm | `rhythm` | "hard every 5th level from L5 (100% hit rate)", breathers at x1/x6 |
| Relief | `relief` | median index right after a hard level vs local median |
| Intro schedule | `intro`, `intro_sequence` | first level per element, teach on easy level?, reinforcement, first combo, last new element |
| Onboarding ramp | L1–30 | every level: size, elements, tier, one-line read (it goes in the explorer notes) |
| Late game | 50-level blocks | template repetition, loops after the last level, retired elements |

## Measured difficulty beats structural difficulty

Structural metrics say how big a level is, not how often players fail it. Rules come from, best first:
1. an auto-player/solver in the game's own code (debug planners are common): port its logic;
2. the user's own clone of this game: READ its rule code and port it to a Python sim in the scratchpad. Do not run
   or edit their project (Unity batch mode, editor scripts) without asking: it is their working tree;
3. the decoded level format plus what you saw on device: a minimal sim of the core rule only.

**Sim recipe** (`<export>/sim.py`, game-specific, about 150 lines; 10 minutes, then run it in the background):
- one step = one player decision; state = board + resources (slots, moves, lanes);
- two bots: greedy (best immediate payoff, the "careless player") and random-legal (floor), 4+ seeds each;
- per level: win rate, % progress at fail, assists needed to win (revives, extra slots);
- **what-if runs** for each paid assist (with/without the ad-unlocked slots, one booster): the gap is the
  monetization lever, often the headline ("2 ad slots lift normal-level win rate from 6% to 68%");
- parallelise over levels (multiprocessing); 500 levels x 4 seeds x 2 bots should take minutes.

**Calibrate before you trust it.** Run the sim on every level you played on device and compare outcome (win or
fail), assists used and where the jam happened. Report "model, calibrated on N played levels, agrees on k/N"; say
where it is harsher or softer than a human (a greedy bot is harsher on long levels). Use it for ranking levels and
for deltas (tier vs tier, with vs without an assist), never as absolute win rates. With no level played to
compare against, the label is "uncalibrated model". Without any sim, label the curve "structural".

## Monetization alignment

Overlay fail points with the economy: where are revive offers, booster prompts, interstitials and streak
penalties relative to the spikes? A spike right before a gate (lives, chapter end) is a deliberate pressure
point; say whether it is.
