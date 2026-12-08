"""Fill [Game] Core Gameplay.xlsx from teardown data (Parking Loop build 567)."""
import json, csv, sys, datetime
import openpyxl
from gddlib import put, note, img, width, copy_row_style
from flowchart import render, place
from flows_parkingloop import CORE
FLOWDIR = 'flows'

SRC, DST, IMG = sys.argv[1], sys.argv[2], sys.argv[3]
M = json.load(open('main.json')); by = {r['li']: r for r in M}
AB = json.load(open('ab.json')); C = json.load(open('consts.json'))
G = lambda k: C['GameConstants.TOKEN_' + k]
wb = openpyxl.load_workbook(SRC)

# ---------- Edit History
ws = wb['Edit History']
put(ws, 'A2', datetime.date(2026, 11, 16)); ws['A2'].number_format = 'yyyy-mm-dd'
put(ws, 'B2', 'Jemmidk4 (teardown)')
put(ws, 'C2', 'Teardown Parking Loop (com.loop.packedloop) build 567 từ file XAPK')
put(ws, 'D2', 'Điền toàn bộ sheet từ level data, config và metadata IL2CPP. Chưa chơi trên thiết bị: các ô cần quan sát khi chơi ghi "chưa có (cần chơi)". Tag nguồn: [data] config/level đã giải mã · [code] tên class/method/hằng số · [inferred] suy luận.')

# ---------- Core Gameplay
ws = wb['Core Gameplay']
put(ws, 'A5', (
    "Sort-by-color trên một vòng đường bao quanh bãi đỗ.  [inferred từ data + code]\n"
    "1. Hàng chờ (dưới màn hình): 2–4 cột xe màu, mỗi cột sâu 4–7 xe. Chỉ xe đầu cột chạm được; xe ẩn (?) lộ màu khi lên đầu cột.\n"
    "2. Chạm xe đầu cột → xe chạy lên vòng đường (conveyor). Tối đa tl = 5 xe trên đường cùng lúc (PlayfieldData.DefaultTrackLimit = 5; 335/335 level tl = 5). [data][code]\n"
    "3. Bãi đỗ (giữa màn hình): 2–7 làn (slot), mỗi làn có cp chỗ (3–7, chuẩn 5). Làn bắt đầu ĐẦY xe lẫn màu (1.861/1.870 làn có số xe = cp). [data]\n"
    "4. Xe chạy vòng, làn bắt xe đi ngang (UpdateSlotCatching / CatchUnitToSlot); xe có thể bị đẩy ra lại đường (ReturnUnitToConveyorFromSlot, tutorial phase SlotExit). [code]\n"
    "5. Làn chứa đủ cp xe CÙNG MÀU → nổ (SlotBecameUniformCallback → ClearUniformSlot, sfx lane-match). Tổng xe mỗi màu chia hết cho cp ở 259/335 level. [code][data]\n"
    "6. Thắng: bãi sạch → +20 vàng (×3 Hard, ×5 Super Hard), nút X2 Coin (rewarded) từ L10.\n"
    "7. Thua: đường đầy, không làn nào bắt được xe → popup 'Out of Space!' → revive (900 vàng / rewarded / End Game Offer) hoặc mất 1 tim.\n"
    "Vòng meta: thắng → vàng + key Golden Pass + tiến độ event (Bloom Race…) → mua booster / revive → level tiếp (hard ở số tận cùng 4, super hard ở 9)."))
ws.row_dimensions[5].height = 30
for r in range(6, 21): ws.row_dimensions[r].height = 18

ctrl = [
    "Input duy nhất: TAP (InputGameplayController: OnTouchDown/OnTouchUp; không có drag trong gameplay). [code]",
    "Tap xe đầu cột hàng chờ → gửi xe lên đường. Tap xe không phải đầu cột / khi đường đầy → bị từ chối: rung 'Unclickable Unit Shake Sequence' + sfx UnselectableCar_1 (vol 0.3, chống spam 100 ms). [code][data]",
    "Booster: tap icon booster ở thanh dưới → chế độ chọn (Hand: tap xe bất kỳ; Hammer: tap một làn để đẩy xe ra; Shuffle / Extra Capacity: kích hoạt ngay). [data]",
    "Revive popup: giữ màn hình để xem bàn ('Hold to see the board'). [data]",
    "Cài đặt: Music / Sound / Vibration / Notification; Restart & Quit trong level (Quit/Restart mất 1 tim). [data]",
]
for i, t in enumerate(ctrl):
    put(ws, f'A{23+i}', t, wrap=False)

put(ws, 'C31', "Dọn sạch bãi đỗ: mọi làn đã nổ (mỗi lần nổ = cp xe cùng màu) và không còn xe trong hàng chờ / trên đường. Level chuẩn ≈ 45 xe = 9 lượt nổ (trung vị L21–335). [inferred][data]")
win_flow = [
    "1. Xe cuối cùng vào làn → làn đồng màu → pop từng xe (StartUniformSlotPopSequences / RushUniformClearingPop), splash sprite theo màu. [code]",
    "2. Sfx Success Complete (2.56 s); road 'Road Sink Sequence'. [data][code]",
    "3. Level Success page 'LEVEL COMPLETE!': hiện vàng thưởng (20 × hệ số loại level), coin_start (0.96 s) + coin bay (RewardFlightUtil 0.4 s). [data][code]",
    "4. Nút 'X2 Coin' (rewarded LevelSuccessGoldMultiply) từ L10 + nút 'Continue'. [data]",
    "5. Cập nhật tiến độ: streak bar Medal Streak / Bloom Race / Golden Pass key nếu event bật. [code]",
    "6. Interstitial có thể chen sau khi thắng (từ L20, capping 60 s theo interstitial_segment_config_json). [data]",
    "7. Từ L25 (TOKEN_RETURN_TO_MENU_AFTER_SUCCESS_LEVEL) game đưa user về Home sau khi thắng; user IAP về Home từ L11 (return_to_menu_after_success_level_iap). [code][data]",
]
place(ws, 'A35', render(CORE['core.win'], FLOWDIR), 900, 300, text='\n'.join(win_flow))
put(ws, 'A34', 'Flowchart (bản chữ trong comment ô A35):', bold=True, wrap=False)

vals = [(55, 20, 'Vàng gốc mỗi level thắng (level_success_gold_reward_amount = 20). Hiệu quả: Normal 20 · Hard 60 · Super Hard 100. [data]'),
        (56, 20, None), (57, 20, None),
        (58, 1, 'level_gold_multiplier_ab = 1 · hard_… = 3 · super_hard_… = 5 · ultra_hard_… = 5 (user IAP dùng bộ *_iap_ab cùng giá trị). [data]'),
        (59, 3, None), (60, 5, None)]
for r, v, n in vals:
    put(ws, f'C{r}', v)
    if n: put(ws, f'D{r}', n)
put(ws, 'C61', 10); put(ws, 'D61', 'level_success_claim_rewarded_button_unlock_level_id = 10 (X2 Coin). [data]')
put(ws, 'C62', 'chưa có (cần chơi)'); put(ws, 'D62', 'Vị trí nút X2 không có trong config; cần ảnh chụp màn Level Success. [n/a]')

put(ws, 'C67', "Hết chỗ: đường đã có tl = 5 xe đang chạy và không làn nào nhận thêm xe → 'Out of Space!'. Level tính giờ (lt = 60 s, 'Out of Time!') chỉ có trong asset biến thể L1101+_x, tắt bởi level_timer_ab = 0. Key Lock có ảnh fail riêng (Fail_Condition_Lock&Key). [data][code]")
lose_flow = [
    "1. OnAboutToReachTrackLimit: khung đếm track đổi sprite Conveyor_Limit_Red + 'Warning Blink Sequence'. [code]",
    "2. Đường đầy, xe không vào được làn → OnFailed; cột bị khoá rung (LockedColumnFailShake). [code]",
    "3. Popup 'Out of Space!' + 'Hold to see the board'. Lựa chọn: Play On (900 vàng, tăng 1.000 mỗi lần) / rewarded ads (A/B ReviveWithRewarded) / End Game Offer 40% OFF (end_game_offer_ab = 1). [data][code]",
    "4. Revive = 'Empty 2 slots to keep playing' hoặc 'Extra 3 parking lot' (2 biến thể sprite A/B). [data]",
    "5. Từ chối revive → 'Level Failed' + sfx LevelFail (2.47 s) → 'Try Again' (mất 1 tim). Event streak (Medal / Fungi Rise / Road Rush) hiện popup 'You will lose…' trước khi xác nhận. [data]",
]
place(ws, 'A71', render(CORE['core.lose'], FLOWDIR), 900, 300, text='\n'.join(lose_flow))
put(ws, 'A70', 'Flowchart (bản chữ trong comment ô A71):', bold=True, wrap=False)
lv = [(92, G('GOLD_REVIVE_PRICE_START'), 'TOKEN_GOLD_REVIVE_PRICE_START = 900, TOKEN_GOLD_REVIVE_PRICE_INTERVAL = 1000 → 900, 1.900, 2.900… [code]'),
      (93, G('GOLD_REVIVE_PRICE_START') + G('GOLD_REVIVE_PRICE_INTERVAL'), None),
      (94, '2900 (+1000 mỗi lần)', None),
      (95, 'Xoá 2 chỗ (A) / +3 chỗ đỗ (B)', 'LevelRevive_EmptySlots "Empty 2 slots" và sprite "Extra 3 parking lot" (FailOffer_slot_AB). Cùng phần thưởng cho mọi lần. [data]'),
      (96, 'Như lần 1', None), (97, 'Như lần 1', None),
      (98, 'L1 (không thấy gate)', 'Không tìm thấy key/hằng số giới hạn level cho revive. [inferred]'),
      (99, 'không có', 'Không thấy ngưỡng coin ẩn rewarded trong config. [code]'),
      (100, 'chưa có (cần chơi)', 'End Game Offer bật (end_game_offer_ab = 1) nhưng level mở chưa thấy trong config. [data]'),
      (101, 'không giới hạn riêng', 'Chỉ có quota chung rewarded_daily_limit = 99/ngày. [data]'),
      (102, 99, 'rewarded_daily_limit = 99 (dùng chung mọi vị trí rewarded). [data]')]
for r, v, n in lv:
    put(ws, f'C{r}', v)
    if n: put(ws, f'D{r}', n)

# ---------- Core Mechanic
put(ws, 'J4', 'Core loop flowchart', bold=True, wrap=False)
img(ws, 'J5', render(CORE['core.loop'], FLOWDIR), 900, 330, set_row=False)
ws = wb['Core Mechanic']
img(ws, 'A5', f'{IMG}/failpopup.png', 200, 130)
put(ws, 'A13', 'Ảnh trên: sprite thật trong build (Fail_Conditions_image) — bãi đỗ, đường, hàng chỗ +3. Chưa có ảnh chụp gameplay vì chưa chơi trên thiết bị.', wrap=False)
els = [
    ('Hàng chờ (Unit Inventory)', 'car', '2–4 cột xe. Chỉ xe đầu cột chạm được. Cột có thể chứa xe ẩn (u.h), xe khoá (u.l), xe nối (u.cn), generator (u.sg). Trung vị L21+: 18 xe / 3 cột, sâu 6.', 'ui.u[], ui.c[] [data]'),
    ('Xe', 'car', '15 màu (EntityColorTypes Red…Blue). Mỗi màu một sticker (Sticker_Car_<Màu>) và splash riêng.', 'Màu hiển thị theo CarColorConfig [data]'),
    ('Vòng đường (Conveyor)', 'tracklimit', 'Đường một chiều bao quanh bãi. Giới hạn tl = 5 xe; khung đếm chuyển đỏ khi sắp đầy. Booster Extra Capacity tăng giới hạn.', 'pf.tl, DefaultTrackLimit = 5 [data][code]'),
    ('Làn đỗ (Slot / Lane)', 'colored', 'cp chỗ/làn (3–7; chuẩn 5). Bắt đầu đầy, trung bình 3–4 màu/làn. Đủ cp xe cùng màu → nổ.', 'pf.sd[].se, pf.cp [data]'),
    ('Hàng làn đôi (Crossway)', 'double', 'Double Parking: làn hai bên đường (p.y = 1), cp ép về 3 (CrosswayCapacity = 3).', 'pf.ic [data][code]'),
    ('Chỗ thêm khi revive', 'failcond', 'Revive thêm chỗ đỗ: "Empty 2 slots" / "+3 parking lot". Extra slot giá 900 vàng.', 'TOKEN_GOLD_EXTRA_SLOT_PRICE_GOLD = 900 [code]'),
    ('Thanh booster', 'booster_hand', '3 booster live: Extra Capacity (L6), Shuffle (L11), Hand (L15). Có nút khoá "Unlocks at level {0}!".', 'BoostersConfig [data]'),
    ('Top bar', 'coin', 'Level {0}, vàng (ẩn ở L1: GoldBarHiddenLevelId = 1), nút Settings.', '[data][code]'),
]
for i, (n, im, d, k) in enumerate(els):
    r = 5 + i
    put(ws, f'C{r}', n, bold=True); put(ws, f'G{r}', d); put(ws, f'K{r}', k)
    img(ws, f'E{r}', f'{IMG}/{im}.png', 90, 60)
mechs = [
    ('Gửi xe (tap)', 'car', 'Tap xe đầu cột → xe lái lên đường (Conveyor Send Animation, có biến thể Drift). Bị từ chối nếu không phải đầu cột hoặc đường đầy.', 'Conveyor Send Animation; Drift; Turn In Conveyor Animation', '—', 'CarPick_S3C3 0.65 s vol 0.75; pitch +0/2/4/7/9/12 trong 0.4 s'),
    ('Track limit', 'tracklimit', 'Tối đa 5 xe trên đường. Sắp đầy → cảnh báo đỏ.', 'Warning Blink Sequence', 'Conveyor_Limit_Red', '—'),
    ('Xe vào làn', 'colored', 'Làn bắt xe khi xe đi ngang cửa làn (dock point). 7 bộ animation vào làn theo vị trí (SlotEnterAnimationSetTypes).', 'Slot Enter Animation', '—', 'UnitShootSound_withoutBass 0.18 s vol 0.45; ladder 0.8 s'),
    ('Nổ làn (match)', 'colored', 'Làn đủ cp xe cùng màu → pop lần lượt, làn trống lại. Barrier đóng làn sau lần nổ đầu tiên.', 'Uniform slot pop; Foam Sizing Sequence', 'Splash_<Màu> ×15', 'lane-match 2.44 s vol 0.3; ladder 1.2 s'),
    ('Đẩy xe ra khỏi làn', 'booster_hammer', 'Xe rời làn quay lại đường (Slot Exit Animation). Hammer: "Push a car out of a lane".', 'Slot Exit Animation; Hammer Hit sequences', 'Hammer hit particle (≤ 3 s)', '—'),
    ('Thua (Out of Space)', 'failpopup', 'Đường đầy, không làn nhận → fail → revive popup.', 'LockedColumnFailShake', '—', 'LevelFail 2.47 s'),
    ('Thắng', 'coin', 'Bãi sạch → Level Complete + vàng.', 'Road Sink Sequence; RewardFlight 0.4 s', 'Rays, coin frames', 'Success Complete 2.56 s; coin_start 0.96 s; coin 0.26 s'),
]
for i, (n, im, d, a, fx, sfx) in enumerate(mechs):
    r = 16 + i
    put(ws, f'A{r}', n, bold=True); put(ws, f'E{r}', d); put(ws, f'K{r}', a); put(ws, f'L{r}', fx); put(ws, f'M{r}', sfx)
    img(ws, f'C{r}', f'{IMG}/{im}.png', 90, 60)
put(ws, 'A24', 'Nguồn: tên sequence/method [code] (metadata IL2CPP), âm thanh + volume + pitch ladder [data] (FeedbackDatabase). Thời lượng animation chưa đo bằng frame (chưa chơi).', wrap=False)
for col, w in [('K', 28), ('L', 22), ('M', 30), ('G', 18), ('E', 14)]: width(ws, col, w)

# ---------- Booster
ws = wb['Booster']
boosters = [
    ('Extra Capacity', 'booster_extra', 6, 'Tăng giới hạn xe trên đường (track capacity) trong level.', 'Đường đã ở mức tăng / dùng khi sắp thua.', 'Tap icon → dùng ngay (Extra Conveyor Going Sequence).', 'Increase track capacity', 'TOKEN_BOOSTER_DEFAULT_AMOUNT = 3 [inferred]', 'Tích luỹ (kho booster)', 2900, 'không có', '1 [inferred]', 'BoosterPurchaseRewarded (level chưa có)', 'chưa có', '99/ngày (chung)', 'không có', 'Tutorial L6 (power_up_ui_tutorial_ab_extra_conveyor = 6). Loc key dùng nhầm Booster_Glove_* (template cũ).'),
    ('Shuffle', 'booster_shuffle', 11, 'Xáo lại thứ tự xe. Không ngẫu nhiên: BuildShufflePlan → EvaluateShufflePlan trên ProjectedBoard, rút 60 phương án (SmartShuffleDrawCount).', 'Xe nối/khoá: IsUnitShuffleable lọc; xe ẩn giữ trạng thái ẩn (ApplyShuffledHiddenState).', 'Tap icon → popup "Shuffle!" → xe di chuyển (trễ 0.1 s, chạy 0.4 s).', 'Shuffle all cars!', 'TOKEN_BOOSTER_DEFAULT_AMOUNT = 3 [inferred]', 'Tích luỹ', 1900, 'không có', '1 [inferred]', 'BoosterPurchaseRewarded (level chưa có)', 'chưa có', '99/ngày (chung)', 'không có', 'booster_type_shuffle_ab = 1. Tutorial L11.'),
    ('Hand (Select Shooter)', 'booster_hand', 15, 'Chọn bất kỳ xe nào trong hàng chờ để gửi lên đường; các xe phía trước né sang bên rồi trở lại.', 'Xe nối: gửi cả chuỗi (StartHandBoosterChainSend). Fallback trả xe về sau 5 s.', 'Tap icon → tap xe → camera + send sequence.', 'Tap any car to send to the track', 'TOKEN_BOOSTER_DEFAULT_AMOUNT = 3 [inferred]', 'Tích luỹ', 1900, 'không có', '1 [inferred]', 'BoosterPurchaseRewarded (level chưa có)', 'chưa có', '99/ngày (chung)', 'không có', 'Tutorial L15 (power_up_ui_tutorial_ab_select_shooter = 15). Loc key dùng Booster_Magnet_*.'),
    ('Hammer', 'booster_hammer', 'chưa có', 'Đẩy một xe ra khỏi làn (Tap a lane to push a car out!).', 'Không có trong enum BoosterTypes (3 giá trị) → có thể chỉ là phần thưởng.', 'Tap icon → tap làn → Hammer Hit sequences.', 'Push a car out of a lane!', 'chưa có', 'Tích luỹ', 'không bán bằng vàng', 'không có', '—', '—', '—', '—', '—', 'Có trong reward Ladder/Endless/Medal. Trạng thái: reward-only? [inferred]'),
    ('Merge', 'merge', '—', 'Gộp xe cùng màu trong làn ("Merge same color shooters in slots!").', 'Không có controller, không có trong BoosterTypes.', '—', 'Merge same color shooters in slots!', '—', '—', '—', '—', '—', '—', '—', '—', '—', 'DEAD: chỉ còn BoostersConfig + sprite Merge_Shooter [data][code]'),
    ('Magnet', 'magnet', '—', 'Xoá một màu ("Removes a color").', 'Không có controller.', '—', 'Tap on any color you want to remove!', '—', '—', 1900, '—', '—', '—', '—', '—', '—', 'ABSENT: chỉ còn localization Booster_Magnet_* (đang gắn nhầm cho Hand) + TOKEN_BOOSTER_MAGNET_PRICE_GOLD [data][code]'),
]
for i, b in enumerate(boosters):
    r = 3 + i
    copy_row_style(ws, 3, r, 19)
    (n, im, lv, det, edge, act, txt, bonus, acc, p1, p3, amt, rwlv, rwl, rwd, thr, nt) = b
    for col, v in zip('ACDEFGHIJKLMNOPS', [n, lv, det, edge, act, txt, bonus, acc, p1, p3, amt, rwlv, rwl, rwd, thr, nt]):
        put(ws, f'{col}{r}', v)
    put(ws, f'Q{r}', {'Extra Capacity': 'Increase track capacity', 'Shuffle': 'Shuffle all cars!', 'Hand (Select Shooter)': 'Send any car', 'Hammer': 'Push a car out of a lane!', 'Merge': 'Merge same color shooters in slots!', 'Magnet': 'Removes a color'}[n])
    put(ws, f'R{r}', 'BoostersConfig / GameConstants [data][code]')
    img(ws, f'B{r}', f'{IMG}/{im}.png', 80, 70)
put(ws, 'A10', 'Merge ("Merge same color shooters in slots!") có config + sprite nhưng không có controller/enum → dead. Magnet ("Removes a color", 1.900) chỉ còn localization + hằng số giá → absent. Giá: TOKEN_BOOSTER_*_PRICE_GOLD [code]; mở khoá: power_up_ui_tutorial_ab_* [data].', wrap=False)

# ---------- Blocker
ws = wb['Blocker']
B = [
    ('Hidden Car', 'hidden', 'Xe trong hàng chờ / làn bị che "?"', 10, 'Lộ màu khi xe lên hàng đầu ("Colors reveal in the front row")', 'Shuffle giữ trạng thái ẩn; Hand chọn được xe ẩn', 'Kết hợp mọi blocker (155 level)', 'Gián tiếp', 'Có', 'HiddenShooter sprite "?"', '—', '—', 'Colors reveal in the front row', 'u.h, se.h (xe ẩn trong làn từ L7)'),
    ('Garage', 'garage', 'Làn đóng, cần đúng màu để mở', 15, 'Match required color to open (làn t = 1, lc = màu khoá)', 'Hammer không mở garage [inferred]', 'Hay đi cùng Hidden Car', 'Gián tiếp (mất 1 làn)', 'Có', 'Garage Go Down Sequence', '—', '—', 'Match required color to open', 'pf.sd[].t, lc'),
    ('Connected Cars', 'connected', 'Hai xe nối, ra đường cùng lúc', 30, 'Tự tách khi bị chặn ở đầu cột (TryAutoDisconnectFrontChains)', 'Hand gửi cả chuỗi', 'Có thể ẩn (Connected_Hidden_Shooter)', 'Có (chiếm 2 chỗ track)', 'Có', 'ConnectorController (snap 0.35)', '—', '—', 'They hit the road together!', 'u.cn'),
    ('Barrier', 'barrier', 'Làn đóng vĩnh viễn sau 1 lần nổ', 50, 'Không gỡ — làn dùng 1 lần', '—', 'Hay đi cùng Colored Lane', 'Gián tiếp (giảm số làn)', 'Có', 'Road Blocker Sequence / Open', 'Hydraulic bollard', '—', 'Closes for good after one match', 'sot 1'),
    ('Colored Lane', 'colored', 'Làn chỉ nhận một màu', 70, 'Không gỡ', '—', 'Dùng nhiều nhất: 162/335 level', 'Gián tiếp', 'Có', 'ColoredLaneSprite theo màu', '—', '—', 'Only takes cars of its own color', 'sot 2, lc'),
    ('Key Lock', 'keylock', 'Xe cầm chìa trong làn mở xe bị khoá ở hàng chờ', 100, 'Giải phóng xe có chìa (se.k)', '—', 'Có ảnh fail riêng', 'Có (fail condition riêng)', 'Có', 'Key flight tween, key stack', 'Lock break particle', '—', 'Free the key to open the lock', 'se.k + u.l'),
    ('Iced Lane', 'colored', 'Làn đóng băng, phá bằng số lần nổ làn khác', 150, 'Nổ N làn khác (ic = số lần)', '—', '—', 'Gián tiếp', 'Có', 'IcedLaneSizeConfig (6 cỡ)', '—', 'BoxBreak 0.07 s [inferred]', 'Clear lanes to break the ice', 'sot 3, ic (tối đa 99)'),
    ('Double Parking', 'double', 'Làn hai bên đường', 200, 'Không gỡ', '—', '—', 'Không', '—', '7 bộ anim vào làn', '—', '—', 'Park on both sides of the road', 'pf.ic, p.y = 1, cp = 3'),
    ('Elevator', 'elevator', 'Làn nhiều tầng, tầng sau đi lên khi làn nổ', 250, 'Nổ hết các tầng', '—', '—', 'Gián tiếp', 'Có', 'Door Open → Units Go Up (+Shake), Barrier Open/Close', '—', '—', 'Clear the lanes to lift new cars', 'elid, elv[] (≤ 9 tầng)'),
    ('Car Generator', 'generator', 'Cột tự sinh xe mỗi lượt', 300, 'Hết số xe sinh (sg)', '—', '—', 'Có (hàng chờ dài thêm)', 'Có', 'car_generator sprite', '—', '—', 'Releases a new car with every move', 'u.sg (≤ 9)'),
    ('Curtain', 'curtain', 'Rèm che làn, mở bằng cách thu đủ sơn', 'Chưa dùng (asset L887–889, L40_z)', 'Collect paints to open the curtain', '—', '—', 'Gián tiếp', 'Có', 'Curtain Counter / Disappear / Object Go To Curtain', '—', '—', 'Collect paints to open the curtain', 'sot 4, cd.coc, cd.v'),
]
uses = {'Hidden Car': 'hidden_cars', 'Garage': 'locked_lanes', 'Connected Cars': 'connected_cars', 'Barrier': 'barrier_lanes', 'Colored Lane': 'colored_lanes', 'Key Lock': 'locked_cars', 'Iced Lane': 'iced_lanes', 'Double Parking': 'pf_ic', 'Elevator': 'elevators', 'Car Generator': 'generators'}
for i, b in enumerate(B):
    r = 3 + i
    copy_row_style(ws, 3, r, 15)
    (n, im, idea, lv, rm, bi, oi, lose, rv, an, fx, sfx, desc, key) = b
    for col, v in zip('ABCDEFGHIJKLM', [i + 1, n, idea, lv, rm, bi, oi, lose, rv, an, fx, sfx, desc]):
        put(ws, f'{col}{r}', v)
    k = uses.get(n)
    cnt = sum(1 for x in M if x[k]) if k else 0
    put(ws, f'O{r}', f'Field: {key}. Dùng ở {cnt}/335 level chính. Mô tả = ObstacleConfig [data]; anim = tên sequence [code].')
    img(ws, f'N{r}', f'{IMG}/{im}.png', 100, 70)
width(ws, 'N', 16); width(ws, 'O', 40)

# ---------- Heart
ws = wb['Heart']
for _c in 'CDEFGH': width(ws, _c, 17)
place(ws, 'C9', render(CORE['core.heart.start'], FLOWDIR), 760, 240, text='Vào level trừ trước 1 tim (TOKEN_LIFE_CONSUME_AMOUNT_PER_LEVEL = 1); hết tim → popup "More Lives?" (Next life in, Refill Lives 900 vàng, rewarded +1 từ L10). Infinite Life bỏ qua kiểm tra. [code][data]')
place(ws, 'C10', render(CORE['core.heart.retry'], FLOWDIR), 760, 240, text='Restart/Quit trong level: "You will lose 1 life!"; thắng thì không mất tim. [data]')
place(ws, 'C11', render(CORE['core.heart.home'], FLOWDIR), 760, 240, text='Life bar ở Home: số tim / "Full" / đếm ngược "Next life in". Notification khi đầy tim: "Ready, set… PARK! Your lives are back". [data]')
put(ws, 'H16', G('LIFE_MAX_AMOUNT')); put(ws, 'H17', 8)
note(ws, 'H17', 'Golden Pass premium: "8 lives instead of 5" (localization).')
put(ws, 'C18', '- Thua level không revive\n- Quit/Restart giữa level ("You will lose 1 life!")\n- Không trừ khi thắng. [data]')
put(ws, 'C19', f'Mỗi {G("LIFE_UNIT_FILL_SECONDS")//60} phút hồi 1 tim khi dưới max (TOKEN_LIFE_UNIT_FILL_SECONDS = {G("LIFE_UNIT_FILL_SECONDS")}). [code]')
put(ws, 'H19', G('LIFE_UNIT_FILL_SECONDS') // 60)
put(ws, 'C20', f'Xem rewarded +{G("LIFE_GAIN_AMOUNT_WITH_REWARDED_VIDEO")} tim, mở từ L{AB["life_rewarded_unlock_level_id"]}; quota chung {AB["rewarded_daily_limit"]}/ngày. Không thấy ngưỡng coin ẩn rewarded. [code][data]')
put(ws, 'H20', AB['rewarded_daily_limit']); put(ws, 'H21', 'không có')
put(ws, 'C22', f'Refill {G("LIFE_DAILY_PURCHASE_WITH_GOLD_REWARD_AMOUNT")} tim bằng {G("LIFE_DAILY_PURCHASE_WITH_GOLD_PRICE_START")} vàng, tối đa {G("LIFE_DAILY_PURCHASE_COUNT")} lần/ngày. [code]')
put(ws, 'H22', G('LIFE_DAILY_PURCHASE_WITH_GOLD_PRICE_START')); put(ws, 'H23', G('LIFE_DAILY_PURCHASE_WITH_GOLD_REWARD_AMOUNT'))
put(ws, 'C24', f'Infinite Life (phút/giây) từ Shop (1h/2h/6h/12h/18h), Golden Pass, Medal Streak, Endless Treasure (900–7.200 s), quà tặng {AB["gift_infinite_life_seconds"]} s. [data]')
put(ws, 'G24', 'gift_infinite_life_seconds'); put(ws, 'H24', AB['gift_infinite_life_seconds'])
put(ws, 'C25', 'Popup Quit: "Are You Sure? You will lose 1 life!"; popup event "You will lose your streak" trước khi thua. [data]')
img(ws, 'B16', f'{IMG}/heart.png', 60, 50)

# ---------- Tutorial
ws = wb['Tutorial']
T = [
    ('Core', 1, 'Dạy chạm xe → xe vào làn', 'Vào L1', 'Beginning → SlotEnter → SlotExit (GameplayTutorialPhaseTypes)', 'Tap xe đầu cột', 'Không', 'chưa có (cần chơi)', '"Pick a shooter and start clearing boxes!" / "The shooter has remaining ammo. You can use it!" (text template cũ)', 'FirstTryStart → FirstTryEnd → Level1Complete → Level2Start… (AnalyticsFunnelEventTypes)'),
    ('Booster Extra Capacity', 6, 'Giới thiệu booster', 'Bắt đầu L6', 'PowerupTutorialPopup', 'Tap icon booster', 'Có', 'chưa có (cần chơi)', 'Increase track capacity', 'chưa có'),
    ('Hidden Car', 10, 'Giới thiệu xe ẩn', 'Bắt đầu L10', 'NewObstacleTutorialPage + Hidden_Car_Unlock_Screen', 'Đóng popup', 'Có', 'chưa có (cần chơi)', 'Colors reveal in the front row', 'chưa có'),
    ('Booster Shuffle', 11, 'Giới thiệu booster', 'Bắt đầu L11', 'PowerupTutorialPopup', 'Tap icon', 'Có', 'chưa có (cần chơi)', 'Shuffle all cars!', 'chưa có'),
    ('Garage', 15, 'Obstacle mới', 'Bắt đầu L15', 'NewObstacleTutorialPage', 'Đóng popup', 'Có', 'chưa có (cần chơi)', 'Match required color to open', 'chưa có'),
    ('Booster Hand', 15, 'Giới thiệu booster', 'Bắt đầu L15', 'PowerupTutorialPopup', 'Tap icon → tap xe', 'Có', 'chưa có (cần chơi)', 'Tap any car to send to the track', 'chưa có'),
    ('Connected Cars', 30, 'Obstacle mới', 'Bắt đầu L30', 'NewObstacleTutorialPage', 'Đóng popup', 'Có', 'chưa có (cần chơi)', 'They hit the road together!', 'chưa có'),
    ('Barrier', 50, 'Obstacle mới', 'Bắt đầu L50', 'NewObstacleTutorialPage', 'Đóng popup', 'Có', 'chưa có (cần chơi)', 'Closes for good after one match', 'chưa có'),
    ('Colored Lane', 70, 'Obstacle mới', 'Bắt đầu L70', 'NewObstacleTutorialPage', 'Đóng popup', 'Có', 'chưa có (cần chơi)', 'Only takes cars of its own color', 'chưa có'),
    ('Key Lock', 100, 'Obstacle mới', 'Bắt đầu L100', 'NewObstacleTutorialPage', 'Đóng popup', 'Có', 'chưa có (cần chơi)', 'Free the key to open the lock', 'chưa có'),
    ('Iced Lane', 150, 'Obstacle mới', 'Bắt đầu L150', 'NewObstacleTutorialPage', 'Đóng popup', 'Có', 'chưa có (cần chơi)', 'Clear lanes to break the ice', 'chưa có'),
    ('Double Parking', 200, 'Obstacle mới', 'Bắt đầu L200', 'NewObstacleTutorialPage', 'Đóng popup', 'Có', 'chưa có (cần chơi)', 'Park on both sides of the road', 'chưa có'),
    ('Elevator', 250, 'Obstacle mới', 'Bắt đầu L250', 'NewObstacleTutorialPage', 'Đóng popup', 'Có', 'chưa có (cần chơi)', 'Clear the lanes to lift new cars', 'chưa có'),
    ('Car Generator', 300, 'Obstacle mới', 'Bắt đầu L300', 'NewObstacleTutorialPage', 'Đóng popup', 'Có', 'chưa có (cần chơi)', 'Releases a new car with every move', 'chưa có'),
]
ws.unmerge_cells('A9:A12')
for i, t in enumerate(T):
    r = 2 + i
    copy_row_style(ws, 2, r, 10)
    for col, v in zip('ABCDEFGHIJ', t):
        put(ws, f'{col}{r}', v)
put(ws, 'A17', 'Level trigger: power_up_ui_tutorial_ab_* [data] và level intro obstacle [data]. Step/Action/Popup: tên class [code]. Force tap và tracking chi tiết cần chơi.', wrap=False)

# ---------- Progression
ws = wb['Progression']
intro = {10: 'Hidden Car', 15: 'Garage', 30: 'Connected Cars', 50: 'Barrier', 70: 'Colored Lane', 100: 'Key Lock', 150: 'Iced Lane', 200: 'Double Parking', 250: 'Elevator', 300: 'Car Generator'}
feat = {1: 'Lives, Profile', 6: 'Booster Extra Capacity', 8: 'Rate Us (mỗi 30 level)', 10: 'Rewarded: X2 Coin, +1 Life', 11: 'Booster Shuffle; Welcome Offer', 15: 'Booster Hand', 20: 'Daily gift', 25: 'Golden Pass; về Home sau mỗi level thắng', 335: 'Hết level mới → repeat pool L100–335'}
ev = {23: 'Hidden Treasure (Ladder Offer), Endless Treasure', 25: 'Bloom Race (Streak Race)', 30: 'Medal Streak (OFF)', 35: 'Road Rush (OFF)', 60: 'Sea Race (OFF)', 70: 'Duck Fest (OFF)', 100: 'Fungi Rise (OFF)'}
mon = {11: 'Welcome Offer 90% OFF (24 h)', 20: 'Interstitial bắt đầu (60 s); No-Ads offer (24 h)', 23: 'Ladder Offer IAP 6 tier; Endless Treasure IAP 5 tier', 25: 'Golden Pass premium', 29: 'interstitial_min_level (key cũ) = 29'}
rc = {6, 11, 15, 8, 10, 11, 20, 23, 25, 29, 30, 35, 60, 70, 100}
for li in range(1, 336):
    r = li + 2
    r_ = by[li]
    mech = intro.get(li, '')
    if r_['diff'] == 1: mech = (mech + '; ' if mech else '') + 'HARD'
    if r_['diff'] == 2: mech = (mech + '; ' if mech else '') + 'SUPER HARD'
    if li == 5: mech = 'cp lên 5 (5 chỗ/làn)'
    if li == 12: mech = 'cp 6 lần đầu'
    if li == 7: mech = 'Xe ẩn trong làn (se.h)'
    for col, d in (('B', mech), ('C', feat.get(li, '')), ('D', ev.get(li, '')), ('E', mon.get(li, ''))):
        if d: put(ws, f'{col}{r}', d, wrap=False)
    put(ws, f'A{r}', li)
    put(ws, f'F{r}', li in rc)
put(ws, 'B340', 'Nguồn: level JSON (ld, obstacle) [data]; unlock level từ ABTestingConfig / GameConstants [data][code]. F = mốc do remote config quyết định. OFF = feature có trong build nhưng *_enabled_ab = 0.', wrap=False)
wb.save(DST)
print('core ok')
