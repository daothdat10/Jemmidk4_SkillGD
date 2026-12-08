---
name: jemmidk4-level-analyst
description: Use when asked for a game-design teardown of a competitor or reference mobile game - a level-by-level breakdown, level elements, boosters, blockers or obstacles, game feel, juice, animations and feedback, difficulty curve or pacing, features and meta, economy or monetization, or a GDD / resource order workbook of it - from a game installed on an emulator or phone, an APK, or level data already extracted.
---

# Game level teardown (senior designer view)

## Overview

The deliverable is a design report a producer can read in five minutes and a designer can act on: every
element, booster and assist explained, every level covered, the difficulty curve measured, the juice measured,
features and economy quantified. **Every claim carries a number and a source tag: `data` (decoded config),
`code` (read in the build), `play` (seen on device), `inferred`.** Prose about "satisfying animations" or
"a smooth curve" without a timing or a lever is a failed teardown.

This skill sits on top of the data extraction. For a Unity build, **REQUIRED SUB-SKILL:** use
jemmidk4-unity-extractor phases 1–3 to get per-level data in play order (reuse an existing export if the user has
one). For other engines decode the configs yourself (Cocos: JsonAsset payloads in `assets/*/import`, JS in
`assets/*/index*.js` or `src/`). Work in the scratchpad; export to a folder the user names, never into their
project, never commit.

**Setup comes first, every session.** The person asking may be a designer, not an engineer: install and fix tools
yourself; never ask them to install anything or edit PATH.

```
powershell -NoProfile -ExecutionPolicy Bypass -File <skill>/scripts/setup.ps1   # Windows: installs Python if missing
python3 <skill>/scripts/setup.py                                                # macOS / Linux
```

For this user, without admin rights, it installs what is missing (openpyxl + Pillow, ffmpeg/ffprobe, adb), runs
jemmidk4-unity-extractor's setup, and lists devices (`adb devices`, plus `adb connect 127.0.0.1:5555` when none is
listed; it never opens or touches the game). It ends with `PY=<python>`: use that wherever this skill says `py -3`.
Scripts also find or install a missing tool themselves. When it prints `FOR THE USER`, pass that on in plain words,
one step at a time, and wait.

Scripts are in `<skill>/scripts/`; run each with `--help` for options.

## Workflow

| Phase | Do | Done when |
|---|---|---|
| 0 Intake | setup (above) prints READY; package id + version (`capture.py --out <export> --package <pkg> info`), engine, existing exports, the user's own game if any (for takeaways) | you can say what is decodable and what only play can show |
| 1 Play plan | `play_plan.md` **before playing**: first check the save (current level, lives, coins, booster stock), then list only moments reachable from it: next element intros, first hard + super-hard ahead, each booster once, one fail + revive, one win + reward, every feature screen. Give each item minutes: a booster with 0 stock or a revive costs a rewarded ad (~60 s, often 2 ads); cap the plan at ~30 min. Levels behind or far ahead of the save go to "data/code" with the reason | plan saved; every item reachable or marked data/code |
| 2 Level data | `levels_summary.csv` in live play order, one row per level, one column per element/lever/flag | row count = levels shipped, or the gap is explained |
| 3 Parallel reads | while you play, dispatch two read-only agents: (a) juice: tween/ease/shake/haptic/sound call sites, (b) features + economy: configs, shop, ads, IAP, lives, rewards. Give each `vocab.py` output and the code paths | each returns tables with file references; you spot-check 3 claims each (a claim you cannot locate in 2 minutes: tag it `code (agent, unchecked)` and check another) |
| 4 Capture | `capture.py start --label <moment>` → `tap ... --note` → `stop`, one clip per plan item; `shot <name> --note "<what it shows>"` for every feature/shop/popup screen and read its preview JPEG | every plan item has a clip, a screenshot, or a written reason it was unreachable |
| 5 Elements | catalogue per `reference/elements.md`: elements, boosters, assists | every element in the level schema has a card |
| 6 Difficulty | `difficulty.py` + a calibrated sim per `reference/difficulty.md` (write it while capture runs) | levers vs flag, rhythm, relief, plateau, intro schedule; measured (with calibration line) or labelled structural |
| 7 Levels | `notes.csv` (designer read per key level) → `explorer.py` | explorer covers every level; notes as in DoD #2 |
| 8 Game feel | `feel.py <mp4> --events rec/<label>/events.csv` per clip, read the strips, fill `events.md`; merge with code timings per `reference/game-feel.md` | juice matrix covers the interaction list, each row timed with its source |
| 9 Features + economy | per `reference/economy.md` | inventory with status; sources/sinks; earn-rate math; balance model; ad load; IAP ladder |
| 10 Report | per `reference/report.md`: standalone HTML + explorer + README, level-axis charts zoomable (`levelchart.py`); publish as an Artifact when the user wants a link | passes the Definition of Done |
| 11 Team docs | `[<Game>] GDD.xlsx` + `[<Game>] Resource Order.xlsx` per `reference/design-docs.md` (`design_docs.py` draft → fill → build → check → preview) | `check` all ok; preview screenshot looked at |

Only one agent drives the device at a time; the parallel agents in phase 3 read files only.

## Definition of Done (check every line before publishing)

0. **Level principles** (required): sheet `Nguyên lý level` with this game's own design principles, and sheet `Nguyên lý mechanic` (where each mechanic is placed and the trap it makes). Each row has
   layout, example level, how to read the board, evidence and a picture. Follow `reference/level-principles.md`.
1. Header states levels decoded/total, which levels were **played on device**, and the evidence legend.
2. `levels_summary.csv` + explorer cover every level in play order; designer reads exist for every onboarding
   level (L1 to the band where the curve plateaus, at least L1–30), every Hard and Very Hard ("crazy") level
   from there to L100, every later first appearance, the top
   spikes, and one sample level per later band.
3. Element catalogue: every element, blocker and booster with rule, counterplay, first level, usage, tutorial
   treatment, what it tests, feedback, source. Boosters with unlock level, starting stock, every price.
4. Assists/fairness rules searched for in code and listed (or "searched X, Y, none found").
5. Difficulty: what hard levels change (medians + rho per lever), rhythm, relief, ramp or plateau, intro
   schedule (teach → test → twist), onboarding table L1–30; measured (sim with "calibrated on N played levels,
   agrees on k/N", plus what-if runs for paid assists) or labelled structural.
6. Juice matrix covers core verb valid/invalid, clear, combo, blocker break, each booster, danger, fail/revive,
   win/reward, UI transitions; every row has a timing and a source (`code` constant or `play` frames with fps);
   tiers and a copy list explain why it works.
7. Feature inventory with status (live / off / dead / absent), unlock level, evidence.
8. Economy: currencies, sources and sinks with amounts, prices (soft, ad, IAP config and store), ad placements
   with caps/cooldowns, earn rate, levels-per-booster, a balance model at three checkpoints, pressure points.
9. Takeaways: copy / do better / avoid, each tied to an evidence row (mapped to the user's game if they have one).
10. Standalone HTML, explorer and README (files, coverage, gaps, rebuild commands) in the export folder; the
    Artifact link too unless the user said not to publish.
11. `[<Game>] GDD.xlsx` and `[<Game>] Resource Order.xlsx` in the export folder: every template sheet filled
    (no TODO), game screens and crops in the image columns, every number from the teardown.

## Decision points

- **The save is past the levels you need** (tutorial, early intros): do not clear app data or reinstall on
  your own; that destroys the user's progress. Ask: (a) clear data with their consent, (b) they play the listed
  levels while `capture.py` records, or (c) you cover those levels from data/code with the `data`/`code` tag.
- **Code is unreadable** (IL2CPP, obfuscated, encrypted JS): timings come from frames only; record each
  interaction 3+ times and report median and spread. Read `il2cpp.cs` for which tween/haptic APIs exist.
- **`feel.py` beats are mostly ambient** (sand, crowds, idle loops: 100+ beats per clip): drive it from the tap
  log with `--events`. **Few beats** on a calm screen: lower `--k` (4) or raise `--sheet-fps` for sub-100 ms
  pops. Many cuts usually mean popups with no transition: that is a finding.
- **Driving the game yourself**: map coordinates from a `shot` first (tap uses screenshot pixels); games often
  ignore `key BACK`, so close popups with their own buttons and `shot` after each navigation to confirm where you
  are. Read the preview JPEG `shot` prints, never the PNG, and put what the screen shows in `--note` as you go:
  long sessions drop older images from your context. Injected taps draw no touch dot: use them to trigger and
  time responses, not to measure input latency. Leave the game on the screen you found it.
- **Screen recording fails** (`screenrecord` missing or blocked): screenshots in bursts with `shot` plus code
  timings; say so in caveats.
- **An ad is on screen** (rewarded or interstitial). Every tap is blind, and ad buttons ("Open website",
  "Install", "Learn more") sit exactly where Skip or X sits in other ads. For each tap:
  1. wait out the countdown, then `shot ad_<n>` and read the preview;
  2. tap only a close/Skip control you can see in **that** shot, at its coordinates in that shot;
  3. `shot` again to confirm the ad is gone. Unsure what a control is: wait 5 s, back to step 1.
  `key BACK` is usually ignored until the reward is granted. Log network, format, length, ads per pod. If an
  advertiser page or store opens anyway: close it at once with its X, do nothing on it, put it in the caveats and
  tell the user.
- **Remote config / A/B**: the shipped defaults are one variant. Report the defaults and the keys that can change
  remotely; never call authenticated endpoints.
- **The game ships a debug auto-player or the user has a clone**: port its rules into a scratchpad sim (read
  their code; do not run or edit their project without asking) and calibrate it against the levels you played,
  per `reference/difficulty.md`.
- **Setup is not READY**: run it again once (downloads can fail). Still missing: tell the user which tool and
  the error in one plain sentence. `jemmidk4-unity-extractor` not installed: setup says so; it is needed only for
  Unity level data, so carry on from play and code for everything else.
- **A blocker stops data extraction**: follow jemmidk4-unity-extractor's blocker rules; this report still delivers
  elements, feel, features and economy from play and code, with coverage stated.

## Red flags — stop and fix

- Juice described with adjectives and no milliseconds, frames or channels.
- A "level-by-level" section that stops at level 10, or an explorer with no designer reads.
- A difficulty curve from the hard flag alone, without levers.
- A level-axis chart that cannot zoom (hundreds of bars squeezed into one width): use `levelchart.py`.
- An economy table without earn-rate math or ad caps.
- A GDD or Resource Order formatted by hand, with TODO cells, an invented value, or an ad screenshot in it.
- 40 minutes replaying the same early level: go back to the play plan.
- A tap during an ad without a fresh shot that shows that exact close button. A tap "where Skip was" is how
  advertiser pages get opened.
- Reading full-size PNGs during play, or screens you can no longer describe because the image dropped out.
- Comparisons to other games from memory instead of findings from this build.
- Telling the user to install Python, ffmpeg or adb, or to edit PATH: run setup instead.
- Purchases, clicked ads, cleared saves, or contacting the publisher's servers without the user's explicit yes.

## Ethics

For competitive analysis of publicly distributed games the user has installed. Do not redistribute assets, do
not modify or re-sign the APK, do not touch accounts, purchases or authenticated endpoints. Rewarded ads the
game serves during normal play are fine; clicking through is not.

## Files

- `scripts/setup.ps1` + `setup.py` find or install every tool (Python, openpyxl, Pillow, ffmpeg, adb) and run
  the Unity skill's setup; the other scripts call it for tools they need
- `scripts/capture.py` record play with touch dots, log taps, screenshots + previews, device info, `restore`
- `scripts/feel.py` recording → per-tap strips and response beats (`--events`), region beats, cuts, timeline
- `scripts/vocab.py` the game's words and numbers for juice, economy, features, elements; flat tables (any
  keys); config tables; audio; spine animation names
- `scripts/difficulty.py` difficulty index, levers vs flag, rhythm, relief, intro schedule, curve SVG + zoomable HTML
- `scripts/explorer.py` every level as a filterable card with auto notes + designer reads, zoomable curve on top
- `scripts/levelchart.py` + `levelchart.js` zoomable level-axis charts (synced panels, overview strip, hover,
  table, click to open the level) for the report; `embed()` from `make_report.py` or a CLI page from any CSV
- `scripts/design_docs.py` the team's GDD and Resource Order workbooks from one JSON (`draft`, `build`, `check`,
  `preview` with per-sheet JPEGs), plus `sheet` (screenshot contact sheet) and `ruler` (crop boxes); needs openpyxl + Pillow
- `reference/elements.md` `game-feel.md` `difficulty.md` `economy.md` `report.md` `design-docs.md`
