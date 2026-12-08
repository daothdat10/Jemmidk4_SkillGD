import json,csv,statistics as st
M=json.load(open('main.json')); by={r['li']:r for r in M}
H={
1:"Tutorial thuần: 2 làn × 4 chỗ, 4 xe trong hàng chờ, 4 màu. Dạy 1 động tác: chạm xe đầu cột → xe chạy vòng → vào làn. Không có cách thua thực tế (tl=5 > số xe).",
2:"Lặp lại L1 với 3 màu, 12 xe: củng cố, không thêm luật. Lần đầu thấy hai làn 'đối xứng' [Blue,Red,Blue,Red] để người chơi nhận ra làn phải đồng màu mới nổ.",
3:"Thêm làn thứ 3 và màu thứ 5, gấp đôi hàng chờ (8 xe). Bắt đầu phải chọn cột nào trước.",
4:"4 làn, 6 màu, 24 xe. Vẫn cp=4: ván ngắn, mỗi lần nổ làn diễn ra nhanh.",
5:"Bước nhảy đầu tiên: cp lên 5, 3 cột, 30 xe, mỗi làn trộn 4 màu (mix 4.0, cao nhất tới lúc này). Đây là level 'thật' đầu tiên.",
6:"5 làn × 5 = kích thước chuẩn sẽ giữ đến L335 (5 làn, cp 5). Booster Extra Capacity mở tutorial ở L6 (power_up_ui_tutorial_ab_extra_conveyor=6).",
7:"Relief + teach: rút về 2 làn, cp4, 18 xe nhưng có 4 xe ẩn trong làn (se.h). Giới thiệu 'xe ẩn trong làn' trên bàn nhỏ.",
8:"Quay lại kích thước chuẩn 35 xe với 10 xe ẩn trong làn: test luật vừa học.",
9:"Giống L8 (35 xe, 5 xe ẩn trong làn). Chuỗi 7-9 là teach → test → test.",
10:"Hidden Car (obstacle chính thức, ObstacleId 2): 8/10 xe hàng chờ là '?', chỉ 2 cột. Màu lộ khi xe lên hàng đầu: buộc người chơi đi 'mù' một phần.",
11:"Kết hợp xe ẩn ở cả hàng chờ (5) lẫn làn (5); mix 4.8 cao nhất onboarding. Shuffle mở ở L11.",
12:"cp=6 lần đầu: làn dài hơn, 42 xe. Cùng số làn nhưng mỗi lần nổ cần 6 xe đồng màu.",
13:"Giữ cp6, bỏ xe ẩn hàng chờ: thở sau L12.",
14:"HARD đầu tiên (ld=1, số tận cùng 4). 40 xe, 8 màu, 15 xe hàng chờ + 15 xe ẩn trong làn + 4 xe ẩn hàng chờ. Độ khó đến từ thông tin ẩn, không từ kích thước.",
15:"Garage (làn khoá màu, SlotType Locked) intro: bàn rút còn 3 làn/25 xe, 2 garage. Hand booster mở ở L15. Relief ngay sau hard.",
16:"Test garage trên bàn chuẩn 5 làn/40 xe, 8 màu.",
17:"Twist: garage + 12 xe ẩn hàng chờ cùng lúc.",
18:"Không obstacle, cp6, 48 xe: level 'thuần kỹ năng' giữa hai spike.",
19:"SUPER HARD đầu tiên (ld=2, tận cùng 9): 4 cột, 20 xe hàng chờ, 11 xe ẩn hàng chờ + 10 xe ẩn làn. Thưởng ×5 vàng.",
20:"Relief kiểu khác: 7 làn, 10 màu (nhiều nhất onboarding) nhưng ít ẩn. Rộng mà dễ đọc.",
21:"Bàn chuẩn 40 xe, ẩn trong làn 10: bình thường.",
22:"4 cột, 20 xe hàng chờ, không ẩn: luyện quản lý track 5 chỗ.",
23:"cp6, 54 xe, 20 xe ẩn trong làn: level normal nặng nhất tới đây.",
24:"HARD: 9 màu + 9 xe ẩn hàng chờ + 2 garage.",
25:"6 làn, 9 màu, không obstacle. Golden Pass / Streak Race mở quanh L25.",
26:"4 cột + 1 garage + 5 ẩn làn.",
27:"Outlier số xe: 66 xe (cp6, 36 xe hàng chờ) nhưng mix thấp 2.6: dài mà dễ, kiểu 'grind' thoả mãn.",
28:"40 xe, 15 ẩn làn.",
29:"SUPER HARD: 50 xe, 25 xe hàng chờ, không obstacle: spike thuần số lượng + track limit.",
30:"Connected Cars intro: bàn rút về 3 làn/25 xe, 5 xe nối. Xe nối 'cùng ra đường' nên chiếm 2 chỗ track.",
50:"Barrier intro (làn đóng vĩnh viễn sau 1 lần nổ). Chuỗi intro chạy 50-56 liên tục.",
70:"Colored Lane intro (làn chỉ nhận màu của nó). Mechanic dùng nhiều nhất: 162/335 level.",
100:"Key Lock intro: chìa trong làn (se.k) mở xe bị khoá ở hàng chờ (u.l). Chuỗi 100-105.",
150:"Iced Lane intro: làn đóng băng cần N lần nổ ở làn khác (ic). Chuỗi 150-158.",
200:"Double Parking intro: 2 hàng làn hai bên đường (p.y=1), cp ép về 3 (CrosswayCapacity=3).",
250:"Elevator intro: làn có nhiều tầng xe (elv); nổ làn → tầng sau đi lên. Chuỗi 250-259.",
300:"Car Generator intro: cột sinh xe mới mỗi lượt (sg). Chuỗi 300-305.",
}
def auto(r):
    s=[]
    s.append(f"{r['lanes']} làn × cp{r['cap']}, {r['total_cars']} xe, {r['colors']} màu, hàng chờ {r['queue_cars']} xe/{r['columns']} cột (sâu {r['max_column_depth']}).")
    ob=[]
    for k,n in [('hidden_cars','xe ẩn hàng chờ'),('hidden_lane_cars','xe ẩn trong làn'),('connected_cars','xe nối'),('locked_lanes','garage'),('barrier_lanes','barrier'),('colored_lanes','làn màu'),('locked_cars','xe khoá'),('iced_lanes','làn băng'),('elevators','elevator'),('generators','generator')]:
        if r[k]: ob.append(f"{r[k]} {n}")
    if r['pf_ic']: ob.append('double parking')
    s.append('Obstacle: '+(', '.join(ob) if ob else 'không')+'.')
    return ' '.join(s)
FIRST={10:'Hidden Car',15:'Garage',30:'Connected Cars',50:'Barrier',70:'Colored Lane',100:'Key Lock',150:'Iced Lane',200:'Double Parking',250:'Elevator',300:'Car Generator'}
# spikes: top total_cars & hard
spikes=sorted(M,key=lambda r:(-r['diff'],-r['total_cars']))[:8]
bands=[(31,50),(51,100),(101,150),(151,200),(201,250),(251,300),(301,335)]
sample=[min([r for r in M if a<=r['li']<=b and r['diff']==0],key=lambda r:abs(r['total_cars']-st.median([x['total_cars'] for x in M if a<=x['li']<=b]))) for a,b in bands]
keyset={**{i:'onboarding' for i in range(1,31)},**{k:'first:'+v for k,v in FIRST.items()}}
for r in spikes: keyset.setdefault(r['li'],'spike')
for r in sample: keyset.setdefault(r['li'],'band sample')
rows=[]
for li,why in sorted(keyset.items()):
    r=by[li]; txt=H.get(li) or (auto(r)+(' Spike: ' if why=='spike' else ' Mẫu dải: ')+('hard/super hard, tăng số xe & độ sâu cột.' if why=='spike' else 'level normal điển hình của dải này.'))
    rows.append(dict(level=li,kind=why,read=txt))
with open('export/notes.csv','w',newline='') as fo:
    w=csv.DictWriter(fo,['level','kind','read']); w.writeheader(); [w.writerow(x) for x in rows]
print(len(rows),[ (x['level'],x['kind']) for x in rows if x['kind'] in ('spike','band sample')])
