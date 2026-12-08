"""Fill [Game] Monetize.xlsx (Parking Loop build 567)."""
import json, sys
import openpyxl
from gddlib import put, note, img, width, copy_row_style, extend_validations

SRC, DST, IMG = sys.argv[1], sys.argv[2], sys.argv[3]
AB = json.load(open('ab.json')); C = json.load(open('consts.json'))
G = lambda k: C['GameConstants.TOKEN_' + k]
wb = openpyxl.load_workbook(SRC)

# ---------- Currency
ws = wb['Currency']
put(ws, 'E3', 32)
note(ws, 'E3', 'Vàng trung bình mỗi level thắng (teardown): chu kỳ 10 level = 8×20 + 60 (hard ×3) + 100 (super hard ×5) = 320 → 32/level. Nguồn: level_success_gold_reward_amount = 20, multiplier 1/3/5 [data].')
put(ws, 'F3', 2); note(ws, 'F3', 'Nút X2 Coin (rewarded LevelSuccessGoldMultiply), mở từ L10 [data].')
put(ws, 'G3', 'Level cần (không ads)'); put(ws, 'H3', 'Level cần (x2 ads)'); put(ws, 'I3', 'Nguồn')
items = [
    ('Extra Capacity', G('BOOSTER_EXTRA_SLOT_PRICE_GOLD'), 1, 'TOKEN_BOOSTER_EXTRA_SLOT_PRICE_GOLD [code]'),
    ('Shuffle', G('BOOSTER_SHUFFLE_PRICE_GOLD'), 1, 'TOKEN_BOOSTER_SHUFFLE_PRICE_GOLD [code]'),
    ('Hand (Select)', G('BOOSTER_SELECT_PRICE_GOLD'), 1, 'TOKEN_BOOSTER_SELECT_PRICE_GOLD [code]'),
    ('Magnet (không dùng)', G('BOOSTER_MAGNET_PRICE_GOLD'), 1, 'Hằng số còn sót, booster không có trong game [code]'),
    ('Revive lần 1', G('GOLD_REVIVE_PRICE_START'), 1, 'TOKEN_GOLD_REVIVE_PRICE_START [code]'),
    ('Revive lần 2', G('GOLD_REVIVE_PRICE_START') + G('GOLD_REVIVE_PRICE_INTERVAL'), 1, '+ TOKEN_GOLD_REVIVE_PRICE_INTERVAL [code]'),
    ('Revive lần 3', G('GOLD_REVIVE_PRICE_START') + 2 * G('GOLD_REVIVE_PRICE_INTERVAL'), 1, '[code]'),
    ('Extra slot (revive)', G('GOLD_EXTRA_SLOT_PRICE_GOLD'), 1, 'TOKEN_GOLD_EXTRA_SLOT_PRICE_GOLD [code]'),
    ('Refill 5 tim', G('LIFE_DAILY_PURCHASE_WITH_GOLD_PRICE_START'), 1, 'TOKEN_LIFE_DAILY_PURCHASE_WITH_GOLD_PRICE_START, tối đa 3 lần/ngày [code]'),
]
for i, (n, p, a, src) in enumerate(items):
    r = 4 + i
    copy_row_style(ws, 3, r, 9)
    put(ws, f'A{r}', n); put(ws, f'B{r}', p); put(ws, f'C{r}', a)
    put(ws, f'D{r}', f'=B{r}*C{r}'); ws[f'D{r}'].number_format = '#,##0'
    put(ws, f'E{r}', f'=D{r}/$E$3'); ws[f'E{r}'].number_format = '0.0'
    put(ws, f'F{r}', f'=D{r}/($E$3*$F$3)'); ws[f'F{r}'].number_format = '0.0'
    put(ws, f'G{r}', f'=ROUNDUP(E{r},0)'); put(ws, f'H{r}', f'=ROUNDUP(F{r},0)')
    put(ws, f'I{r}', src)
    for c in 'ABCDEFGHI':
        pass
put(ws, 'A15', 'E = level cần để mua bằng vàng tự kiếm khi không xem ads; F = khi xem x2 mọi level. Chưa tính vàng event/daily (3 × 100/ngày: TOKEN_GOLD_DAILY_EARN_*).', wrap=False)
width(ws, 'A', 22); width(ws, 'I', 46)

# ---------- Shop and Packs
ws = wb['Shop and Packs']
unit = {'F': 1, 'G': G('BOOSTER_EXTRA_SLOT_PRICE_GOLD'), 'H': G('BOOSTER_SHUFFLE_PRICE_GOLD'), 'I': G('BOOSTER_SELECT_PRICE_GOLD'), 'J': G('BOOSTER_MAGNET_PRICE_GOLD'), 'K': G('GOLD_REVIVE_PRICE_START'), 'L': 0, 'M': 0}
heads = {'G': 'Extra Capacity', 'H': 'Shuffle', 'I': 'Hand', 'J': 'Hammer', 'K': 'Revive', 'L': 'Heart (min)', 'M': 'Remove ads'}
for c, v in unit.items():
    put(ws, f'{c}3', v)
for c, h in heads.items():
    put(ws, f'{c}2', h)
note(ws, 'G3', 'Hàng 3 = giá quy đổi 1 đơn vị ra vàng (giá bán bằng vàng trong game, GameConstants). Hammer không bán bằng vàng: dùng 1.900 (hằng số Magnet) làm quy đổi [inferred]. Heart/Remove ads: 0 (không có giá vàng).')
packs = [  # name, id, type, active, price, coin, ext, shf, hand, ham, rev, heartmin, noads, status, note
    ('Coin Pack 1', 'packedloop.coinpack1', 'Normal', 'Active', 1.99, 1000, 0, 0, 0, 0, 0, 0, 0, 'Live', 'Giá: App Store US'),
    ('Coin Pack 2', 'packedloop.coinpack2', 'Normal', 'Active', 7.99, 5000, 0, 0, 0, 0, 0, 0, 0, 'Live', 'Giá: App Store US'),
    ('Coin Pack 3', 'packedloop.coinpack3', 'Normal', 'Active', None, 10000, 0, 0, 0, 0, 0, 0, 0, 'Live', 'Giá: chưa thấy trên listing'),
    ('Coin Pack 4', 'packedloop.coinpack4', 'Normal', 'Active', None, 25000, 0, 0, 0, 0, 0, 0, 0, 'Live', 'Giá: chưa thấy trên listing'),
    ('Coin Pack 5', 'packedloop.coinpack5', 'Normal', 'Active', None, 50000, 0, 0, 0, 0, 0, 0, 0, 'Live', 'Quantity giải từ ObscuredInt (XOR)'),
    ('Coin Pack 6', 'packedloop.coinpack6', 'Normal', 'Active', None, 100000, 0, 0, 0, 0, 0, 0, 0, 'Live', 'Giá: chưa thấy trên listing'),
    ('Beginner Pack', 'packedloop.beginnerpackbundle', 'Normal', 'Active', 9.99, None, None, None, None, None, None, None, None, 'Live', 'Nội dung nằm trong UI shop, chưa có (cần chơi)'),
    ('Pro Pack', 'packedloop.propackbundle', 'Normal', 'Active', 19.99, None, None, None, None, None, None, None, None, 'Live', 'Nội dung chưa có (cần chơi)'),
    ('Veteran Pack', 'packedloop.veteranpackbundle', 'Normal', 'Active', None, None, None, None, None, None, None, None, None, 'Live', 'Nội dung + giá chưa có'),
    ('Master Pack', 'packedloop.masterpackbundle', 'Normal', 'Active', None, None, None, None, None, None, None, None, None, 'Live', 'Nội dung + giá chưa có'),
    ('Champion Pack', 'packedloop.championpackbundle', 'Normal', 'Active', None, None, None, None, None, None, None, None, None, 'Live', 'Nội dung + giá chưa có'),
    ('Remove Ads', 'packedloop.removeads', 'One-time Offer', 'Active', None, 0, 0, 0, 0, 0, 0, 0, 1, 'Live', 'Xoá interstitial, giữ rewarded; ad-free 48 h sau mọi giao dịch (post_purchase_ad_free_hours)'),
    ('Remove Ads Bundle', 'packedloop.removeadsbundle1', 'One-time Offer', 'Active', 5.99, None, None, None, None, None, None, None, 1, 'Live', 'Giá: App Store US'),
    ('No Ads Bundle 1–9', 'packedloop.removeadsbundle2…10', 'One-time Offer', 'Active', 7.99, None, None, None, None, None, None, None, 1, 'Live', '9 SKU cho A/B no-ads offer; App Store thấy $7.99 và $11.99'),
    ('End Game Offer', 'packedloop.endgameoffer', 'One-time Offer', 'Active', 5.99, None, None, None, None, None, None, None, None, 'Live', 'Fail offer 40% OFF trong popup revive (end_game_offer_ab = 1). Sprite mẫu ghi 2.400 coin + booster ×1 (chưa xác nhận)'),
    ('Welcome Offer / Pack 1–9', 'packedloop.welcomeoffer, welcomeoffer1…9', 'One-time Offer', 'Active', 8.99, None, None, None, None, None, None, None, None, 'Live', '"90% OFF", 24 h từ L11; App Store thấy Welcome Pack 8 $8.99'),
    ('Ladder Offer 1–6', 'packedloop.ladderoffer1…6', 'One-time Offer', 'Active', 2.99, None, None, None, None, None, None, None, None, 'Live', 'Hidden Treasure, L23; App Store thấy Ladder Offer 1 $2.99'),
    ('Endless Treasure 1–5', 'packedloop.endlesstreasure1…5', 'One-time Offer', 'Active', None, 300, 1, 1, 1, 0, 0, 0, 0, 'Live', 'Tier 1 = 300 vàng + Extra/Shuffle/Hand ×1 (endless_treasure_rewards_json); tier 2–5 xem sheet Offer'),
    ('Golden Pass', 'packedloop.goldenpass…', 'One-time Offer', 'Active', None, None, None, None, None, None, None, None, None, 'Live', 'Premium track + 8 tim + khung vàng; SKU tên chưa giải đầy đủ'),
]

# --- one row per SKU: expand grouped entries so every product id in the IAP config gets its own row
def _expand(packs):
    out = []
    for p in packs:
        n, pid = p[0], p[1]
        if 'removeadsbundle2' in pid:
            out += [(f'No Ads Bundle {k}', f'packedloop.removeadsbundle{k+1}', *p[2:4], 7.99 if k == 1 else (11.99 if k == 6 else None), *p[5:]) for k in range(1, 10)]
        elif pid.startswith('packedloop.welcomeoffer,'):
            out.append(('Welcome Offer', 'packedloop.welcomeoffer', *p[2:4], None, *p[5:]))
            out += [(f'Welcome Pack {k}', f'packedloop.welcomeoffer{k}', *p[2:4], 8.99 if k == 8 else None, *p[5:]) for k in range(1, 10)]
        elif 'ladderoffer1' in pid:
            out += [(f'Ladder Offer {k}', f'packedloop.ladderoffer{k}', *p[2:4], 2.99 if k == 1 else None, *p[5:]) for k in range(1, 7)]
        elif 'endlesstreasure1' in pid:
            tiers = [b for b in json.loads(AB['endless_treasure_rewards_json'])['bundles'] if b['inAppTier'] > 0]
            for k, b in enumerate(tiers, 1):
                v = {0: 0, 3: 0, 1: 0, 2: 0, 6: 0, 5: 0}
                for x in b['rewards']: v[x['rewardType']] = v.get(x['rewardType'], 0) + x['amount']
                out.append((f'Endless Treasure {k}', f'packedloop.endlesstreasure{k}', *p[2:4], None, v[0], v[3], v[1], v[2], 0, 0, v[6] // 60, 0, p[-2], 'endless_treasure_rewards_json tier ' + str(k)))
        elif 'goldenpass' in pid:
            continue
        else:
            out.append(p)
    return out
packs = _expand(packs)
for i, p in enumerate(packs):
    r = 4 + i
    copy_row_style(ws, 4, r, 18)
    (n, pid, tp, act, price, *vals, st, nt) = p
    put(ws, f'A{r}', n); put(ws, f'B{r}', pid); put(ws, f'C{r}', tp); put(ws, f'D{r}', act)
    put(ws, f'E{r}', price if price is not None else 'chưa có')
    for c, v in zip('FGHIJKLM', vals):
        put(ws, f'{c}{r}', v if v is not None else '?')
    put(ws, f'N{r}', f'=IF(COUNTIF(F{r}:M{r},"~?")>0,"?",SUMPRODUCT(F{r}:M{r},$F$3:$M$3))'); ws[f'N{r}'].number_format = '#,##0'
    put(ws, f'O{r}', f'=IFERROR(E{r}/N{r},"?")'); ws[f'O{r}'].number_format = '0.000000'
    put(ws, f'P{r}', f'=IFERROR(O{r}/$O$4,"?")'); ws[f'P{r}'].number_format = '0%'
    put(ws, f'Q{r}', st); put(ws, f'R{r}', nt)
note(ws, 'B4', 'Product ID + quantity: InAppPurchaseConfig [data]. Giá $: listing App Store US (không có trong build). "?" = nội dung gói chưa thấy trong data, cần chơi/chụp shop.')
width(ws, 'B', 34); width(ws, 'R', 60); width(ws, 'A', 22)

# ---------- Offer
ws = wb['Offer']
offers = [
    ('Welcome Offer', 'gp_icon', 'Home (forced) + nút menu', 'One-time Offer', f'Từ L{AB["welcome_offer_unlock_level"]}; forced khi về menu/popup tim (forced_offer_*_priority = "no_ads,welcome")', f'Menu return mỗi {AB["forced_offer_welcome_menu_return_interval"]} lần; tối đa {AB["forced_offer_menu_return_limit"]}/kỳ', f'{AB["welcome_offer_duration_hours"]} h'),
    ('No Ads Bundle', 'noads', 'Session start, sau interstitial đầu tiên, menu', 'One-time Offer', f'Từ L{AB["no_ads_offer_unlock_level_id"]}; forced_offer_no_ads_first_interstitial = 1', f'Menu return mỗi {AB["forced_offer_no_ads_menu_return_interval"]} lần; session start tối đa {AB["forced_offer_session_start_limit"]}', f'{AB["no_ads_offer_duration_hours"]} h'),
    ('End Game (Fail) Offer', 'failpopup', 'Popup revive "Out of Space!"', 'Conditional Offer', 'Khi thua level (end_game_offer_ab = 1)', 'Mỗi lần thua', 'chưa có'),
    ('Hidden Treasure (Ladder Offer)', 'ladder', 'Nút menu (6 bậc)', 'Conditional Offer', f'Từ L{AB["ladder_offer_unlock_level"]} (ladder_offer_ab = 1); 6 tier IAP + 6 tier chest, phải nhận bậc trước', 'Xoay vòng với Endless Treasure (OfferRotationTypes)', 'EndTimestamp theo config'),
    ('Endless Treasure', 'endless', 'Nút menu', 'Conditional Offer', f'Từ L{AB["endless_treasure_unlock_level"]}; xen kẽ free/IAP, lặp từ mục 7', 'Xoay vòng với Ladder Offer', f'{C["EndlessTreasureController.DefaultDurationDays"]} ngày'),
    ('Golden Pass', 'golden', 'Menu + popup mùa mới', 'Always', f'Từ L{G("GOLDEN_PASS_UNLOCK_LEVEL")}', 'Theo mùa', 'chưa có'),
    ('In-App Offer', 'coin', 'InAppOfferPopup (menu)', 'Conditional Offer', 'InAppOfferConfig ×4; enum InAppOfferTypes chỉ có None → đang tắt [data][code]', 'chưa có', 'chưa có'),
    ('Daily gift', 'coin', 'GiftRewardsPopup (menu)', 'Always', f'Từ L{AB["daily_gift_min_level_id"]} (daily_gift_min_level_id); welcome_gift_ab = {AB["welcome_gift_ab"]} [data]', '1 lần/ngày [inferred]', '—'),
    ('Bonus Bank', 'golden', 'BonusBankPopup (cuối mùa Golden Pass)', 'Conditional Offer', 'Tích 100 vàng mỗi 10 key; chỉ nhận khi đã Activate Golden Pass [data]', 'Cuối mùa', '—'),
]
for i, o in enumerate(offers):
    r = 3 + i
    copy_row_style(ws, 3, r, 7)
    put(ws, f'A{r}', o[0])
    img(ws, f'B{r}', f'{IMG}/{o[1]}.png', 90, 60)
    for c, v in zip('CDEFG', o[2:]):
        put(ws, f'{c}{r}', v)
put(ws, f'A{4+len(offers)}', 'Nguồn: ABTestingConfig (giá trị mặc định) [data]; ForcedOfferController hằng số [code]. Remote config có thể đổi.', wrap=False)
width(ws, 'F', 30); width(ws, 'G', 18)

# ---------- Data_IAP
pkgs = [('packedloop.coinpack1', 'Coin Pack 1', '1000 coins', 'CONSUMABLE', 1.99), ('packedloop.coinpack2', 'Coin Pack 2', '5000 coins', 'CONSUMABLE', 7.99),
        ('packedloop.coinpack3', 'Coin Pack 3', '10000 coins', 'CONSUMABLE', None), ('packedloop.coinpack4', 'Coin Pack 4', '25000 coins', 'CONSUMABLE', None),
        ('packedloop.coinpack5', 'Coin Pack 5', '50000 coins', 'CONSUMABLE', None), ('packedloop.coinpack6', 'Coin Pack 6', '100000 coins', 'CONSUMABLE', None),
        ('packedloop.endgameoffer', 'End Game Offer', 'Fail offer', 'CONSUMABLE', 5.99), ('packedloop.removeads', 'Remove Ads', 'Remove interstitial ads', 'NON_CONSUMABLE', None),
        ('packedloop.removeadsbundle1', 'Remove Ads Bundle', 'No ads + items', 'NON_CONSUMABLE', 5.99), ('packedloop.beginnerpackbundle', 'Beginner Pack', 'Bundle', 'CONSUMABLE', 9.99),
        ('packedloop.propackbundle', 'Pro Pack', 'Bundle', 'CONSUMABLE', 19.99), ('packedloop.veteranpackbundle', 'Veteran Pack', 'Bundle', 'CONSUMABLE', None),
        ('packedloop.masterpackbundle', 'Master Pack', 'Bundle', 'CONSUMABLE', None), ('packedloop.championpackbundle', 'Champion Pack', 'Bundle', 'CONSUMABLE', None),
        ('packedloop.welcomeoffer', 'Welcome Offer', 'Welcome', 'CONSUMABLE', None)] + \
       [(f'packedloop.removeadsbundle{k+2}', f'No Ads Bundle {k+1}', 'No ads + items', 'NON_CONSUMABLE', None) for k in range(9)] + \
       [(f'packedloop.welcomeoffer{k+1}', f'Welcome Pack {k+1}', 'Welcome', 'CONSUMABLE', 8.99 if k == 7 else None) for k in range(9)] + \
       [(f'packedloop.ladderoffer{k+1}', f'Ladder Offer {k+1}', 'Hidden Treasure tier', 'CONSUMABLE', 2.99 if k == 0 else None) for k in range(6)] + \
       [(f'packedloop.endlesstreasure{k+1}', f'Endless Treasure {k+1}', 'Endless tier', 'CONSUMABLE', None) for k in range(5)]
wa, wi = wb['Data_IAP (Android)'], wb['Data_IAP (iOS)']
for i, (pid, nm, desc, tp, pr) in enumerate(pkgs):
    r = 2 + i
    put(wa, f'A{r}', 'com.loop.packedloop', wrap=False); put(wa, f'B{r}', pid, wrap=False); put(wa, f'C{r}', nm, wrap=False); put(wa, f'D{r}', desc, wrap=False)
    put(wa, f'E{r}', int(round(pr * 100)) if pr else 'chưa có', wrap=False)
    put(wa, f'F{r}', 'giá App Store US' if pr else 'giá không có trong build', wrap=False)
    put(wi, f'A{r}', 'com.loop.packedloop', wrap=False); put(wi, f'B{r}', pid, wrap=False); put(wi, f'C{r}', nm, wrap=False); put(wi, f'D{r}', desc, wrap=False)
    put(wi, f'E{r}', tp, wrap=False); put(wi, f'F{r}', pr if pr else 'chưa có', wrap=False); put(wi, f'G{r}', 'en-US', wrap=False)
    put(wi, f'H{r}', 'Teardown: product id từ InAppPurchaseConfig [data]', wrap=False)
for w in (wa, wi): width(w, 'B', 34); width(w, 'C', 22)

# ---------- IAA
ws = wb['IAA']
seg = json.loads(AB['interstitial_segment_config_json'])['segments'][0]
ws.unmerge_cells('A11:A12')
rows = [
    ('AOA', 'App open (MAX)', 'chưa có', 'chưa có', '—', 'chưa có', 'Có event OnAppOpenAd* trong code; không thấy key config [code]'),
    ('Banner', 'Gameplay', 0, '—', '—', '—', 'AdvertisementConfig: ShouldShowBanner = true, MinLevelToShowBanner = 0 (ObscuredBool/Int đã giải) [data]; có hiện thật hay không cần chơi'),
    ('Inter', 'Sau level (win)', seg['minLevel'], 1, 1, seg['frequency'], f'interstitial_segment_config_json (ecpmAbove 0) [data]. Key cũ: interstitial_min_level = {AB["interstitial_min_level"]}, interstitial_frequency = {AB["interstitial_frequency"]} s, first = {AB["first_interstitial_frequency"]} s'),
    ('Inter', 'Retry / fail', AB['interstitial_fail_restart_min_level'], '—', '—', seg['frequency'], 'interstitial_fail_restart_min_level = 0 [data]'),
    ('Ad Break', 'Trước interstitial', 0, '—', '—', 240, 'AdvertisementConfig: ShouldShowAdBreak = true, first 600 s, mỗi 240 s [data]'),
    ('Rewarded', 'X2 Coin khi thắng', AB['level_success_claim_rewarded_button_unlock_level_id'], '—', '—', '—', f'quota chung {AB["rewarded_daily_limit"]}/ngày'),
    ('Rewarded', '+1 tim', AB['life_rewarded_unlock_level_id'], '—', '—', '—', 'LifePurchaseRewarded'),
    ('Rewarded', 'Revive', 'chưa có', '—', '—', '—', 'LevelReviveRewarded (A/B ReviveWithRewarded)'),
    ('Rewarded', 'Mua booster', 'chưa có', '—', '—', '—', 'BoosterPurchaseRewarded'),
    ('Rewarded', 'Extra slot', 'chưa có', '—', '—', '—', 'ExtraSlotRewarded'),
    ('Rewarded', 'Gameplay', 'chưa có', '—', '—', '—', 'GameplayRewarded'),
]
put(ws, 'G8', 'Note', bold=True)
for i, rw in enumerate(rows):
    r = 9 + i
    copy_row_style(ws, 11, r, 6)
    for c, v in zip('ABCDEFG', rw):
        put(ws, f'{c}{r}', v)
put(ws, 'A21', f'Mạng: AppLovin MAX. Ngưỡng eCPM segment: {AB["ecpm_segment_thresholds"]} (hiện 1 segment). Ad-free {AB["post_purchase_ad_free_hours"]} h sau khi mua IAP. "chưa có" = cần chơi để đo.', wrap=False)
width(ws, 'G', 70)
for _ws in wb.worksheets:
    extend_validations(_ws, _ws.max_row)
wb.save(DST)
print('monetize ok')
