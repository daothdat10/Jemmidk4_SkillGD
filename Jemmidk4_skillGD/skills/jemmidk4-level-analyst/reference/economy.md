# Features and economy

## Feature inventory (every row gets a status: live / off in config / dead code / not present)

Lives/energy · win streak · daily login/calendar · spin wheel · chests (star, level, time) · piggy bank ·
collection/album · map/chapters/decor meta · events (race, team, streak, collect) · leaderboards/leagues ·
season/battle pass · quests/missions/achievements · daily shop/offers · starter/first-purchase pack · no-ads ·
skins/themes · tutorials/intro cards · new-element teaser · notifications · rate-us · social/invite/share ·
settings (sound, music, haptics) · cloud save/login · debug/GM panels shipped disabled.
For each: unlock level, what it gives, how often, where the config lives, screenshot (`capture.py shot`) or code
reference. Builds compiled from another market's version often carry features hidden by a region switch: report
them as "off" with the switch, they show the publisher's roadmap.

## Currencies, sources, sinks

| Currency | Sources (amount, frequency) | Sinks (price) | Cap / regen |
|---|---|---|---|

Read amounts from config tables (`vocab.py` parts 3a and 3: constant tables with Chinese `des` fields hold lives
cap, regen minutes, ad gaps), confirm on screen. Prices in config are often USD; the store shows local currency:
report both.

Two different numbers for one currency (home shows 25 coins, the level HUD counts 75 -> 150): the in-level counter
is usually the level's pending earnings or a reward preview, not the wallet. Shot the wallet on home before and
after one level and compute the real gain; if it still does not reconcile, report both with their screenshots.

## The math the report must contain

- **Earn rate**: average soft currency per level (by tier, with streak multipliers), per session.
- **Purchasing power**: levels of play per booster, per life refill, per revive at list price and on discount.
- **Player balance model**: a non-paying, ad-watching and a non-ad player at three checkpoints (e.g. L10, L50,
  L100): currency banked, boosters owned, lives state. A small table or a script, not prose.
- **Ad load**: every placement (rewarded: what for, caps; interstitial: from which level, triggers, cooldown,
  daily cap; banner), and an estimate of ads per level and per session, labelled inferred.
- **IAP ladder**: products, price, contents, soft currency per $ and bonus % across the ladder, one-time packs,
  subscriptions/pass.
- **Pressure points**: where loss aversion is applied (streak loss, progress % on fail, lives at stake) and how
  they line up with difficulty spikes (`difficulty.md`, last section).

## Assessment (opinionated, evidence-linked)

Is the economy ad-first or IAP-first? Is soft currency meaningful? Where is it generous, where aggressive?
What would you change and why? Each claim points at a table row above.
