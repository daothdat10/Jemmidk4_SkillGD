"""Parking Loop inventory: every list the teardown extracted, with the sheet it must land in."""
import json, re, glob
AB = json.load(open('ab.json')); T = json.load(open('types.json'))
M = json.load(open('main.json'))
lit = open('literals.txt', encoding='utf8', errors='replace').read().splitlines()
seqs = sorted({l for l in lit if re.fullmatch(r'[A-Z][A-Za-z ]+ (Sequence|Animation)', l) and 'NULL' not in l})
clips = sorted(set(json.load(open('clips.json'))))
pages = sorted({t['name'] for t in T if t['asm'] == 'Assembly-CSharp.dll' and re.search(r'(Page|Popup|PopupController)$', t['name'])
                and 'Editor' not in t['name'] and not t['name'].startswith('Base') and t['name'] not in ('Page', 'Popup', 'PopupController')})
iap = []
for l in open('cfg/InAppPurchaseConfig.txt'):
    m = re.search(r"STR '(packedloop\.[a-z0-9]+)'", l)
    if m and m.group(1) not in iap: iap.append(m.group(1))
sfx = ['UnselectableCar_1', 'LevelFail', 'UnitShootSound_withoutBass', 'BoxBreak', 'coin_start', 'Success Complete', 'coin', 'CarPick_S3C3', 'GoldCollect_1', 'gameplay-music-loop', 'UnitToTilePlacementStartSound', 'lane-match', 'UnitShootSound', 'pop_up_1']
cat = lambda name, file, sheet, cols, start, items, **kw: dict(name=name, file=file, sheet=sheet, cols=cols, start_row=start, items=items, **kw)
inv = dict(game='Parking Loop', categories=[
 cat('boosters', 'Core Gameplay', 'Booster', ['A'], 3, ['Extra Capacity', 'Shuffle', 'Hand', 'Hammer', 'Merge', 'Magnet']),
 cat('blockers', 'Core Gameplay', 'Blocker', ['B'], 3, ['Hidden Car', 'Garage', 'Connected Cars', 'Barrier', 'Colored Lane', 'Key Lock', 'Iced Lane', 'Double Parking', 'Elevator', 'Car Generator', 'Curtain']),
 cat('tutorials', 'Core Gameplay', 'Tutorial', ['A'], 2, ['Core', 'Booster Extra Capacity', 'Booster Shuffle', 'Booster Hand', 'Hidden Car', 'Garage', 'Connected Cars', 'Barrier', 'Colored Lane', 'Key Lock', 'Iced Lane', 'Double Parking', 'Elevator', 'Car Generator']),
 cat('progression levels', 'Core Gameplay', 'Progression', ['A'], 3, [str(r['li']) for r in M], exact=True),
 cat('gold sinks', 'Monetize', 'Currency', ['A'], 4, ['Extra Capacity', 'Shuffle', 'Hand', 'Revive lần 1', 'Revive lần 2', 'Revive lần 3', 'Extra slot', 'Refill 5 tim']),
 cat('shop SKUs', 'Monetize', 'Shop and Packs', ['B'], 4, iap, exact=True),
 cat('IAP Android', 'Monetize', 'Data_IAP (Android)', ['B'], 2, iap, exact=True),
 cat('IAP iOS', 'Monetize', 'Data_IAP (iOS)', ['B'], 2, iap, exact=True),
 cat('offers', 'Monetize', 'Offer', ['A'], 3, ['Welcome Offer', 'No Ads', 'End Game', 'Hidden Treasure', 'Endless Treasure', 'Golden Pass', 'In-App Offer', 'Daily gift', 'Bonus Bank']),
 cat('ad placements', 'Monetize', 'IAA', ['A', 'B'], 9, ['AOA', 'Banner', 'Win', 'Retry', 'Ad Break', 'X2 Coin', '+1 tim', 'Revive', 'booster', 'Extra slot', 'Gameplay']),
 cat('remote config keys', 'Remote Config', 'Sheet1', ['F'], 90, list(AB.keys()), exact=True),
 cat('levels (order)', 'Level Design & Optimize', 'Level order', ['A'], 2, [str(r['li']) for r in M], exact=True),
 cat('levels (data)', 'Level Design & Optimize', 'Data', ['A'], 2, [str(r['li']) for r in M], exact=True),
 dict(name='live-ops features', file_per_item='* - {item}.xlsx', items=['Golden Pass', 'Bloom Race', 'Hidden Treasure', 'Endless Treasure', 'Medal Streak', 'Road Rush', 'Duck Fest', 'Sea Race', 'Fungi Rise']),
 cat('screens (UI pages/popups)', 'Resource Order', 'Screen Order', ['B'], 2, pages),
 cat('anim sequences', 'Resource Order', 'AnimFX Order', ['B'], 2, seqs),
 cat('animation clips', 'Resource Order', 'AnimFX Order', ['B'], 2, clips),
 cat('sound clips', 'Resource Order', 'SoundFX Order', ['F'], 2, sfx),
 cat('resource boosters', 'Resource Order', 'Booster', ['B'], 2, ['Extra Capacity', 'Shuffle', 'Hand', 'Hammer', 'Merge', 'Magnet']),
 cat('resource blockers', 'Resource Order', 'Blocker', ['B'], 2, ['Hidden Car', 'Garage', 'Connected Cars', 'Barrier', 'Colored Lane', 'Key Lock', 'Iced Lane', 'Double Parking', 'Elevator', 'Car Generator', 'Curtain']),
])
json.dump(inv, open('inventory.json', 'w'), ensure_ascii=False, indent=1)
print({c['name']: len(c['items']) for c in inv['categories']})
