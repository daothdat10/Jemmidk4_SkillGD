"""Fill [Game] Remote Config.xlsx: Jemmidk4 key set → Parking Loop equivalent values, then the game's own keys."""
import json, sys
import openpyxl
from gddlib import put, width, copy_row_style

SRC, DST = sys.argv[1], sys.argv[2]
AB = json.load(open('ab.json')); C = json.load(open('consts.json'))
G = lambda k: C['GameConstants.TOKEN_' + k]
seg = json.loads(AB['interstitial_segment_config_json'])['segments'][0]
wb = openpyxl.load_workbook(SRC); ws = wb['Sheet1']
NA = 'không có'
# row: (value H, note K)
V = {
 3: (seg['minLevel'], f'interstitial_segment_config_json.minLevel [data]; key cũ interstitial_min_level = {AB["interstitial_min_level"]}'),
 4: (AB['interstitial_fail_restart_min_level'], 'interstitial_fail_restart_min_level [data]'),
 5: (NA, 'Không thấy key riêng [data]'),
 6: (NA, 'Không thấy key riêng [data]'),
 7: (seg['frequency'], f'segment.frequency [data]; key cũ interstitial_frequency = {AB["interstitial_frequency"]}, first_interstitial_frequency = {AB["first_interstitial_frequency"]}, interstitial_frequency_ad = {AB["interstitial_frequency_ad"]}'),
 8: (NA, 'Không thấy [data]'),
 9: ('TRUE', 'AdvertisementConfig.ShouldShowAdBreak = true, first 600 s, mỗi 240 s [data]'),
 10: (0, 'AdvertisementConfig.ShouldShowBanner = true, MinLevelToShowBanner = 0 [data]; chưa xác nhận banner hiện thật'),
 11: (NA, 'Có code App Open (MAX) nhưng không có key [code]'),
 12: ('20, 60, 100', 'level_success_gold_reward_amount = 20 × level_gold_multiplier_ab 1 / hard 3 / super_hard 5 [data]'),
 13: (AB['level_success_claim_rewarded_button_unlock_level_id'], 'level_success_claim_rewarded_button_unlock_level_id [data]'),
 14: ('chưa có (cần chơi)', 'Vị trí UI không có trong config'),
 15: ('2, 2, 2', 'Nút "X2 Coin" [data]'),
 16: (AB['rewarded_daily_limit'], 'rewarded_daily_limit [data]'),
 # Booster 1 = Extra Capacity
 17: (AB['power_up_ui_tutorial_ab_extra_conveyor'], 'Booster 1 = Extra Capacity. power_up_ui_tutorial_ab_extra_conveyor [data]'),
 18: (G('BOOSTER_DEFAULT_AMOUNT'), 'TOKEN_BOOSTER_DEFAULT_AMOUNT = 3 [code, ý nghĩa inferred]'),
 19: ('chưa có', 'BoosterPurchaseRewarded tồn tại, level mở chưa thấy [code]'),
 20: (NA, ''), 21: (AB['rewarded_daily_limit'], 'quota chung'), 22: (NA, ''), 23: ('1 [inferred]', ''),
 24: (G('BOOSTER_EXTRA_SLOT_PRICE_GOLD'), 'TOKEN_BOOSTER_EXTRA_SLOT_PRICE_GOLD [code]'), 25: (NA, 'Chỉ có giá x1'),
 # Booster 2 = Shuffle
 26: (AB['power_up_ui_tutorial_ab_shuffle'], 'Booster 2 = Shuffle. power_up_ui_tutorial_ab_shuffle [data]'),
 27: (G('BOOSTER_DEFAULT_AMOUNT'), '[code, inferred]'), 28: ('chưa có', ''), 29: (NA, ''), 30: (AB['rewarded_daily_limit'], 'quota chung'), 31: (NA, ''), 32: ('1 [inferred]', ''),
 33: (G('BOOSTER_SHUFFLE_PRICE_GOLD'), 'TOKEN_BOOSTER_SHUFFLE_PRICE_GOLD [code]'), 34: (NA, ''),
 # Booster 3 = Hand
 35: (AB['power_up_ui_tutorial_ab_select_shooter'], 'Booster 3 = Hand (Select Shooter). power_up_ui_tutorial_ab_select_shooter [data]'),
 36: (G('BOOSTER_DEFAULT_AMOUNT'), '[code, inferred]'), 37: ('chưa có', ''), 38: (NA, ''), 39: (AB['rewarded_daily_limit'], 'quota chung'), 40: (NA, ''), 41: ('1 [inferred]', ''),
 42: (G('BOOSTER_SELECT_PRICE_GOLD'), 'TOKEN_BOOSTER_SELECT_PRICE_GOLD [code]'), 43: (NA, ''),
 # Booster 4 = Hammer
 44: ('chưa có', 'Booster 4 = Hammer: chỉ thấy trong phần thưởng, không có trong BoosterTypes [code]'),
 45: (NA, ''), 46: (NA, ''), 47: (NA, ''), 48: (NA, ''), 49: (NA, ''), 50: (NA, ''), 51: (NA, 'Không bán bằng vàng'), 52: (NA, ''),
 # Add box = extra slot
 53: ('chưa có', 'Vị trí đặc biệt = Extra slot khi revive [code]'), 54: ('chưa có', 'ExtraSlotRewarded'), 55: (NA, ''), 56: (AB['rewarded_daily_limit'], 'quota chung'), 57: (NA, ''),
 58: (G('GOLD_EXTRA_SLOT_PRICE_GOLD'), 'TOKEN_GOLD_EXTRA_SLOT_PRICE_GOLD [code]'),
 59: ('chưa có', f'end_game_offer_ab = {AB["end_game_offer_ab"]} [data]'), 60: ('chưa có', 'LevelReviveRewarded (A/B) [code]'), 61: (NA, ''), 62: (AB['rewarded_daily_limit'], 'quota chung'), 63: (NA, ''),
 64: ('900, 1900, 2900, 3900…', 'TOKEN_GOLD_REVIVE_PRICE_START 900 + INTERVAL 1000 [code]'),
 65: (G('LIFE_UNIT_FILL_SECONDS') // 60, 'TOKEN_LIFE_UNIT_FILL_SECONDS = 1800 [code]'),
 66: (AB['life_rewarded_unlock_level_id'], 'life_rewarded_unlock_level_id [data]'), 67: (NA, ''), 68: (AB['rewarded_daily_limit'], 'quota chung'), 69: (NA, ''),
 70: (G('LIFE_DAILY_PURCHASE_WITH_GOLD_PRICE_START'), f'Refill {G("LIFE_DAILY_PURCHASE_WITH_GOLD_REWARD_AMOUNT")} tim, tối đa {G("LIFE_DAILY_PURCHASE_COUNT")} lần/ngày [code]'),
 71: (AB['rate_us_first_show_level'], 'rate_us_first_show_level [data]'), 72: (AB['rate_us_show_frequency'], 'rate_us_show_frequency [data]'),
 73: (NA, 'Không thấy in-app update [code]'), 74: (NA, ''), 75: (NA, ''),
 76: ('xem phần Parking Loop bên dưới', 'welcome_offer_*, no_ads_offer_*, ladder_offer_*, endless_treasure_*, forced_offer_*'),
 77: ('xem phần Parking Loop bên dưới', '*_enabled_ab, *_unlock_level, *_config_json cho từng event'),
 78: ('chưa có (cần chơi)', 'Không thấy key vàng khởi đầu'), 79: ('chưa có', ''), 80: (NA, 'Có Crosstales OnlineCheck nhưng không thấy key level'),
 81: (NA, 'Không ghi mật khẩu cheat của game khác'), 82: (AB['return_to_menu_after_success_level_iap'], f'return_to_menu_after_success_level_iap = 11 (user IAP); TOKEN_RETURN_TO_MENU_AFTER_SUCCESS_LEVEL = {G("RETURN_TO_MENU_AFTER_SUCCESS_LEVEL")} [data][code]'),
 83: (NA, ''),
}
put(ws, 'K2', 'Note (Parking Loop teardown)', bold=True)
for r, (v, n) in V.items():
    put(ws, f'H{r}', v)
    put(ws, f'K{r}', n or 'Không thấy tương đương [data]')
width(ws, 'K', 60)

# Game's own keys
start = 88
put(ws, f'A{start}', 'PARKING LOOP — TOÀN BỘ KEY MẶC ĐỊNH (ABTestingConfig, build 567)', bold=True, size=14, wrap=False)
hdr = start + 1
for c, h in zip('ABCEFGHJ', ['STT', 'Checklist', 'Group', 'Remote Config Key', 'Paramater Key', 'Platform', 'Value', 'Ý nghĩa (teardown)']):
    put(ws, f'{c}{hdr}', h, bold=True)
MEAN = {
 'golden_pass_config_json': 'Bảng thưởng Golden Pass 31 mốc (free/premium, unlockFrequency)', 'medal_streak_rewards_json': 'Thưởng Medal Streak 25 mốc',
 'streak_race_config_json': 'Thưởng xếp hạng Bloom Race', 'interstitial_segment_config_json': 'Ad segment theo eCPM: minLevel, frequency, rewarded unlock',
 'endless_treasure_rewards_json': 'Chuỗi Endless Treasure (free/IAP tier)', 'repeat_levels_start_level_id': 'Level đầu pool lặp', 'repeat_max_level_id': 'Level cuối pool lặp',
 'level_timer_ab': 'Bật level tính giờ', 'cheat_detection_status': 'Bật ACTk cheat detection', 'level_version': 'Phiên bản bộ level',
 'player_move_ab': 'A/B cách di chuyển xe', 'booster_type_shuffle_ab': 'A/B booster Shuffle', 'difficulty_intro_ab': 'A/B giới thiệu độ khó',
 'unit_fail_to_send_feedback': 'Feedback khi gửi xe thất bại', 'metica_ad_logic': 'Bật Metica ad logic', 'soundtrack_enabled': 'Nhạc nền',
}
for i, (k, v) in enumerate(AB.items()):
    r = hdr + 1 + i
    copy_row_style(ws, 4, r, 11)
    grp = 'Ads' if any(x in k for x in ('interstitial', 'rewarded', 'ecpm', 'ad_', 'ads')) else 'Event' if any(x in k for x in ('medal', 'road_rush', 'ring_toss', 'streak', 'tree_climb', 'sea_race', 'golden', 'passive')) else 'Offer' if any(x in k for x in ('offer', 'welcome', 'endless', 'ladder', 'purchase', 'iap')) else 'Level/Gameplay'
    put(ws, f'A{r}', i + 1); put(ws, f'B{r}', False); put(ws, f'C{r}', grp); put(ws, f'E{r}', 'ABTestingConfig'); put(ws, f'F{r}', k)
    put(ws, f'G{r}', 'Firebase'); put(ws, f'H{r}', v if not isinstance(v, str) or len(v) < 32000 else v[:32000], wrap=isinstance(v, str) and len(v) < 200)
    put(ws, f'J{r}', MEAN.get(k, k.replace('_', ' ')))
    ws.row_dimensions[r].height = 30 if isinstance(v, str) and v.startswith('{') else None
wb.save(DST)
print('remote ok', len(AB))
