"""Fill [Game] Resource Order.xlsx and [Game] Quy chuẩn GDD.xlsx."""
import sys, datetime, json, re
import openpyxl
from gddlib import put, img, width, copy_row_style, note, table_rows

RO_SRC, RO_DST, QC_SRC, QC_DST, IMG = sys.argv[1:6]
D = datetime.date(2026, 11, 16)
wb = openpyxl.load_workbook(RO_SRC)

ws = wb['Overview']
tasks = [('GD', 'Element Order: xe 15 màu, đường vòng, làn đỗ, obstacle 3D (tham khảo Parking Loop)'), ('GD', 'Screen Order: 15 màn hình chính (Home, Gameplay, Win, Fail/Revive, Shop, event…)'),
         ('GD', 'Booster Order: 3 booster live + Hammer'), ('GD', 'Blocker Order: 11 obstacle'), ('Dev', 'AnimFX Order: 30 sequence gameplay/UI'), ('GD', 'SoundFX Order: 14 clip + pitch ladder')]
for i, (pos, t) in enumerate(tasks):
    r = 2 + i
    put(ws, f'B{r}', D); ws[f'B{r}'].number_format = 'yyyy-mm-dd'
    put(ws, f'C{r}', 'Teardown (tham khảo)'); put(ws, f'D{r}', pos); put(ws, f'E{r}', t); put(ws, f'F{r}', 'Ref'); put(ws, f'G{r}', 'Không áp dụng (tài liệu tham khảo)')

ws = wb['Artstyle']
art = ['3D casual "toy-like": xe bo tròn, viền đen dày (outline), bóng mềm. Shader Toony Colors Pro 2 + QuickOutline; URP + post (Bloom, Vignette, Color Adjustments). [data]',
       'Casual / puzzle, mọi lứa tuổi (Google Play 3+, App Store 13+). Thông điệp: "satisfying puzzle", "Ready, set… PARK!". [data]',
       'Nền asphalt xám-tím (#3F4766-ish), vạch đường trắng; 15 màu xe bão hoà cao (Red, Yellow, Turquoise, Light Blue, Green, Brown, Lavender, Pink, Orange, Black, Purple, Magenta, White, Cream, Blue); UI xanh dương/tím, nút xanh lá/đỏ. [data]',
       'Toon shading phẳng 2–3 tông, gradient nhẹ, specular trắng nhỏ; sticker màu trên nóc xe (Sticker_Car_<Màu>); UI 2D vector bo góc lớn + đổ bóng dưới. [data]',
       'Không có file Figma — tham chiếu sprite UI trong build (popup, shop, event). [n/a]',
       'Mỗi màu xe = một màu sticker + một màu splash khi nổ làn; obstacle có màn "New obstacle" riêng với ảnh minh hoạ 3D; text tiếng Anh/Nhật/Thổ Nhĩ Kỳ (Unity Localization). [data]']
for i, t in enumerate(art):
    put(ws, f'C{2+i}', t)
img(ws, 'D2', f'{IMG}/car.png', 90, 70); img(ws, 'D5', f'{IMG}/failpopup.png', 160, 100)

ws = wb['Element Order']
els = [('Xe (Car)', '3D, 15 màu, sticker trên nóc, mesh car.005/car.007', 'car'), ('Xe ẩn', 'Xe tím phủ dấu "?"', 'hidden'), ('Xe nối', 'Hai xe nối bằng thanh', 'connected'),
       ('Đường vòng', 'Asphalt + vạch giữa (RoadMiddleDashes), góc đường, lối ra (Road_Exit)', 'tracklimit'), ('Làn đỗ', 'Slot 2D bo góc, dấu kẻ', 'colored'),
       ('Garage', 'Mái vòm xanh lam', 'garage'), ('Barrier', 'Cột thuỷ lực sọc vàng-đen (Parking_Barrier, Hydraulic_Bollard)', 'barrier'), ('Key & Lock', 'Khoá vàng + chìa (Lock_Circular, Key_Mesh)', 'keylock'),
       ('Elevator', 'Thang nâng tím', 'elevator'), ('Car Generator', 'Hộp sinh xe (Shooter_GEnerator_M)', 'generator'), ('Curtain', 'Vải trắng phủ xe', 'curtain'),
       ('Double Parking', 'Bãi đôi hai bên đường', 'double'), ('Môi trường', 'Env_Buildings 01–03, Grass_Left/Right, Curb, Floor, front_plant', None)]
for i, (n, d, im) in enumerate(els):
    r = 2 + i
    copy_row_style(ws, 2, r, 6)
    put(ws, f'A{r}', i + 1); put(ws, f'B{r}', n); put(ws, f'C{r}', d); put(ws, f'E{r}', 'Tên asset trong build [data]'); put(ws, f'F{r}', 'Done')
    if im: img(ws, f'D{r}', f'{IMG}/{im}.png', 100, 70)
    else: put(ws, f'D{r}', 'Sprite môi trường (không trích ảnh)')
note(ws, 'F1', 'Status "Done" = asset đã có trong game tham khảo, không phải task của dự án.')

ws = wb['Screen Order']
inv = json.load(open('inventory.json'))
PAGES = next(c['items'] for c in inv['categories'] if c['name'].startswith('screens'))
SEQS = next(c['items'] for c in inv['categories'] if c['name'] == 'anim sequences')
CLIPS = next(c['items'] for c in inv['categories'] if c['name'] == 'animation clips')
KNOWN = {
 'MainMenuPage': ('Home', 'Nút Play "Level {0}", life bar, gold bar, thanh event bên cạnh, tab Shop / Home / Team', 'MainMenu_*', 'failcond'),
 'LevelSuccessPage': ('Level Complete', '"LEVEL COMPLETE!", vàng thưởng, X2 Coin (rewarded), Continue, streak bar event', 'LevelSuccess_*', None),
 'LevelRevivePopup': ('Out of Space (Revive)', 'Ảnh bàn +3, Play On 900, Fail Offer 40% OFF, "Hold to see the board"', 'LevelRevive_*, EndGameOffer_*', 'failpopup'),
 'LevelFailPopup': ('Level Failed', '"Level Failed", Try Again', 'LevelFail_*', None),
 'ShopPage': ('Shop', 'Coin pack 1–6, bundle Beginner→Champion, No Ads, Infinite Life 1h–18h, Golden Pass', 'Shop_*', None),
 'ShopMenuPage': ('Shop (tab menu)', 'Shop dạng tab ở Home', 'Shop_*', None),
 'PurchaseLifePopup': ('More Lives', 'Next life in, Refill Lives (900), rewarded +1', 'PurchaseLife_*', None),
 'GameplaySettingsPopup': ('Settings (trong level)', 'Music, Sound, Vibration, Home', 'GameplaySettings_*', None),
 'MenuSettingsPopup': ('Settings (Home)', 'Music, Sound, Vibration, Notification, Support, Privacy, Terms, Restore Purchases', 'MenuSettings_*', None),
 'LevelQuitPopup': ('Quit level', '"Are You Sure? You will lose 1 life!" Quit / Restart', 'LevelQuit_*', None),
 'RestartPopup': ('Restart level', 'Xác nhận chơi lại (mất 1 tim)', 'LevelQuit_*', None),
 'GoldenPassPage': ('Golden Pass', 'Free/Premium track, Bonus Bank, Activate', 'GoldenPassPage_*', 'gp_icon'),
 'NewObstacleTutorialPage': ('New Obstacle', 'Ảnh minh hoạ obstacle + mô tả 1 dòng', 'ObstacleConfig', 'garage'),
 'PowerupTutorialPopup': ('Booster tutorial', 'Giới thiệu booster khi mở', 'Booster_*', 'booster_extra'),
 'ProfilePopup': ('Profile', 'Avatar (15), Frame (8), tên', 'Profile_*', None),
 'RemoveAdsPage': ('Remove Ads', 'Remove interstitial ads / Keep rewarding ads', 'RemoveAds_*', 'noads'),
 'RateUsPopup': ('Rate Us', 'Do you like our game? Rate Now', 'RateUs_*', None),
 'LadderOfferProgressPage': ('Hidden Treasure', 'Thang 6 bậc, "Claim the previous one"', 'LadderOffer_*', 'ladder'),
 'EndlessTreasurePopup': ('Endless Treasure', 'Chuỗi gói free/IAP', 'EndlessTreasure_*', 'endless'),
 'WelcomeOfferPopup': ('Welcome Offer', '90% OFF, one-time, 24 h', 'WelcomeOffer_*', None),
 'StreakRaceProgressPage': ('Bloom Race', 'Race 5 người, chest hạng 1–3', 'TankRace_*', 'bloom'),
}
def friendly(c):
    for pre, ev in (('StreakRace', 'Bloom Race'), ('RiverRush', 'Road Rush'), ('RingToss', 'Duck Fest'), ('SeaRace', 'Sea Race'), ('TreeClimb', 'Fungi Rise'), ('MedalStreak', 'Medal Streak'), ('GoldenPass', 'Golden Pass')):
        if c.startswith(pre): return f'{ev} – ' + re.sub(r'(Popup|Page|PopupController|Controller)$', '', c[len(pre):]).strip() or ev
    return re.sub(r'(?<!^)(?=[A-Z])', ' ', re.sub(r'(PopupController|Popup|Page)$', '', c))
rows = table_rows(ws, 2, 2, len(PAGES), 9)
for i, (r, c) in enumerate(zip(rows, PAGES)):
    n, d, t, im = KNOWN.get(c, (friendly(c), 'Popup/page có trong build; nội dung theo key localization cùng tên nhóm, chi tiết bố cục cần ảnh chụp', 'chưa có', None))
    put(ws, f'A{r}', i + 1); put(ws, f'B{r}', f'{n} ({c})'); put(ws, f'C{r}', 'Giữ như reference'); put(ws, f'D{r}', d); put(ws, f'E{r}', t)
    if im: img(ws, f'F{r}', f'{IMG}/{im}.png', 120, 80)
    else: put(ws, f'F{r}', 'Chưa có ảnh chụp (cần chơi)')
    put(ws, f'H{r}', 'Tên class UI [code]; text = key localization [data]'); put(ws, f'I{r}', 'Done')

ws = wb['Booster']
bs = [('Extra Capacity', 'booster_extra', 'Tăng giới hạn xe trên đường (track capacity)', '2D icon', 'Extra_Track_limit_booster(+_shop)', 'Done'),
      ('Shuffle', 'booster_shuffle', 'Xáo xe theo kế hoạch chấm điểm (smart shuffle)', '2D icon', 'Shuffle, Shuffle_256, Shuffle_Passive', 'Done'),
      ('Hand', 'booster_hand', 'Chọn xe bất kỳ để gửi lên đường', '2D icon', 'Hand, Hand_Passive', 'Done'),
      ('Hammer', 'booster_hammer', 'Đẩy 1 xe ra khỏi làn', '2D icon + 3D mesh', 'Booster_Hammer, "hammer high poly"', 'Done'),
      ('Merge', 'merge', 'Gộp xe cùng màu trong làn — DEAD (không có controller)', '2D icon', 'Merge_Shooter, Merge_Shooter_Passive', 'Backlog'),
      ('Magnet', 'magnet', 'Xoá một màu — ABSENT (chỉ còn text + giá)', '2D', 'Obstacle_Magnet', 'Backlog')]
for i, (r, (n, im, d, t, a, st)) in enumerate(zip(table_rows(ws, 2, 2, len(bs), 7), bs)):
    put(ws, f'A{r}', i + 1); put(ws, f'B{r}', n); put(ws, f'D{r}', d); put(ws, f'E{r}', t); put(ws, f'F{r}', a); put(ws, f'G{r}', st)
    img(ws, f'C{r}', f'{IMG}/{im}.png', 70, 60)
ws = wb['Blocker']
bl = [('Hidden Car', 'hidden', 'Lộ màu ở hàng đầu'), ('Garage', 'garage', 'Mở khi đúng màu'), ('Connected Cars', 'connected', 'Ra đường cùng nhau'), ('Barrier', 'barrier', 'Đóng sau 1 lần nổ'),
      ('Colored Lane', 'colored', 'Chỉ nhận 1 màu'), ('Key Lock', 'keylock', 'Chìa mở khoá'), ('Iced Lane', None, 'Nổ làn khác để phá băng'), ('Double Parking', 'double', 'Đỗ hai bên đường'),
      ('Elevator', 'elevator', 'Nâng xe mới khi làn nổ'), ('Car Generator', 'generator', 'Sinh xe mỗi lượt'), ('Curtain', 'curtain', 'Thu sơn để mở rèm')]
for i, (r, (n, im, d)) in enumerate(zip(table_rows(ws, 2, 2, len(bl), 7), bl)):
    put(ws, f'A{r}', i + 1); put(ws, f'B{r}', n); put(ws, f'D{r}', d); put(ws, f'E{r}', '3D + 2D unlock screen'); put(ws, f'F{r}', f'{n} unlock screen sprite'); put(ws, f'G{r}', 'Done')
    if im: img(ws, f'C{r}', f'{IMG}/{im}.png', 90, 60)
    else: put(ws, f'C{r}', 'Không tìm thấy sprite riêng')
width(ws, 'C', 15)

ws = wb['AnimFX Order']
SEQ_DESC = {'Conveyor Send Animation': ('Gameplay', 'Xe từ hàng chờ lái lên đường (có biến thể Drift)'), 'Turn In Conveyor Animation': ('Gameplay', 'Xe vào cua trên đường'),
 'Slot Enter Animation': ('Gameplay', 'Xe vào làn, 7 bộ theo vị trí làn'), 'Slot Exit Animation': ('Gameplay', 'Xe rời làn ra đường'),
 'Slot Cross Entering Sequence': ('Gameplay', 'Xe vào làn bên kia đường (Double Parking)'), 'Slot Direct Entering Sequence': ('Gameplay', 'Xe vào thẳng làn'),
 'Unclickable Unit Shake Sequence': ('Gameplay', 'Rung khi tap xe không hợp lệ'), 'Warning Blink Sequence': ('Gameplay', 'Đếm track nhấp nháy đỏ'), 'Seat Appear Sequence': ('Gameplay', 'Hàng chờ xuất hiện'),
 'Road Land Sequence': ('Gameplay', 'Đường hạ xuống khi vào level'), 'Road Sink Sequence': ('Gameplay', 'Đường chìm khi thắng'), 'Foam Sizing Sequence': ('Gameplay', 'Bọt/splash co giãn khi nổ làn'),
 'Idle Sequence': ('Gameplay', 'Chuyển động chờ'), 'Sign Shake Sequence': ('Gameplay', 'Biển báo rung'), 'Cone Appearance Sequence': ('Gameplay', 'Cọc giao thông xuất hiện'),
 'Garage Go Down Sequence': ('Blocker', 'Garage hạ khi mở'), 'Road Blocker Sequence': ('Blocker', 'Barrier đóng'), 'Road Blocker Open Sequence': ('Blocker', 'Barrier mở'),
 'Elevator Door Open Sequence': ('Blocker', 'Cửa thang nâng mở'), 'Elevator Units Go Up Sequence': ('Blocker', 'Xe tầng sau đi lên'), 'Elevator Units Go Up Shake Sequence': ('Blocker', 'Rung khi xe đi lên'),
 'Elevator Barrier Open Sequence': ('Blocker', 'Thanh chắn elevator mở'), 'Elevator Barrier Close Sequence': ('Blocker', 'Thanh chắn elevator đóng'), 'Elevator Disappear Sequence': ('Blocker', 'Elevator biến mất khi hết tầng'),
 'Colored Lane Go Original From Elevator Sequence': ('Blocker', 'Làn màu trở lại sau elevator'), 'Curtain Counter Sequence': ('Blocker', 'Bộ đếm sơn của rèm'), 'Curtain Disappear Sequence': ('Blocker', 'Rèm biến mất'),
 'Curtain Object Go To Curtain Sequence': ('Blocker', 'Sơn bay vào rèm'), 'Curtain Object Sprite Pop Sequence': ('Blocker', 'Sprite sơn nảy'),
 'Hammer Hit The Unit Sequence': ('Booster', 'Hammer đập xe'), 'Unit Hammer Hit Me Ready Sequence': ('Booster', 'Xe sẵn sàng bị đập'), 'Unit Hammer Hit Me Ready Continues Sequence': ('Booster', 'Giữ trạng thái sẵn sàng'),
 'Unit Hammer Hit Me Ready Reverse Sequence': ('Booster', 'Huỷ trạng thái sẵn sàng'), 'Unit Hammer Hit Me Ready End Sequence': ('Booster', 'Kết thúc'),
 'Hand Booster Camera Sequence': ('Booster', 'Camera khi dùng Hand'), 'Hand Booster Send Sequence': ('Booster', 'Gửi xe bằng Hand'), 'Extra Conveyor Going Sequence': ('Booster', 'Mở rộng track'),
 'Revive Barrier Sequence': ('UI', 'Thêm chỗ khi revive'), 'Button Click Sequence': ('UI', 'Nút nảy khi bấm'), 'Profile Sink Sequence': ('UI', 'Avatar chìm/hiện')}
ALL = [(s, *SEQ_DESC.get(s, ('Gameplay', 'Sequence có trong build')), 'Dev', 'DOTween sequence [code]') for s in SEQS] + \
      [(c, 'UI', 'AnimationClip (Animator UI/FX)', '2D', 'AnimationClip [data]') for c in CLIPS] + \
      [('Uniform slot pop + Splash_<Màu>', 'Gameplay', 'Làn đồng màu nổ từng xe + splash 15 màu', '2D', 'StartUniformSlotPopSequences [code], Splash sprites [data]'),
       ('Shuffle move', 'Booster', 'Trễ 0.1 s, chạy 0.4 s', 'Dev', 'ShuffleMoveDelay/Duration [code]'), ('RewardFlight', 'UI', 'Coin bay 0.4 s, scale khi tới 0.4', 'Dev', 'RewardFlightUtil [code]')]
for i, (r, (n, t, d, a, src)) in enumerate(zip(table_rows(ws, 2, 2, len(ALL), 7), ALL)):
    put(ws, f'A{r}', i + 1); put(ws, f'B{r}', n); put(ws, f'C{r}', t); put(ws, f'D{r}', d); put(ws, f'E{r}', src); put(ws, f'F{r}', a); put(ws, f'G{r}', 'Done')


ws = wb['SoundFX Order']
sfx = [('Tap xe hợp lệ', 'Gameplay', 'Pitch +0/2/4/7/9/12 semitone khi tap liên tiếp trong 0.4 s; vol 0.75; chống spam 80 ms', 'CarPick_S3C3 (0.65 s)'),
       ('Tap không hợp lệ', 'Gameplay', 'vol 0.3; chống spam 100 ms', 'UnselectableCar_1 (0.28 s)'), ('Xe vào làn', 'Gameplay', 'Ladder cửa sổ 0.8 s; vol 0.45', 'UnitShootSound_withoutBass (0.18 s)'),
       ('Nổ làn', 'Gameplay', 'Ladder cửa sổ 1.2 s; vol 0.3; chống spam 80 ms', 'lane-match (2.44 s)'), ('Đặt xe', 'Gameplay', 'Bắt đầu đặt xe vào ô', 'UnitToTilePlacementStartSound (0.87 s)'),
       ('Bắn (template cũ)', 'Gameplay', 'Còn trong build', 'UnitShootSound (0.24 s)'), ('Phá vật cản', 'Blocker', 'Ngắn', 'BoxBreak (0.07 s)'), ('Thắng', 'UI', 'Màn Level Complete', 'Success Complete (2.56 s)'),
       ('Thua', 'UI', 'Màn Level Failed', 'LevelFail (2.47 s)'), ('Coin bắt đầu bay', 'UI', 'vol 1.0', 'coin_start (0.96 s)'), ('Coin tới', 'UI', 'vol 0.5; chống spam 60 ms', 'coin (0.26 s)'),
       ('Nhận vàng', 'UI', '', 'GoldCollect_1 (0.28 s)'), ('Bấm nút / popup', 'UI', 'vol 0.5', 'pop_up_1 (0.05 s)'), ('Nhạc nền', 'Gameplay', 'Loop; soundtrack_enabled = 1', 'gameplay-music-loop (99 s)')]
for i, (ctx, t, d, n) in enumerate(sfx):
    r = 2 + i
    put(ws, f'A{r}', i + 1); put(ws, f'B{r}', ctx); put(ws, f'C{r}', t); put(ws, f'D{r}', d); put(ws, f'E{r}', 'FeedbackDatabase + AudioClip [data]'); put(ws, f'F{r}', n); put(ws, f'G{r}', 'Done')
    put(ws, f'H{r}', 'Haptic preset không serialize → chưa có giá trị')
wb.save(RO_DST)

# ---------- Quy chuẩn GDD
wb = openpyxl.load_workbook(QC_SRC)
ws = wb['Mục lục & Lịch sử chỉnh sửa']
toc = [('In - game', '[Parking Loop] Core Gameplay', 'Core loop, win/lose, mechanic, booster, blocker, heart, tutorial, progression L1–335'),
       ('Monetization', '[Parking Loop] Monetize', 'Currency, shop & packs, offer, Data IAP, IAA'),
       ('Feature', '[Parking Loop] - Golden Pass / Bloom Race / Hidden Treasure / Endless Treasure / Medal Streak', '5 file feature, mỗi file một event'),
       ('In - game', '[Parking Loop] Level Design & Optimize', '335 level theo thứ tự chơi + eDiff cấu trúc (công thức)'),
       ('Monetization', '[Parking Loop] Remote Config', 'Key chuẩn Jemmidk4 → giá trị Parking Loop + 98 key gốc'),
       ('UI/UX/Effect', '[Parking Loop] Resource Order', 'Artstyle, element, screen, booster, blocker, AnimFX, SFX')]
for i, (t, n, nt) in enumerate(toc):
    r = 4 + i
    put(ws, f'B{r}', t); put(ws, f'C{r}', n); put(ws, f'I{r}', nt)
    for c in 'DEFGH':
        ws[f'{c}{r}'].value = True if (c in 'DE' or (c in 'FG' and 'Resource' in n) or (c == 'H' and 'Level' in n)) else False
put(ws, 'A12', 'Lịch sử: 2026-11-16 — Jemmidk4 điền từ teardown Parking Loop build 567 (data/code, chưa chơi). Role (access) = gợi ý ai cần đọc.', wrap=False)
put(wb['Vai trò & Thành viên trong dự á'], 'G2', 'Thông tin nội bộ Jemmidk4 — không điền từ teardown.', wrap=False)
put(wb['Quy tắc, thuật ngữ trong các tà'], 'A1', 'Thuật ngữ teardown: Làn (slot/lane) · Hàng chờ (unit inventory/columns) · Đường vòng (conveyor/track) · cp = sức chứa làn · tl = giới hạn xe trên đường · ld = độ khó · [data] config/level giải mã · [code] tên class/method/hằng số · [inferred] suy luận · "chưa có (cần chơi)" = cần playtest.', wrap=False)
wb.save(QC_DST)
print('resource + quy chuan ok')
