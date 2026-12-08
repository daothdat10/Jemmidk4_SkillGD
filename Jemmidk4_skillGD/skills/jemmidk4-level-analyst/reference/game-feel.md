# Game feel: measure the juice, do not describe it

"Satisfying animations" is not an analysis. Every row of the juice matrix has an interaction, the channels that
fire, a timing with its source, and why it works.

## Interactions to cover (all of them, or say why one does not exist)

Core verb valid / invalid · piece moves / lands / settles · match or clear · chain / combo / streak ·
blocker hit, crack, break, unlock · special piece created / triggered · each booster: activate, target, resolve ·
danger / near-fail · fail / revive offer · win sequence · reward and currency fly · level start / intro card ·
UI: button press, popup in/out, screen transition, purchase confirm.

## Channels per interaction

Motion (what moves, easing, overshoot, squash) · particles/VFX · text pop (numbers, praise words) · flash/tint ·
camera (shake, zoom) · time (hit-stop, slow-mo, auto speed-up) · sound (cue name, variation, pitch ladder) ·
haptic (light/medium/heavy) · UI response (counter tick, bar fill).

## Where the numbers come from (best first)

1. **Readable code** (Cocos/JS, Lua, Godot, Mono DLLs): tween durations, easings, shake amplitudes, haptic calls,
   sound cue names. `vocab.py` part 2 lists the call sites; read the modules around them. Tag `code`.
2. **Frames** (any engine, the only route for IL2CPP): `capture.py start` -> play the interaction 3+ times, each
   tap with a `--note` -> `stop` -> `feel.py <mp4> --events rec/<label>/events.csv`. That gives one strip per
   logged tap and `events.md` with the response beat matched to it: fill its last two columns. Use the plain
   `feel.py <mp4>` beat ranking only for real touches or calm screens; in busy genres (sand, crowds, idle loops)
   it ranks ambient motion first. Re-runs with `--at`/`--events` reuse `beats.csv` (`--redo` re-detects).
   Read the strips: count frames for each phase (anticipation, action, settle);
   frame spacing shows the ease (big early steps then tiny ones = ease-out; overshoot past rest = back/elastic;
   instant change = cut, no tween). Tag `play`, state fps. Input latency needs a REAL touch (the user clicks in
   the emulator while recording): first response frame - first frame with the show-touches dot
   (`feel.py --latency`). Injected taps draw no dot; their logged time is only +-0.3 s.
3. **Assets**: AnimationClip lengths, spine animation names, particle systems, audio inventory (`vocab.py` part 4).
   For Unity: DOTween/LeanTween strings and Ease enum names in `il2cpp.cs` tell you which tween calls exist,
   not their constants.
4. **Not observable**: audio (screen recordings carry none), haptic intensity set natively. Say so; use cue
   names and code calls as the evidence.

## Matrix (the report table)

| Interaction | Channels | Timing (source) | Design intent |
|---|---|---|---|
| Tap valid piece | scale kick 1.04/0.92, click sfx, medium haptic | 80 ms, backOut (code) | instant ack, < 100 ms |
| Booster: magnet | intro card cut, world dims, valid targets lit | dim 200 ms (play, 20 fps strip) | safe deliberate moment |

## Then explain why it is juicy (the analysis a senior designer adds)

- **Responsiveness**: time to first feedback (aim < 100 ms); does input ever block during animations?
- **Hierarchy / tiers**: which events get camera or time effects and which do not; escalation over a level
  (combo counter, stings that step up, pitch ladders).
- **Anticipation and follow-through**: wind-ups, overshoot, settle, cascades with staggered delays.
- **Readability**: does the juice explain the rule (invalid tap shakes "no"; danger shown through pacing)?
- **Reward cascade**: win sequence order and length, currency fly-to-counter, count-up timing.
- **Restraint**: juice that exists in code but is switched off in config; low-end device reductions.
- **Copy list**: 5–8 techniques worth stealing, each pointing at its matrix row.
