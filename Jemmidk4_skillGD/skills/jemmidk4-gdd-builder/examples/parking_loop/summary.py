import json,glob,collections,csv,re,statistics
COL={0:'None',1:'Red',2:'Yellow',3:'Turquoise',4:'LightBlue',5:'Green',6:'Brown',7:'Lavender',8:'Pink',9:'Orange',10:'Black',11:'Purple',12:'Magenta',13:'White',14:'Cream',15:'Blue'}
def feats(j):
    pf=j['pf']; ui=j['ui']; cp=pf.get('cp',4)
    sd=pf.get('sd',[]); U=ui.get('u',[]); C=ui.get('c',[])
    r=dict(li=j['li'],variant=j.get('level_ab_variant',''),diff=j.get('ld',0),time_limit=j.get('lt',0),cap=cp,track=pf.get('tl',5),pf_ic=int(bool(pf.get('ic',False))))
    r['lanes']=len(sd)
    r['lane_rows']=len(set(s.get('p',{}).get('y',0) for s in sd))
    r['lane_cols']=len(set(s.get('p',{}).get('x',0) for s in sd))
    pre=0;hid_se=0;keys=0;dbl=0;elev=0;elev_cars=0;curt=0;curt_need=0;barrier=0;colored=0;iced=0;ice_total=0;garage=0
    colors=collections.Counter()
    for s in sd:
        se=s.get('se',[]) or []
        pre+=len(se); hid_se+=sum(e.get('h',False) for e in se); keys+=sum(e.get('k',False) for e in se)
        for e in se: colors[e.get('c',0)]+=1
        if s.get('elv'):
            elev+=1
            for lv in s['elv']:
                elev_cars+=len(lv.get('se',[]) or [])
                for e in lv.get('se',[]) or []: colors[e.get('c',0)]+=1; keys+=e.get('k',False)
        sot=s.get('sot',[]) or []
        barrier+=1 in sot; colored+=2 in sot; iced+=3 in sot; curt+=4 in sot
        if s.get('cd'): curt_need+=s['cd'].get('v',0)
        ice_total+=s.get('ic',0) or 0
        garage+= (s.get('t',0)==1)
    r.update(prefilled=pre,hidden_lane_cars=hid_se,keys=keys,elevators=elev,elevator_cars=elev_cars,barrier_lanes=barrier,colored_lanes=colored,iced_lanes=iced,ice_hits=ice_total,curtain_lanes=curt,curtain_paints=curt_need,locked_lanes=garage)
    r['queue_cars']=len(U); r['columns']=len(set(u.get('p',{}).get('x',0) for u in U)) if U else 0
    r['max_column_depth']=max(collections.Counter(u.get('p',{}).get('x',0) for u in U).values()) if U else 0
    r['hidden_cars']=sum(u.get('h',False) for u in U)
    r['locked_cars']=sum(u.get('l',False) for u in U)
    r['connected_cars']=sum(1 for u in U if u.get('cn',{}).get('x',-1)>=0)
    r['generators']=sum(1 for u in U if u.get('sg',0)>0); r['generated_cars']=sum(u.get('sg',0) for u in U)
    r['double_cars']=sum(1 for u in U if u.get('et',0)>0)+sum(1 for s in sd for e in (s.get('se') or []) if e.get('et',0)>0)
    r['cabins']=sum(1 for c in C if c.get('uc',0)>0)
    for u in U: colors[u.get('co',0)]+=1
    r['colors']=len(colors); r['total_cars']=sum(colors.values())+r['generated_cars']
    r['color_list']='/'.join(COL[c] for c,_ in colors.most_common())
    r['conserved']=int(all(v%cp==0 for v in colors.values()))
    r['matches']=round(r['total_cars']/cp,1)
    return r
rows=[]
for f in sorted(glob.glob('levels/*.json')):
    n=f.split('/')[-1][:-5]; j=json.load(open(f)); r=feats(j); r['asset']=n; rows.append(r)
keys=['asset']+[k for k in rows[0] if k!='asset']
main=[r for r in rows if re.fullmatch(r'Level_\d{4}',r['asset'])]
main.sort(key=lambda r:r['li'])
for i,r in enumerate(main,1): r['play_order']=i
keys2=['play_order']+keys
with open('export/levels_summary.csv','w',newline='') as fo:
    w=csv.DictWriter(fo,keys2); w.writeheader(); [w.writerow(r) for r in main]
with open('export/levels_all_assets.csv','w',newline='') as fo:
    w=csv.DictWriter(fo,keys); w.writeheader(); [w.writerow({k:r[k] for k in keys}) for r in rows]
json.dump(main,open('main.json','w'))
print(len(main),len(rows))
# checks
print('diff vs li%10', collections.Counter((r['diff'],r['li']%10) for r in main).most_common(20))
print('conserved main', sum(r['conserved'] for r in main))
for k in ['time_limit','cap','track','pf_ic','lane_rows']: print(k, collections.Counter(r[k] for r in main))
