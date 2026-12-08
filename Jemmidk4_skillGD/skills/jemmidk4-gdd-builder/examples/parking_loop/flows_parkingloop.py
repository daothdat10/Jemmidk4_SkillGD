"""Flowcharts (Mermaid) for Parking Loop mechanics. Keys: 'core.<name>' and '<Feature>.<join|mech>.<i>'.
Every number comes from the teardown data (see the matching text rows in the workbooks)."""

CORE = {
'core.loop': """flowchart LR
S([Bắt đầu level]):::io --> T[Tap xe đầu cột]
T --> Q1{Trên đường < 5 xe?}:::q
Q1 -- Không --> D[Từ chối: rung + sfx]:::bad --> T
Q1 -- Có --> R[Xe chạy vòng quanh bãi]
R --> Q2{Có làn bắt xe?}:::q
Q2 -- Có --> L[Xe vào làn]
L --> Q3{Làn đủ cp xe<br/>cùng màu?}:::q
Q3 -- Có --> P[Nổ làn]:::ok --> Q4{Bãi sạch?}:::q
Q4 -- Có --> W([THẮNG]):::ok
Q4 -- Không --> T
Q3 -- Không --> T
Q2 -- Không --> Q5{Đường đầy và<br/>không làn nhận?}:::q
Q5 -- Không --> R
Q5 -- Có --> F([THUA: Out of Space]):::bad""",

'core.win': """flowchart LR
A([Xe cuối vào làn<br/>bãi sạch]):::io --> B[Pop làn + Success Complete]
B --> C[Level Complete<br/>+20 vàng × 1/3/5]:::ok
C --> Q1{Level ≥ 10?}:::q
Q1 -- Có --> X[Nút X2 Coin<br/>rewarded]:::pay
X --> Q2{Xem ads?}:::q
Q2 -- Có --> X2[Vàng ×2]:::ok --> E
Q2 -- Không --> E
Q1 -- Không --> E[Cập nhật event:<br/>key Golden Pass, Bloom Race]
E --> Q3{Level ≥ 20 và<br/>≥ 60 s từ inter trước?}:::q
Q3 -- Có --> I[Interstitial]:::pay --> H
Q3 -- Không --> H{Level ≥ 25?}:::q
H -- Có --> HM([Về Home]):::io
H -- Không --> N([Level tiếp]):::io""",

'core.lose': """flowchart LR
A([Đường đầy,<br/>không làn nhận]):::bad --> B[Popup Out of Space<br/>giữ để xem bàn]
B --> Q{Người chơi chọn}:::q
Q -- Play On --> G[Trả 900 vàng<br/>lần sau +1.000]:::pay --> R
Q -- Xem ads --> AD[Rewarded revive]:::pay --> R
Q -- Fail Offer --> IAP[End Game Offer<br/>40% OFF]:::pay --> R
R[Revive: xoá 2 chỗ<br/>hoặc +3 chỗ đỗ]:::ok --> C([Chơi tiếp]):::io
Q -- Từ chối --> E{Event streak<br/>đang chạy?}:::q
E -- Có --> W[Popup You will lose…]:::bad --> F
E -- Không --> F[Level Failed<br/>−1 tim]:::bad
F --> T([Try Again / Home]):::io""",

'core.heart.start': """flowchart LR
A([Bấm Play]):::io --> Q1{Đang Infinite Life?}:::q
Q1 -- Có --> P([Vào level]):::ok
Q1 -- Không --> Q2{Tim > 0?}:::q
Q2 -- Có --> M[Trừ 1 tim] --> P
Q2 -- Không --> L[Popup More Lives<br/>Next life in]
L --> Q3{Chọn}:::q
Q3 -- Refill --> G[900 vàng → 5 tim<br/>tối đa 3 lần/ngày]:::pay --> M
Q3 -- Ads, L≥10 --> AD[+1 tim]:::pay --> M
Q3 -- Đóng --> H([Về Home chờ hồi]):::io""",

'core.heart.retry': """flowchart LR
A([Thua, không revive]):::bad --> B[−1 tim]
B --> C[Try Again]
C --> Q{Còn tim hoặc<br/>Infinite Life?}:::q
Q -- Có --> P([Chơi lại level]):::ok
Q -- Không --> L[Popup More Lives]:::pay
Quit([Quit / Restart giữa level]):::io --> W[Cảnh báo: You will lose 1 life!]:::bad --> B""",

'core.heart.home': """flowchart LR
A([Home]):::io --> Q{Tim < 5?}:::q
Q -- Có --> T[Hồi 1 tim mỗi 30 phút<br/>đếm ngược Next life in]
T --> Q
Q -- Không --> F[Life bar: Full]:::ok
F --> N[Push: Your lives are back]:::io""",
}

FEAT = {
# ---------------- Golden Pass
'Golden Pass.join.0': """flowchart LR
A([Thắng level]):::io --> Q{Level ≥ 25?}:::q
Q -- Không --> X([Chưa mở])
Q -- Có --> P[Popup New Season!]:::ok --> B[Nút Golden Pass ở menu]""",
'Golden Pass.join.1': """flowchart LR
A([Mở Golden Pass]):::io --> B[Tự tham gia track Free]
B --> Q{Mua Activate?}:::q
Q -- Có --> P[IAP Golden Pass]:::pay --> PR[Mở track Premium<br/>8 tim, khung vàng, Bonus Bank]:::ok
Q -- Không --> F([Chỉ nhận Free]):::io""",
'Golden Pass.join.2': """flowchart LR
A([Hết mùa]):::io --> B[Popup Season Over!]
B --> Q{Còn thưởng chưa nhận?}:::q
Q -- Có --> R[Popup Golden Pass Rewards<br/>Tap to Claim]:::ok --> BB
Q -- Không --> BB{Đã Activate?}:::q
BB -- Có --> BK[Nhận Bonus Bank<br/>100 vàng / 10 key]:::ok --> N
BB -- Không --> N([Mùa mới bắt đầu]):::io""",
'Golden Pass.mech.0': """flowchart LR
A([Thắng level]):::io --> Q{Golden Pass đang mở?}:::q
Q -- Không --> E([Không có key])
Q -- Có --> K[+1 key]:::ok --> Q2{Đủ key cho mốc tiếp?}:::q
Q2 -- Có --> U[Mở mốc mới]:::ok
Q2 -- Không --> E2([Chờ level sau])""",
'Golden Pass.mech.1': """flowchart LR
A([Bấm mốc đã mở]):::io --> Q1{Track Premium?}:::q
Q1 -- Không --> F[Nhận thưởng Free]:::ok
Q1 -- Có --> Q2{Đã Activate?}:::q
Q2 -- Có --> P[Nhận thưởng Premium]:::ok
Q2 -- Không --> T[Tooltip: Activate the<br/>Golden Pass to claim]:::pay
L([Bấm mốc chưa mở]):::io --> T2[Tooltip: Pass levels<br/>to unlock this reward!]""",
'Golden Pass.mech.2': """flowchart LR
A([Activate IAP]):::pay --> B[Tim tối đa 5 → 8]:::ok
A --> C[Khung avatar + tên vàng]:::ok
A --> D[Bonus Bank: +100 vàng mỗi 10 key]:::ok --> E[Nhận khi hết mùa]""",
# ---------------- Bloom Race
'Bloom Race.join.0': """flowchart LR
A([Thắng level]):::io --> Q{Level ≥ 25 và<br/>streak_race_enabled_ab = 1?}:::q
Q -- Có --> P[Popup Bloom Race has started!]:::ok
Q -- Không --> X([Ẩn])""",
'Bloom Race.join.1': """flowchart LR
A([Bấm Start]):::io --> B[Ghép 4 bot cùng level]
B --> C[Race 5 người<br/>đích = N level]:::ok""",
'Bloom Race.join.2': """flowchart LR
A([Có người về đích<br/>hoặc hết race]):::io --> R[Popup kết quả hạng]
R --> Q{Hạng 1–3?}:::q
Q -- Có --> C[Nhận chest TankRace 1–3]:::ok --> N
Q -- Không --> N([Start Bloom Race mới]):::io""",
'Bloom Race.mech.0': """flowchart LR
A([Thắng level]):::io --> S[Người chơi +1 bước]:::ok
T([Mỗi 120–240 s]):::io --> B[Bot tiến<br/>tối đa ×1.5]:::bad
S --> Q{Tới đích?}:::q
B --> Q
Q -- Có --> E([Kết thúc race]):::io""",
'Bloom Race.mech.1': """flowchart LR
A([Kết thúc race]):::io --> R{Hạng}:::q
R -- 1 --> G1[1.000 vàng]:::ok
R -- 2 --> G2[500 vàng]:::ok
R -- 3 --> G3[250 vàng]:::ok
R -- 4–10 --> G4[100 vàng]:::ok""",
# ---------------- Hidden Treasure
'Hidden Treasure.join.0': """flowchart LR
A([Level ≥ 23]):::io --> Q{ladder_offer_ab = 1?}:::q
Q -- Có --> R{Offer rotation chọn<br/>Ladder hay Endless?}:::q
R -- Ladder --> B[Nút Hidden Treasure ở menu]:::ok
R -- Endless --> E([Endless Treasure])""",
'Hidden Treasure.join.1': """flowchart LR
A([Bấm nút menu]):::io --> Q{Lần đầu?}:::q
Q -- Có --> P[Progress page giới thiệu]
Q -- Không --> L
P --> L[Thang 6 bậc, bậc hiện tại sáng]:::ok""",
'Hidden Treasure.join.2': """flowchart LR
A([Hết 7 ngày]):::io --> B[Làm mới chu kỳ]
B --> C[Lặp lại từ bundle 4]
C --> R[Rotation có thể đổi sang Endless Treasure]""",
'Hidden Treasure.mech.0': """flowchart LR
A([Bậc hiện tại]):::io --> Q{Loại bậc}:::q
Q -- Free --> F[Nhận ngay]:::ok
Q -- Chest --> C[Mở chest]:::ok
Q -- IAP tier 1–6 --> P[Mua gói]:::pay --> OK[Nhận thưởng]:::ok
F --> N[Mở bậc tiếp]
C --> N
OK --> N""",
'Hidden Treasure.mech.1': """flowchart LR
A([Bấm bậc phía sau]):::io --> Q{Bậc trước đã nhận?}:::q
Q -- Không --> W[Claim the previous one<br/>to unlock this offer!]:::bad
Q -- Có --> R[Nhận / mua bậc]:::ok""",
# ---------------- Endless Treasure
'Endless Treasure.join.0': """flowchart LR
A([Level ≥ 23]):::io --> Q{endless_treasure_enabled = 1?}:::q
Q -- Có --> R{Offer rotation}:::q
R -- Endless --> B[Nút Endless Treasure ở menu]:::ok""",
'Endless Treasure.join.1': """flowchart LR
A([Bấm nút]):::io --> P[Popup chuỗi gói<br/>Claim each offer to unlock free rewards!]:::ok""",
'Endless Treasure.join.2': """flowchart LR
A([Hết 18 gói]):::io --> L[Lặp lại từ gói 8]
T([Hết 7 ngày]):::io --> R[Kết thúc / rotation]""",
'Endless Treasure.mech.0': """flowchart LR
A([Gói hiện tại]):::io --> Q{Free hay IAP?}:::q
Q -- Free --> F[Nhận]:::ok
Q -- IAP tier 1–5 --> P[Mua]:::pay --> F
F --> N[Mở gói kế]""",
'Endless Treasure.mech.1': """flowchart LR
A([Bấm gói phía sau]):::io --> Q{Gói trước đã nhận?}:::q
Q -- Không --> W[Claim the previous one…]:::bad
Q -- Có --> R[Nhận gói]:::ok""",
# ---------------- Medal Streak (off)
'Medal Streak.join.0': """flowchart LR
A([Level ≥ 30]):::io --> Q{medal_streak_enabled_ab = 1?}:::q
Q -- Không (mặc định) --> X([Không hiện]):::bad
Q -- Có --> P[Popup Medal Streak]:::ok""",
'Medal Streak.join.1': """flowchart LR
A([Bấm event]):::io --> I[Info: Beat levels / Win first try /<br/>Earn rewards / Fail reset]
I --> J[Tham gia tự động]:::ok""",
'Medal Streak.join.2': """flowchart LR
A([Hết thời gian event]):::io --> R[Nhận thưởng chưa nhận]:::ok --> N([Event mới theo lịch])""",
'Medal Streak.mech.0': """flowchart LR
A([Kết thúc level]):::io --> Q{Thắng lần đầu?}:::q
Q -- Có --> M[+medal × multiplier<br/>multiplier tăng]:::ok
Q -- Thắng sau khi thua --> M2[+medal, multiplier giữ]
Q -- Thua --> R[Multiplier reset]:::bad""",
'Medal Streak.mech.1': """flowchart LR
A([Tổng medal]):::io --> Q{Đủ mốc tiếp?}:::q
Q -- Có --> T{Mốc là chest?}:::q
T -- Có --> C[Mở chest]:::ok
T -- Không --> R[Nhận thưởng]:::ok
C --> G{Mốc cuối?}:::q
R --> G
G -- Có --> GP([Grand Prize]):::ok""",
# ---------------- Road Rush (off)
'Road Rush.join.0': """flowchart LR
A([Level ≥ 35]):::io --> Q{road_rush_enabled_ab = 1?}:::q
Q -- Không (mặc định) --> X([Không hiện]):::bad
Q -- Có --> P[Road Rush has started!]:::ok""",
'Road Rush.join.1': """flowchart LR
A([Bấm Start]):::io --> F[Finding players<br/>100 người cùng level]
F --> S[Stage 1 bắt đầu]:::ok""",
'Road Rush.join.2': """flowchart LR
A([Thua hoặc xong stage 3]):::io --> P[You failed / Congratulations]
P --> T[Next Road Rush will start in…]""",
'Road Rush.mech.0': """flowchart LR
A([Kết thúc level]):::io --> Q{Thắng?}:::q
Q -- Có --> S[+1 bước trong stage]:::ok
Q -- Thua --> F([Thất bại cả thử thách]):::bad
S --> Q2{Đủ level của stage?}:::q
Q2 -- Có --> N[Qua stage]:::ok""",
'Road Rush.mech.1': """flowchart LR
A([Qua stage]):::io --> Q{Stage}:::q
Q -- 1 --> P1[Chia pool 5.000 vàng]:::ok
Q -- 2 --> P2[Chia pool 7.000 vàng]:::ok
Q -- 3 --> P3[Chia pool 10.000 vàng]:::ok""",
# ---------------- Duck Fest (off)
'Duck Fest.join.0': """flowchart LR
A([Level ≥ 70]):::io --> Q{ring_toss_enabled_ab = 1?}:::q
Q -- Không (mặc định) --> X([Không hiện]):::bad
Q -- Có --> P[Duck Fest has started!]:::ok""",
'Duck Fest.join.1': """flowchart LR
A([Bấm Start]):::io --> L[Leaderboard 50 người<br/>bot nhóm Best/Average/Worst]:::ok""",
'Duck Fest.join.2': """flowchart LR
A([Hết event]):::io --> R[Duck Fest Rewards<br/>Tap to Claim]:::ok""",
'Duck Fest.mech.0': """flowchart LR
A([Kết thúc level]):::io --> Q{Thắng lần đầu?}:::q
Q -- Có --> T[+target × multiplier<br/>multiplier tăng]:::ok
Q -- Thua --> R[Multiplier reset<br/>You will lose targets]:::bad""",
'Duck Fest.mech.1': """flowchart LR
A([Hết event]):::io --> R{Hạng trên leaderboard}:::q
R --> G[Thưởng theo hạng<br/>+ Grand Prize]:::ok""",
# ---------------- Sea Race (off)
'Sea Race.join.0': """flowchart LR
A([Level ≥ 60]):::io --> Q{sea_race_enabled_ab = 1?}:::q
Q -- Không (mặc định) --> X([Không hiện]):::bad
Q -- Có --> P[SeaRaceStartPopup]:::ok""",
'Sea Race.join.1': """flowchart LR
A([Bấm Start]):::io --> R[Race 5 người<br/>đích 15 bước]:::ok""",
'Sea Race.join.2': """flowchart LR
A([Hết 72 h lần đầu<br/>96 h lần sau]):::io --> E[Kết thúc, trao thưởng]:::ok""",
'Sea Race.mech.0': """flowchart LR
A([Thắng level]):::io --> S[+1 bước]:::ok
B([Bot]):::io --> F[Về đích sau 20–180 phút]:::bad
S --> Q{Tới bước 15?}:::q
Q -- Có --> W([Về đích]):::ok""",
'Sea Race.mech.1': """flowchart LR
A([Về đích]):::io --> R{Thứ tự về đích 1–5}:::q --> P[Thưởng theo thứ tự<br/>SeaRaceWinPopup]:::ok""",
# ---------------- Fungi Rise (off)
'Fungi Rise.join.0': """flowchart LR
A([Level ≥ 100]):::io --> Q{tree_climb_enabled_ab = 1?}:::q
Q -- Không (mặc định) --> X([Không hiện]):::bad
Q -- Có --> P[Fungi Rise theo lịch tuần]:::ok""",
'Fungi Rise.join.1': """flowchart LR
A([Bấm event]):::io --> I[Info: Beat levels / Climb up /<br/>Earn rewards / Fail = tụt mốc]:::ok""",
'Fungi Rise.join.2': """flowchart LR
A([Hết event]):::io --> R[Fungi Rise Rewards<br/>nhận thưởng chưa nhận]:::ok --> N([Chờ lần sau])""",
'Fungi Rise.mech.0': """flowchart LR
A([Kết thúc level]):::io --> Q{Thắng lần đầu?}:::q
Q -- Có --> U[+1 bước]:::ok
Q -- Thua --> D[Tụt về checkpoint trước]:::bad""",
'Fungi Rise.mech.1': """flowchart LR
A([Tới checkpoint 1–10]):::io --> C[Nhận chest 1–4<br/>vàng / booster / infinite life]:::ok --> Q{Checkpoint 10?}:::q
Q -- Có --> F([FINISHED]):::ok""",
}
