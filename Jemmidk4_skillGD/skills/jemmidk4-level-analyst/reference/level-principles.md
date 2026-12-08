# Level design principles of the target game

The deliverable is **this game's own** principles: how its designers build a level, read from its levels.
Do not paste a generic puzzle-design list. A list the user shows you is a format example unless they say otherwise.

## Output

Sheet `Nguyên lý level` in `[<Game>] Level Design & Optimize.xlsx`, after `Overview`:

| # | Nguyên lý | Cách bố trí level | Ví dụ minh họa | Ví dụ chi tiết và cách đọc bàn | Căn cứ | Ảnh level |

- No fixed number: as many principles as this game's data supports, whether that is 8 or 40. A sample list the
  user shows gives the layout and depth only; its principles, wording and count are not a target. Never pad.
- Group rows by what the principles do in this game (for example insight, knot building, fairness, pacing).
- `Cách đọc bàn` is a short worked example, 2-4 sentences: name pieces by colour, size and position
  (state the coordinate convention in the header), what blocks what, which moves come in which order. Use the
  game's own nouns (piece, box, lane, slot, tube).
- Get positions and openings from the level data, not by eye. Where rules allow, write a small simulator
  (which moves are legal and useful now, in what order) and quote its result in `Căn cứ`.
- `Căn cứ`: data count or median, simulator result, or "suy luận". Say when a level was not played or a
  mechanic was not simulated. Report exceptions next to the rule.
- `Ảnh level`: the board of the example level.

## How to find them

1. Get a picture of every board you cite (`img/level_N.png`). With no screenshots, render from the decoded level
   data, then compare the render with a few real screens and list the mechanics the render leaves out.
2. Look at contact sheets of L1–30, every first appearance, the hard levels and later samples.
3. Check each idea against `levels_summary.csv` / `difficulty.csv` before writing it:

| Question | Measure |
|---|---|
| How is the first move taught? | pieces, mechanics, timer on the first levels |
| What creates the knot? | open exits at start, numbered locks, covered area, movement limits |
| How is a new element taught, then combined? | difficulty of the debut level against its neighbours; next level that mixes it |
| What is the rhythm? | position of hard levels, difficulty of the level after a hard one |
| What makes a hard level hard? | Normal against Hard medians for each lever |
| Are there layout habits? | symmetry, shapes, outside-in unlocking (pictures, `[inferred]`) |

## Mechanic placement principles (second sheet, every game)

Sheet `Nguyên lý mechanic`, right after `Nguyên lý level`: where the designers put each mechanic and what
difficulty or trap that creates.

| # | Nguyên lý đặt mechanic | Đặt ở đâu | Bẫy / cái khó tạo ra | Ví dụ chi tiết và cách đọc bàn | Căn cứ | Ảnh level |

Group rows by mechanic, with its debut level in the group title. Take the mechanic list from this game's data,
never from another game's teardown. A mechanic with no readable position data gets debut and frequency only.

Measure each mechanic over **all** decoded levels, using whichever of these exist in this game:

| Angle | Measure | Compare against |
|---|---|---|
| Position | share on the edge / inside / top layer / front of queue | the same share for plain pieces |
| What it covers | does it sit on an exit, goal, spawner or the only path | how much of the board those take |
| Counter or lock value | counter / total pieces; first and last unlock; distinct values per level | - |
| Pairing | does a paired colour, key or second layer send the player to another side or queue | random pairing |
| Decoys | colour or type next to a goal matching it | the random expectation |
| Debut | board size, piece count and difficulty against neighbouring levels | - |
| Hard levels | density of the mechanic, Normal against Hard | - |

- A rate means nothing without its baseline. "No preference" and "Hard levels do not use more of it" are
  findings: write them down.
- The trap column is a design reading. Mark it "suy luận" unless a simulator or play showed it.

## Check the decoding before trusting any number

Games encode direction, rotation, pivot and element type differently, and a wrong guess still renders a
plausible board.

1. Test each decoded field against a rule that must hold (a one-axis piece has a matching exit on its axis;
   every colour has a goal; counters do not exceed what the level can produce). A rate near 0% means the
   field is inverted or misread.
2. Compare renders with real screens for each mechanic you draw.
3. List what the simulator and renderer ignore, and the number of levels that failed to decode.
4. If levels are encrypted or not decodable, say so and write principles only from screens or play, marked as
   such with the sample size. Do not carry principles over from another game.
