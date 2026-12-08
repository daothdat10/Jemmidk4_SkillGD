"""Make one [Game] - <Feature>.xlsx per live-ops feature from the Feature Name template."""
import json, sys, glob, re, struct, datetime
import openpyxl
from gddlib import put, note, img, width, copy_row_style
from flowchart import render, place
from flows_parkingloop import FEAT as FLOWS

SRC, OUTDIR, IMG = sys.argv[1], sys.argv[2], sys.argv[3]
AB = json.load(open('ab.json')); C = json.load(open('consts.json'))
G = lambda k: C['GameConstants.TOKEN_' + k]
PRICE = {'D': 1, 'E': G('BOOSTER_EXTRA_SLOT_PRICE_GOLD'), 'F': G('BOOSTER_SHUFFLE_PRICE_GOLD'), 'G': G('BOOSTER_SELECT_PRICE_GOLD'), 'H': G('BOOSTER_MAGNET_PRICE_GOLD'), 'I': 0}

# ---- reward tables: list of dict(m, token, level, D..I, other, track)
def golden():
    rows = []
    for track, it, am in (('Free', 'itemType', 'freeReward'), ('Premium', 'premiumItemType', 'premiumReward')):
        for i, r in enumerate(json.loads(AB['golden_pass_config_json'])['goldenPassRewards']):
            t, a = r[it], r[am]
            d = dict(m=i + 1, token=r['unlockFrequency'], level='', track=track)
            col = {10: 'D', 50: 'G', 60: 'F', 70: 'E', 30: 'I'}.get(t)
            if col: d[col] = a
            else: d['other'] = {20: f'{a} tim', 40: f'Bonus Bank ×{a}', 140: 'Golden Ticket + Select'}.get(t, f'Gacha Chest {(t - 70) // 10} ×{a}')
            rows.append(d)
    return rows

def bloom():
    rr = json.loads(AB['streak_race_config_json'])['rankingRewards']
    return [dict(m=f'Hạng {i+1}', token='Thắng N level trước bot', level=AB['streak_race_unlock_level'], D=r['rewardAmount'], track='Ranking') for i, r in enumerate(rr)]

def endless():
    e = json.loads(AB['endless_treasure_rewards_json']); rows = []
    for i, b in enumerate(e['bundles']):
        d = dict(m=i + 1, token=('Free' if b['inAppTier'] == 0 else f"IAP tier {b['inAppTier']}"), level=AB['endless_treasure_unlock_level'], track='Loop từ mục 8' if i >= e['loopStartIndex'] else '')
        for x in b['rewards']:
            col = {0: 'D', 1: 'F', 2: 'G', 3: 'E', 4: 'H', 6: 'I'}.get(x['rewardType'])
            if col == 'I': d['I'] = x['amount'] // 60
            elif col: d[col] = x['amount']
            else: d['other'] = f"{x['amount']} tim"
        rows.append(d)
    return rows

def medal():
    rows = []
    for i, r in enumerate(json.loads(AB['medal_streak_rewards_json'])['rewards']):
        d = dict(m=i + 1, token=r['medalCount'], level=AB['medal_streak_unlock_level'], track='Chest' if r['isChest'] else '')
        if r['isChest']:
            d['other'] = 'Chest: ' + ', '.join(f"{c['rewardType']}×{c['amount']}" for c in r['chestRewards'])
        else:
            col = {10: 'D', 40: 'F', 50: 'H', 60: 'G', 30: 'I'}.get(r['rewardType'])
            if col: d[col] = r['amount']
            else: d['other'] = f"type {r['rewardType']} ×{r['amount']}"
        rows.append(d)
    return rows

def ladder():
    rows = []
    fs = sorted(glob.glob('raw/LadderOfferRewardBundleConfig__*'), key=lambda f: int(re.search(r'-(\d+)__', f).group(1)))
    for f in fs:
        k = int(re.search(r'-(\d+)__', f).group(1)); d0 = open(f, 'rb').read()
        ints = struct.unpack_from('<' + 'i' * ((len(d0) - 64) // 4), d0, 64)
        n = ints[0]; pairs = [(ints[1 + 2 * j], ints[2 + 2 * j]) for j in range(n)]
        d = dict(m=k, token='IAP tier' if n == 4 else 'Free / chest', level=AB['ladder_offer_unlock_level'], track='')
        for t, a in pairs:
            col = {0: 'D', 1: 'F', 2: 'G', 3: 'E', 6: 'I'}.get(t)
            if col == 'I': d['I'] = a // 60
            elif col: d[col] = a
        rows.append(d)
    return rows

def road_rush():
    return [dict(m=f'Stage {k}', token=f'Thắng đủ số level của stage, không thua lần nào', level=AB['road_rush_unlock_level'], D=AB[f'road_rush_stage_{k}_reward'], other='Pool chia đều cho người về đích (100 người)', track='Pool') for k in (1, 2, 3)]

def duck_fest():
    rows = []
    for tier, lo, hi in (('Nhóm Best (1–2 bot)', 'BEST_MIN', 'BEST_MAX'), ('Nhóm Average (10–20 bot)', 'AVERAGE_MIN', 'AVERAGE_MAX'), ('Nhóm Worst (16–32 bot)', 'WORST_MIN', 'WORST_MAX')):
        rows.append(dict(m=tier, token=f"{G('RING_TOSS_LEADERBOARD_' + lo + '_COLLECT_TARGET_COUNT')}–{G('RING_TOSS_LEADERBOARD_' + hi + '_COLLECT_TARGET_COUNT')} target", level=AB['ring_toss_unlock_level'], other='Thưởng theo hạng: chưa có trong config (cần chơi)', track='Bot leaderboard 50'))
    return rows

def sea_race():
    return [dict(m=f'Hạng {k}', token=f"{AB['sea_race_final_progress_count']} bước", level=AB['sea_race_unlock_level'], other='Thưởng: chưa có trong config (cần chơi)', track=f"{G('SEA_RACE_TOTAL_PLAYER_COUNT')} người") for k in range(1, G('SEA_RACE_TOTAL_PLAYER_COUNT') + 1)]

def fungi_rise():
    d0 = open(glob.glob('raw/TreeClimbEventConfig__*')[0], 'rb').read()
    v = struct.unpack_from('<' + 'i' * ((len(d0) - 48) // 4), d0, 48)
    i = v.index(10, 15) + 1; rows = []; ids = {40817: 'D', 40818: 'H', 40819: 'I', 40821: 'F', 40820: 'other'}
    for k in range(10):
        steps, n = v[i], v[i + 1]; i += 2; d = dict(m=k + 1, token=f'{steps} bước', level=AB['tree_climb_unlock_level'])
        for _ in range(n):
            pid, amt = v[i + 1], v[i + 3]; i += 4
            col = ids.get(pid)
            if col == 'other': d['other'] = f'Replace ×{amt}'
            elif col: d[col] = d.get(col, 0) + amt
        d['track'] = f'Chest {v[i]}'; i += 1
        rows.append(d)
    return rows

FEATS = [
 dict(name='Golden Pass', icon='gp_icon', enable=True, mot='IAP (premium track) + retention', unlock=G('GOLDEN_PASS_UNLOCK_LEVEL'), dur='Theo mùa (chưa thấy độ dài trong config)', sched=('Theo mùa', '', '', ''),
      join=['Mở ở L25 (TOKEN_GOLDEN_PASS_UNLOCK_LEVEL); popup "New Season!" khi mùa mới (GoldenPassStatusPopup).', 'Tự tham gia; thắng level nhận key ("Collect Keys!"). Activate premium bằng IAP.', 'Mùa kết thúc: "Season Over!" → mùa mới; phần thưởng chưa nhận hiện ở "Golden Pass Rewards".'],
      mech=[('Nhận Token', 'Thắng level nhận key (Golden Pass key). TOKEN_BATTLE_PASS_UNLOCK_LEVEL_PLAY_COUNT = 2 [code].'), ('Exchange Token', 'Đủ key mở mốc; free track ai cũng nhận, premium cần "Activate". Bonus Bank: tích 100 vàng mỗi 10 key, nhận khi mùa kết thúc (chỉ premium).'), ('Quyền lợi premium', '8 tim thay vì 5, khung avatar + tên vàng.')],
      rewards=golden, tutorial=['Info popup: "Beat Levels! / Collect Keys! / Unlock Rewards!"', 'GoldenPassPage: tooltip "Pass levels to unlock this reward!"', 'GoldenPassPurchasePopup: "Special Rewards"'],
      cfg='golden_pass_config_json (31 mốc); token = unlockFrequency [data, ý nghĩa inferred]'),
 dict(name='Bloom Race', icon='bloom', enable=bool(AB['streak_race_enabled_ab']), mot='Retention / engagement (race với bot)', unlock=AB['streak_race_unlock_level'], dur='Theo cuộc đua (đến khi có người về đích)', sched=('Khi bắt đầu', '', 'Khi race kết thúc', ''),
      join=[f'Mở ở L{AB["streak_race_unlock_level"]} (streak_race_enabled_ab = 1).', '"Bloom Race has started! Beat {0} levels before others to win amazing rewards!"', 'Hết race: "You can start a new Bloom Race!"'],
      mech=[('Nhận Token', 'Mỗi level thắng = 1 bước. Bot tiến 120–240 s/lần, tối đa ×1.5 (StreakRaceRivalBotUtil) [code].'), ('Exchange Token', 'Về đích trước nhận thưởng theo hạng 1–5 (chest TankRace 1–3).')],
      rewards=bloom, tutorial=['Popup giới thiệu: "Beat {0} levels before others"'], cfg='streak_race_config_json; streak_race_bot_difficulty_ab = 0 [data]'),
 dict(name='Hidden Treasure', icon='ladder', enable=bool(AB['ladder_offer_ab']), mot='IAP (ladder offer)', unlock=AB['ladder_offer_unlock_level'], dur='7 ngày (CycleDurationInDays = 7)', sched=('Khi mở', '', '+7 ngày', ''),
      join=[f'Mở ở L{AB["ladder_offer_unlock_level"]} (ladder_offer_ab = 1). Xoay vòng với Endless Treasure (OfferRotation).', 'Nút menu 6 bậc; "Claim the previous one to unlock this offer!".', 'Hết 7 ngày làm mới; lặp từ bundle 4 (LoopRewardBundleStartIndex = 4).'],
      mech=[('Nhận Token', 'Không có token: mỗi bậc là một gói (free, chest hoặc IAP tier 1–6).'), ('Exchange Token', 'Nhận bậc trước mới mở bậc sau.')],
      rewards=ladder, tutorial=['LadderOfferProgressPage lần đầu (IsFirstProgressPageShown)'], cfg='LadderOfferRewardBundleConfig-1…39 [data]; map loại thưởng 1→Shuffle, 2→Hand, 3→Extra theo cấu trúc giống Endless [inferred]'),
 dict(name='Endless Treasure', icon='endless', enable=bool(AB['endless_treasure_enabled']), mot='IAP (chuỗi xen kẽ free / trả phí)', unlock=AB['endless_treasure_unlock_level'], dur=f'{C["EndlessTreasureController.DefaultDurationDays"]} ngày', sched=('Khi mở', '', '+7 ngày', ''),
      join=[f'Mở ở L{AB["endless_treasure_unlock_level"]}.', '"Claim each offer to unlock free rewards!"', 'Hết chuỗi → lặp từ mục 8 (loopStartIndex = 7).'],
      mech=[('Nhận Token', 'Không có token.'), ('Exchange Token', 'Nhận gói trước (free hoặc mua) mới mở gói sau.')],
      rewards=endless, tutorial=['Popup giới thiệu Endless Treasure'], cfg='endless_treasure_rewards_json (18 gói, 5 IAP tier) [data]'),
 dict(name='Medal Streak', icon='medal', enable=bool(AB['medal_streak_enabled_ab']), mot='Retention (streak thắng lần đầu)', unlock=AB['medal_streak_unlock_level'], dur='84 h (eventDurationHours ví dụ trong tooltip) — giá trị thật chưa giải', sched=('MedalStreakEventConfig', '', '', ''),
      join=[f'Mở ở L{AB["medal_streak_unlock_level"]} — đang TẮT (medal_streak_enabled_ab = 0).', 'Thắng level nhận medal × multiplier.', '"If you fail a level, the multiplier will reset!"'],
      mech=[('Nhận Token', 'Thắng lần đầu tăng multiplier; thua reset.'), ('Exchange Token', 'Đủ medal mở mốc; Grand Prize cuối.')],
      rewards=medal, tutorial=['MedalStreakInfoPopup: Beat levels / Win on your first try / Earn rewards'], cfg='medal_streak_rewards_json (25 mốc) [data]'),
 dict(name='Road Rush', icon='roadrush', enable=bool(AB['road_rush_enabled_ab']), mot='Retention (thử thách không được thua)', unlock=AB['road_rush_unlock_level'], dur='Theo thử thách (3 stage)', sched=('Khi bắt đầu', '', 'Khi thua hoặc xong stage 3', ''),
      join=[f'Mở ở L{AB["road_rush_unlock_level"]} — đang TẮT (road_rush_enabled_ab = 0).', '"Road Rush has started! Beat {0} levels to complete the challenge!" — "Finding players on your level", 100 người.', 'Thua → "You failed the challenge. Next Road Rush will start in…"'],
      mech=[('Nhận Token', 'Mỗi level thắng tiến 1 bước trong stage; thua 1 level là thất bại cả thử thách.'), ('Exchange Token', 'Xong stage chia pool vàng với người còn lại ("You\'re sharing the prize with {0} other winners!").')],
      rewards=road_rush, tutorial=['RiverRushInfoPopup: Start with 99 other players / Beat levels / Win your share'], cfg='road_rush_stage_1..3_reward, road_rush_unlock_level [data]; RiverRushStageUtil.StageCount = 3 [code]'),
 dict(name='Duck Fest', icon='duckfest', enable=bool(AB['ring_toss_enabled_ab']), mot='Retention (leaderboard + multiplier)', unlock=AB['ring_toss_unlock_level'], dur='chưa có (cần chơi)', sched=('Khi bắt đầu', '', '', ''),
      join=[f'Mở ở L{AB["ring_toss_unlock_level"]} — đang TẮT (ring_toss_enabled_ab = 0).', '"Duck Fest has started! Join now to earn amazing rewards!"', 'Kết thúc: "Duck Fest Rewards! Here are your unclaimed rewards!"'],
      mech=[('Nhận Token', 'Thắng level nhận target; thắng liên tiếp lần đầu tăng multiplier; thua reset.'), ('Exchange Token', 'Xếp hạng trên leaderboard 50 người (bot), nhận thưởng theo hạng + Grand Prize.')],
      rewards=duck_fest, tutorial=['RingTossInfoPopup: Beat levels / Collect more targets / Earn rewards'], cfg='TOKEN_RING_TOSS_LEADERBOARD_* [code]'),
 dict(name='Sea Race', icon='searace', enable=bool(AB['sea_race_enabled_ab']), mot='Retention (race 5 người)', unlock=AB['sea_race_unlock_level'], dur=f"{G('SEA_RACE_FIRST_EVENT_DURATION')//3600} h (lần 1), {G('SEA_RACE_SECOND_EVENT_DURATION')//3600} h (lần 2)", sched=('Khi mở', '', f"+{G('SEA_RACE_FIRST_EVENT_DURATION')//3600} h", ''),
      join=[f'Mở ở L{AB["sea_race_unlock_level"]} — đang TẮT (sea_race_enabled_ab = 0).', 'SeaRaceStartPopup.', f"Bot về đích sau {G('SEA_RACE_MIN_FINISH_DURATION')//60}–{G('SEA_RACE_MAX_FINISH_DURATION')//60} phút."],
      mech=[('Nhận Token', f"Thắng level tiến 1 bước, đích = {AB['sea_race_final_progress_count']} bước."), ('Exchange Token', 'Về đích theo thứ tự nhận thưởng (SeaRaceWinPopupController).')],
      rewards=sea_race, tutorial=['SeaRaceStartPopup'], cfg='TOKEN_SEA_RACE_* [code], sea_race_* [data]'),
 dict(name='Fungi Rise', icon='fungi', enable=bool(AB['tree_climb_enabled_ab']), mot='Retention (leo checkpoint, thua tụt về mốc trước)', unlock=AB['tree_climb_unlock_level'], dur='Theo lịch tuần (EventStartLoopConfig)', sched=('Thứ 4 [inferred]', '', '', ''),
      join=[f'Mở ở L{AB["tree_climb_unlock_level"]} — đang TẮT (tree_climb_enabled_ab = 0).', '"Beat levels on your first try to win amazing rewards!"', 'Hết event: "Fungi Rise Rewards! Here are your unclaimed rewards!"'],
      mech=[('Nhận Token', 'Thắng lần đầu leo 1 bước.'), ('Exchange Token', 'Đủ bước tới checkpoint nhận chest 1–4; thua tụt về checkpoint trước ("you fall back to the previous reward point").')],
      rewards=fungi_rise, tutorial=['TreeClimbInfoPopup: Beat levels / Climb up / Earn rewards'], cfg='TreeClimbEventConfig: 10 checkpoint, reward asset CoinReward/HammerBoosterReward/InfiniteEnergyReward/ReplaceBoosterReward/ShuffleBoosterReward [data]'),
]

for F in FEATS:
    wb = openpyxl.load_workbook(SRC)
    ws = wb['Changelog']
    put(ws, 'A2', 'Teardown'); put(ws, 'B2', datetime.date(2026, 11, 16)); ws['B2'].number_format = 'yyyy-mm-dd'
    put(ws, 'C2', f'Điền từ Parking Loop build 567: {F["cfg"]}'); put(ws, 'D2', 'Jemmidk4')
    ws = wb['Overview']
    put(ws, 'B3', F['name']); img(ws, 'B4', f"{IMG}/{F['icon']}.png", 140, 90)
    put(ws, 'B5', F['enable']); put(ws, 'B6', F['mot']); put(ws, 'B7', F['unlock']); put(ws, 'B8', F['dur'])
    for c, v in zip('BCDE', F['sched']): put(ws, f'{c}10', v or None)
    put(ws, 'A12', 'Nguồn: ABTestingConfig / ScriptableObject của feature [data]; tên class/method [code]. Giá trị mặc định trong build, remote config có thể đổi.', wrap=False)
    ws = wb['Join Feature']
    for c in 'CDEFG': width(ws, c, 24)
    for i, t in enumerate(F['join']):
        put(ws, f'C{3+i}', t)
        k = f"{F['name']}.join.{i}"
        if k in FLOWS: place(ws, f'C{3+i}', render(FLOWS[k], 'flows'), 820, 260, text=t)
    put(ws, 'H3', f'unlock = {F["unlock"]}')
    ws = wb['Mechanic']
    for c in 'CDEFG': width(ws, c, 24)
    for i, (n, t) in enumerate(F['mech']):
        r = 3 + i
        copy_row_style(ws, 3, r, 8); put(ws, f'A{r}', i + 1); put(ws, f'B{r}', n); put(ws, f'C{r}', t)
        if r > 4 and not any(str(m) == f'C{r}:G{r}' for m in ws.merged_cells.ranges): ws.merge_cells(f'C{r}:G{r}')
        k = f"{F['name']}.mech.{i}"
        if k in FLOWS: place(ws, f'C{r}', render(FLOWS[k], 'flows'), 820, 260, text=t)
    put(ws, 'H3', F['cfg'])
    ws = wb['Rewards']
    for r in range(3, 15):
        for c in 'ABCDEFGHIJ':
            ws[f'{c}{r}'].value = None
    for c, h in zip('EFGH', ['Extra Capacity', 'Shuffle', 'Hand', 'Hammer']): put(ws, f'{c}2', h, bold=True)
    put(ws, 'K1', 'Khác', bold=True); put(ws, 'L1', 'Track / ghi chú', bold=True)
    rows = F['rewards']()
    for i, d in enumerate(rows):
        r = 3 + i
        copy_row_style(ws, 3, r, 12)
        put(ws, f'A{r}', d['m']); put(ws, f'B{r}', d['token']); put(ws, f'C{r}', d['level'] or None)
        for c in 'DEFGHI':
            if d.get(c) is not None: put(ws, f'{c}{r}', d[c])
        last_r = 3 + len(rows) + 2
        put(ws, f'J{r}', f'=D{r}+E{r}*$E${last_r}+F{r}*$F${last_r}+G{r}*$G${last_r}+H{r}*$H${last_r}')
        if d.get('other'): put(ws, f'K{r}', d['other'])
        if d.get('track'): put(ws, f'L{r}', d['track'])
    end = 3 + len(rows)
    lr = end + 2
    put(ws, f'B{lr}', 'Giá quy đổi 1 đơn vị (vàng)', bold=True)
    for c, v in PRICE.items():
        if c != 'I': put(ws, f'{c}{lr}', v)
    note(ws, f'E{lr}', 'Giá vàng trong game (GameConstants). Hammer dùng 1.900 (hằng số Magnet) [inferred]. Heart (m) không quy đổi.')
    put(ws, f'B{lr+1}', 'Sum Coin (quy đổi)', bold=True, fill='FFFF00'); put(ws, f'J{lr+1}', f'=SUM(J3:J{end-1})')
    put(ws, f'B{lr+2}', 'Average Coin per mốc', bold=True, fill='FFFF00'); put(ws, f'J{lr+2}', f'=AVERAGE(J3:J{end-1})')
    for rr in (lr + 1, lr + 2): ws[f'J{rr}'].number_format = '#,##0'
    width(ws, 'K', 26); width(ws, 'L', 18)
    ws = wb['Tutorial']
    ws.unmerge_cells('A9:A12')
    for i, t in enumerate(F['tutorial']):
        put(ws, f'B{2+i}', t)
    for r in range(2, 5):
        for c in 'CDEFGH':
            if ws[f'{c}{r}'].value is None: put(ws, f'{c}{r}', 'chưa có (cần chơi)')
    put(wb['Tracking'], 'A1', 'Không áp dụng cho teardown: tracking event của game không đọc được thứ tự từ build (chỉ có tên event AnalyticsFunnelEventTypes).', wrap=False)
    wb.save(f'{OUTDIR}/[Parking Loop] - {F["name"]}.xlsx')
    print('feature', F['name'], len(rows))
