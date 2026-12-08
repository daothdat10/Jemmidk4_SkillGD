"""Fill [Game] Level Design & Optimize.xlsx with all levels in play order + a structural eDiff index (formulas)."""
import json, csv, sys, glob, re, collections
import openpyxl
from openpyxl.chart import LineChart, BarChart, Reference
from openpyxl.styles import Font
from gddlib import put, note, width

SRC, DST = sys.argv[1], sys.argv[2]
M = json.load(open('main.json'))
notes = {int(r['level']): r['read'] for r in csv.DictReader(open('export/notes.csv'))}
variants = collections.defaultdict(list)
for f in glob.glob('levels/*.json'):
    m = re.match(r'Level_(\d+)(?:_(\w+))?$', f.split('/')[-1][:-5]); variants[int(m.group(1))].append(m.group(2) or 'a')
wb = openpyxl.load_workbook(SRC)
AR = Font(name='Arial', size=10)

# ---------- Overview
ws = wb['Overview']
F = [('Lanes × cp', 'Số làn đỗ và sức chứa mỗi làn (pf.sd, pf.cp). Chuẩn 5 × 5 từ L6; cp 3 ở Double Parking.', 'Level JSON'),
     ('Total cars', 'Tổng xe = xe đỗ sẵn trong làn + hàng chờ + xe generator. Trung vị L21+ = 45.', 'levels_summary.csv'),
     ('Colors', 'Số màu khác nhau trong level (15 màu có thể). Trung vị 8.', 'Level JSON'),
     ('Queue cars / columns / depth', 'Xe trong hàng chờ, số cột, độ sâu cột lớn nhất. Trung vị 18 / 3 / 6.', 'ui.u, ui.c'),
     ('Hidden', 'Xe ẩn ở hàng chờ (u.h) + trong làn (se.h).', 'Level JSON'),
     ('Obstacle units', 'Tổng đơn vị obstacle: xe nối, garage, barrier, làn màu, khoá, làn băng + số lần băng, elevator, generator.', 'levels_summary.csv'),
     ('Lane mix', 'Số màu trung bình mỗi làn lúc bắt đầu (độ trộn). 3.67 normal, 4.0 hard.', 'levels_summary.csv'),
     ('Difficulty flag (ld)', '0 Normal / 1 Hard (số tận cùng 4) / 2 Super Hard (tận cùng 9) / 3 Ultra (chỉ pool repeat).', 'Level JSON + GameConstants'),
     ('eDiff (structural)', "Chỉ số cấu trúc = Σ trọng số × giá trị chuẩn hoá min–max (sheet 'Trọng số'), chia 6 mức theo phân vị. Chưa hiệu chỉnh bằng chơi.", 'Công thức trong sheet Data')]
for i, (f, d, t) in enumerate(F):
    r = 3 + i
    put(ws, f'B{r}', f, bold=True); put(ws, f'C{r}', d); put(ws, f'D{r}', t)

# ---------- Data (raw metrics, formulas for index)
ws = wb['Data']
H = ['Level', 'Asset', 'ld', 'cp', 'Lanes', 'Total cars', 'Colors', 'Queue cars', 'Max depth', 'Hidden (queue+lane)', 'Obstacle units', 'Lane mix', 'eDiff index', 'Columns', 'Conserved', 'Matches']
for j, h in enumerate(H):
    c = ws.cell(1, j + 1, h); c.font = Font(name='Arial', size=10, bold=True)
for i, r in enumerate(M):
    row = i + 2
    vals = [r['li'], f"Level_{r['li']:04d}", r['diff'], r['cap'], r['lanes'], r['total_cars'], r['colors'], r['queue_cars'], r['max_column_depth'],
            r['hidden_cars'] + r['hidden_lane_cars'], r['obstacle_units'], r['lane_mix'], None, r['columns'], r['conserved'], r['matches']]
    for j, v in enumerate(vals):
        c = ws.cell(row, j + 1, v); c.font = AR
    ws.cell(row, 13, f"=ROUND(SUMPRODUCT('Trọng số'!$B$3:$H$3,(F{row}:L{row}-'Trọng số'!$B$4:$H$4)/('Trọng số'!$B$5:$H$5-'Trọng số'!$B$4:$H$4)),3)").font = AR
last = len(M) + 1
for col, w in zip('ABCDEFGHIJKLMNOP', [7, 12, 5, 5, 6, 9, 7, 9, 8, 11, 11, 8, 10, 8, 9, 8]):
    width(ws, col, w)
ws.freeze_panes = 'C2'

# ---------- Trọng số
ws = wb['Trọng số']
metrics = ['Total cars', 'Colors', 'Queue cars', 'Max depth', 'Hidden', 'Obstacle units', 'Lane mix']
weights = [0.25, 0.15, 0.15, 0.10, 0.10, 0.15, 0.10]
cols = 'FGHIJKL'
put(ws, 'A1', 'Trọng số eDiff (cấu trúc) — chỉnh hàng 3 để thay đổi chỉ số; mọi cột eDiff tự tính lại.', bold=True, wrap=False)
put(ws, 'A2', 'Metric', bold=True); put(ws, 'A3', 'Weight', bold=True); put(ws, 'A4', 'Min', bold=True); put(ws, 'A5', 'Max', bold=True)
for j, (m, w, dc) in enumerate(zip(metrics, weights, cols)):
    c = chr(ord('B') + j)
    put(ws, f'{c}2', m, bold=True)
    put(ws, f'{c}3', w); ws[f'{c}3'].font = Font(name='Arial', size=10, color='0000FF')
    put(ws, f'{c}4', f'=MIN(Data!{dc}2:{dc}{last})'); put(ws, f'{c}5', f'=MAX(Data!{dc}2:{dc}{last})')
put(ws, 'I3', '=SUM(B3:H3)'); put(ws, 'I2', 'Tổng', bold=True)
note(ws, 'B3', 'Trọng số do teardown đặt (giả định), ưu tiên số xe vì là lever có tương quan cao nhất với nhãn Hard (Spearman rho 0.34). Chỉnh tự do.')
put(ws, 'A7', 'Ngưỡng mức eDiff (phân vị của eDiff index)', bold=True, wrap=False)
labels = ['Dễ', 'Trung bình dễ', 'Trung bình', 'Trung bình khó', 'Khó', 'Rất khó']
for k in range(1, 6):
    put(ws, f'A{7+k}', f'≤ P{round(k*100/6)} → {labels[k-1]}')
    put(ws, f'B{7+k}', f'=PERCENTILE(Data!$M$2:$M${last},{k}/6)'); ws[f'B{7+k}'].number_format = '0.000'
put(ws, 'A13', f'> P83 → {labels[5]}')
put(ws, 'A15', 'Lever vs nhãn khó (L21–335, median Normal / Hard / Super Hard, Spearman rho) [data]', bold=True, wrap=False)
lev = [('Total cars', 45, 50, 50, 0.34), ('Queue cars', 18, 21, 20, 0.31), ('Max depth', 6, 7, 7, 0.29), ('Colors', 8, 9, 9, 0.20), ('Matches', 9, 10, 10, 0.19), ('Lane mix', 3.67, 4.0, 4.0, 0.14), ('Hidden (queue)', 0, 0, 5, 0.11), ('Lanes', 5, 5, 6, 0.12)]
for c, h in zip('ABCDE', ['Lever', 'Normal', 'Hard', 'Super Hard', 'rho']):
    put(ws, f'{c}16', h, bold=True)
for i, rw in enumerate(lev):
    for c, v in zip('ABCDE', rw):
        put(ws, f'{c}{17+i}', v)
width(ws, 'A', 28)

# ---------- Level order
ws = wb['Level order']
note(ws, 'D1', 'Teardown: D/E là thông số cấu trúc từ level data, không phải số đo của tester (chưa playtest).')
note(ws, 'F1', 'Teardown: Type = kiểu bố cục bãi (Standard / Double Parking / Elevator). Danh sách DV gốc (Cube/Model/Glass) thuộc dự án khác.')
note(ws, 'G1', "Teardown: eDiff = mức theo chỉ số cấu trúc (sheet Data cột M, ngưỡng ở sheet 'Trọng số'). Công thức, tự cập nhật khi đổi trọng số.")
for i, r in enumerate(M):
    row = i + 2
    li = r['li']; drow = i + 2
    typ = 'Double Parking' if r['pf_ic'] else 'Elevator' if r['elevators'] else 'Standard'
    obs = [n for k, n in [('hidden_cars', 'Hidden'), ('hidden_lane_cars', 'Hidden lane'), ('connected_cars', 'Connected'), ('locked_lanes', 'Garage'), ('barrier_lanes', 'Barrier'), ('colored_lanes', 'Colored'), ('locked_cars', 'KeyLock'), ('iced_lanes', 'Iced'), ('elevators', 'Elevator'), ('generators', 'Generator')] if r[k]]
    vals = {'A': li, 'B': f'Level_{li:04d}', 'C': 'Biến thể trong build: ' + ', '.join(sorted(set(variants[li]))),
            'D': f"{r['lanes']}×{r['cap']} · {r['total_cars']} xe · {r['colors']} màu", 'E': f"Chờ {r['queue_cars']}/{r['columns']} cột · obstacle {r['obstacle_units']}",
            'F': typ, 'H': {1: 'Hard', 2: 'Super Hard'}.get(r['diff'], ''), 'I': 'build 567',
            'J': f"tl=5; cp={r['cap']}; mix={r['lane_mix']}", 'K': 'OK' if r['conserved'] else 'Tổng màu lệch cp',
            'L': notes.get(li) or ('Obstacle: ' + ', '.join(obs) if obs else '')}
    for c, v in vals.items():
        cell = ws[f'{c}{row}']; cell.value = v if v != '' else None; cell.font = AR
    ws[f'G{row}'] = (f"=IF(Data!M{drow}<='Trọng số'!$B$8,\"Dễ\",IF(Data!M{drow}<='Trọng số'!$B$9,\"Trung bình dễ\",IF(Data!M{drow}<='Trọng số'!$B$10,\"Trung bình\","
                     f"IF(Data!M{drow}<='Trọng số'!$B$11,\"Trung bình khó\",IF(Data!M{drow}<='Trọng số'!$B$12,\"Khó\",\"Rất khó\")))))")
    ws[f'G{row}'].font = AR
width(ws, 'B', 12); width(ws, 'L', 80); width(ws, 'J', 22); width(ws, 'K', 16)
ws.freeze_panes = 'B2'

# ---------- Curve
ws = wb['Curve']
put(ws, 'A1', 'Đường cong theo thứ tự chơi (L1–335): tổng xe (cột) và eDiff index (đường). Dữ liệu từ sheet Data.', bold=True, wrap=False)
bc = BarChart(); bc.title = 'Tổng số xe mỗi level'; bc.y_axis.title = 'Xe'; bc.x_axis.title = 'Level'
bc.add_data(Reference(wb['Data'], min_col=6, min_row=1, max_row=last), titles_from_data=True)
bc.set_categories(Reference(wb['Data'], min_col=1, min_row=2, max_row=last))
bc.width, bc.height = 34, 9; bc.gapWidth = 20; bc.legend = None
lc = LineChart(); lc.title = 'eDiff index (cấu trúc)'; lc.y_axis.title = 'Index'; lc.x_axis.title = 'Level'
lc.add_data(Reference(wb['Data'], min_col=13, min_row=1, max_row=last), titles_from_data=True)
lc.set_categories(Reference(wb['Data'], min_col=1, min_row=2, max_row=last))
lc.width, lc.height = 34, 9; lc.legend = None
for ch in (bc, lc):
    ch.roundedCorners = False; ch.x_axis.delete = False; ch.y_axis.delete = False
    ch.title.overlay = False
ws.add_chart(bc, 'A3'); ws.add_chart(lc, 'A22')
put(ws, 'A41', 'Nhịp: Hard ở level tận cùng 4, Super Hard ở tận cùng 9 (từ L14/L19). Plateau kích thước từ L20 (trung vị 45 xe, 8 màu, 5 làn, cp 5). Sau spike, 71% level kế tiếp nhỏ hơn (trung vị −9,5 xe).', wrap=False)

for nm, txt in [('Optimize Timeline', 'Không áp dụng cho teardown: cần lịch cập nhật level nội bộ của Loop Games. Build chỉ cho biết level_version = 1 và cơ chế level remote (GetRemoteLevelVersion, LevelFixConfig).'),
                ('Optimize Level', 'Không áp dụng cho teardown: cần analytics win rate / attempts của game. Build có funnel event FirstTryStart/End, OneMinuteSurvive… (AnalyticsFunnelEventTypes) và ReplayData (ghi lại thao tác) nhưng không có số liệu.'),
                ('Optimize Data', 'Không áp dụng cho teardown: không có dữ liệu người chơi. Có 377 asset biến thể A/B (x, y, z, m, n, b, c, d, l) — danh sách ở levels_all_assets.csv.')]:
    put(wb[nm], 'A1', txt, wrap=False)
wb.save(DST)
print('level ok', len(M))
