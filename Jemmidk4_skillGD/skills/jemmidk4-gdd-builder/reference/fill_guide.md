# Fill guide: Jemmidk4 GDD templates ← teardown data

Every value written into a template cell carries its source, either in the row's Note/Ref column or as a
cell comment: `[data]` decoded config/level, `[code]` class/method/constant names from metadata,
`[inferred]` reasoning from data + code, `[play]` seen on device. A cell with no data says
`chưa có (cần chơi)` or `không có` plus why, never blank, never invented.

Booster slots in the templates are generic (Booster 1–4 / X–T). Map them once per game, in unlock order,
and say the mapping in the first Note cell you write.

**Row counts come from the inventory, not the template.** Example rows (numbered 1–11, "Screen 1",
"Battle Pass", 13 shop rows…) only show the format. Clear their values (`clear_rows`) and write one row
per inventory item with `table_rows`.

## Inventory: categories every teardown must collect (→ target)

| Category | Where it comes from in the build | Target (workbook / sheet / column) |
|---|---|---|
| boosters (live + dead + absent) | booster enum, booster config assets, localization `Booster_*`, price constants | Core Gameplay / Booster / A · Resource Order / Booster / B |
| blockers / obstacles | obstacle enum + obstacle config assets + level data flags | Core Gameplay / Blocker / B · Resource Order / Blocker / B |
| tutorials | tutorial phases, booster unlock levels, obstacle intro levels | Core Gameplay / Tutorial / A |
| levels in play order | level catalog / order config | Core Gameplay / Progression / A · Level Design / Level order + Data / A |
| gold sinks | price constants (boosters, revive ladder, extra slot, lives) | Monetize / Currency / A |
| product ids (each one) | IAP config | Monetize / Shop and Packs / B · Data_IAP (Android) / B · Data_IAP (iOS) / B |
| offers | offer/forced-offer configs, offer popups | Monetize / Offer / A |
| ad placements | rewarded-ad enum, ad config, segment JSON, app-open/banner code | Monetize / IAA / A–B |
| remote-config keys (each one) | AB/remote config defaults | Remote Config / Sheet1 / F (appended block) |
| live-ops features (each one, on or off) | event enums, `*_enabled_ab` keys, event configs, event pages | one `[<Game>] - <Feature>.xlsx` each |
| UI pages / popups (each class) | classes ending in Page / Popup in the dump | Resource Order / Screen Order / B |
| animation sequences | tween sequence name literals | Resource Order / AnimFX Order / B |
| animation clips | AnimationClip assets | Resource Order / AnimFX Order / B |
| sound clips | AudioClip assets + feedback database | Resource Order / SoundFX Order / F |

Add categories when a game has more (characters, skins, chapters, map nodes, daily quests…): anything
that comes as a list in the build is a category.

## [Game] Core Gameplay.xlsx

| Sheet | Cells | Source |
|---|---|---|
| Edit History | row 2 | date, "Jemmidk4 (teardown)", build + package, legend of tags |
| Core Gameplay | A5 (merged A5:H20) | core loop as numbered steps: input → movement → match/clear rule → win → lose → meta loop. Mark the rule `[inferred]` unless read in disassembly or seen in play |
| | A23–A27 | controls (input controller methods, tap/drag, booster targeting, settings) |
| | C31, A35… | win condition + win flow (success page, reward, x2 ad, interstitial, return-to-home rule) |
| | C55–C62 | base level reward per type, multipliers, rewarded x2 unlock level, button side |
| | C67, A71… | lose condition + lose flow (warning, fail event, revive popup, offer, life loss) |
| | C92–C102 | revive price ladder, revive reward, unlock, coin threshold, IAP level, rewarded quotas |
| Core Mechanic | A5 image, rows 5–12 | gameplay screen elements: name, sprite crop, description, data field |
| | rows 16–22 | mechanics: name, sprite, rule, anim (sequence names), fx, sfx (clip, length, volume, pitch ladder) |
| Booster | rows 3+ | one row per booster incl. dead/absent ones; icon sprite in B; prices from constants |
| Blocker | rows 3+ | one row per obstacle: idea, first level, remove condition, interactions, lose relevance, anim/fx/sfx, icon in N, usage count in O |
| Heart | C9–C25, H16–H24 | max, refill time, rewarded, coin refill, infinite life, warnings |
| Tutorial | rows 2+ | core tutorial + every booster/obstacle intro: level, trigger class, text (localization) |
| Progression | rows 3+ (= level + 2) | per level: new mechanic / HARD / SUPER HARD, feature unlocks, events, monetization; F = gated by remote config |

## [Game] Monetize.xlsx

| Sheet | Content |
|---|---|
| Currency | E3 = average coin per level (cycle math incl. hard multipliers), F3 = rewarded multiplier; one row per gold sink with `=B*C`, levels needed `=D/$E$3` and `=D/($E$3*$F$3)` |
| Shop and Packs | row 3 = coin value per unit; one row per SKU (product id + quantity from IAP config, $ from the public store listing); Total `=IF(COUNTIF(F:M,"~?")>0,"?",SUMPRODUCT(...))` (escape `?`, LibreOffice treats it as a wildcard) |
| Offer | every offer: image, placement, nature (DV list), trigger, cooldowns, duration |
| Data_IAP (Android / iOS) | one row per product id; price in cents for Android; unknown price → `chưa có` |
| IAA | AOA, banner, inter (win / retry), ad break, every rewarded placement; caps from segment JSON + ad config |

## [Game] Remote Config.xlsx

Keep the Jemmidk4 key set. Write the competitor's equivalent value into H and its own key name + tag into
K. Then append a second block (from row 88) with every key of the competitor's own remote/AB config:
group, key, value (JSON allowed), meaning.

## [Game] Level Design & Optimize.xlsx

| Sheet | Content |
|---|---|
| Nguyên lý mechanic (new sheet) | where each mechanic is placed and what trap it makes (level analyst, `reference/level-principles.md`) |
| Nguyên lý level (new sheet) | the target game's own level design principles with example boards (level analyst, `reference/level-principles.md`) |
| Overview | the factors used (size, variety, queue, hidden, obstacles, mix, flag, eDiff) |
| Data | one row per level in play order + `eDiff index` formula = Σ weight × min-max normalised metric (weights on 'Trọng số') |
| Trọng số | weights (blue, editable), min/max formulas, 6 PERCENTILE thresholds, lever-vs-flag table |
| Level order | A level, B asset, C variants, D/E structural params (comment: not tester data), F layout type, G eDiff label formula, H Hard/Super Hard, K invariant check, L designer read |
| Curve | bar chart size + line chart eDiff over play order |
| Optimize * | one line saying why it does not apply (needs the competitor's analytics) |

## [Game] - <Feature>.xlsx (one file per live-ops feature)

Copy the Feature Name template per feature. Overview (enable, motivation, unlock, duration, schedule,
icon), Join Feature (unlock / join / renew flow), Mechanic (earn + exchange), Rewards (one row per milestone,
booster columns renamed to the game's boosters, `Coin Equivalent` formula against a unit-price row
under the table, Sum/Average rows), Tutorial (popups), Tracking.

## [Game] Resource Order.xlsx

Overview (one task per order sheet, requester "Teardown (tham khảo)"), Artstyle (style, audience,
palette, shading, rules), Element Order (3D/2D elements with sprite crops), Screen Order (every screen,
text keys, crop), Booster / Blocker (icon, logic, asset names), AnimFX Order (every tween sequence /
AnimationClip name with type), SoundFX Order (every clip: context, length, volume, ladder).

## [Game] Quy chuẩn GDD.xlsx

Mục lục: one row per produced workbook with type, name, role access, note. Member sheet: internal,
leave a note. Terms sheet: the teardown glossary and tag legend.

## Flow cells → flowcharts (all workbooks)

| Workbook / sheet | Flow cell | Chart |
|---|---|---|
| Core Gameplay / Core Gameplay | J5 (next to Core Loop block) | core loop: input → movement → match/clear → win / lose |
| | A35 | win flow (reward, x2 ad, event progress, interstitial, return home) |
| | A71 | lose flow (warning, revive options + prices, offer, life loss) |
| Core Gameplay / Heart | C9, C10, C11 | start level, retry, home (refill, ads, timers) |
| <Feature> / Join Feature | C3, C4, C5 | unlock, join, renew |
| <Feature> / Mechanic | C3… one per row | earn token, exchange token, each extra mechanic |

Text version of each flow goes in the cell comment (`place(..., text=...)`).
