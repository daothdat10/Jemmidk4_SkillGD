# Jemmidk4 Game Teardown Suite v3.0

Chủ sở hữu: **jemmidk4**

Bộ 3 skill cho Claude để mổ xẻ game mobile của đối thủ, từ file APK tới bộ GDD hoàn chỉnh.

| Tầng | Skill | Làm gì |
|---|---|---|
| 1 · Dữ liệu | [`jemmidk4-unity-extractor`](jemmidk4-unity-extractor/SKILL.md) | lấy APK qua adb, giải level, dump IL2CPP, đọc cơ chế, báo cáo dữ liệu |
| 2 · Phân tích | [`jemmidk4-level-analyst`](jemmidk4-level-analyst/SKILL.md) | element, độ khó, game feel, feature, economy, báo cáo thiết kế, bộ GDD từ `docs.json` |
| 3 · Tài liệu | [`jemmidk4-gdd-builder`](jemmidk4-gdd-builder/SKILL.md) | bộ GDD Jemmidk4 v3 khớp template chuẩn (7 workbook + mỗi feature một file) tới 100% coverage |

```
APK / thiết bị ─► unity-extractor ─► level-analyst ─► gdd-builder ─► [<Game>] GDD/
                   levels_summary.csv     báo cáo HTML        inventory.json → coverage DONE
```

## Bộ GDD Jemmidk4 v3 (khớp template chuẩn)

Cùng cây thư mục, tên file, tên sheet và header theo cùng thứ tự với bộ template Jemmidk4; phần Jemmidk4 thêm luôn nằm cuối.

```
[<Game>] GDD/
├── [<Game>] Quy chuẩn GDD.xlsx            mục lục · vai trò & thành viên · cấu trúc tài liệu · quy tắc & thuật ngữ · lịch sử chỉnh sửa
├── [<Game>] Balance - Data - Config/
│   ├── Level Design & Optimize            Overview · Level order · Data · Trọng số (eDiff) · Curve · Optimize ×3
│   └── Remote Config                      bộ key chuẩn Jemmidk4 · Game Keys (mọi key của game)
├── [<Game>] Design doc/
│   ├── Core Gameplay                      Edit History · Core Gameplay · Core Mechanic · Booster · Blocker · Heart · Tutorial · Progression · Flowcharts
│   ├── Monetize                           Currency · Shop and Packs · Offer · Data_IAP (Android / iOS) · IAA
│   └── Feature and Liveops/Feature - <Tên>   Changelog · Overview · Join Feature · Mechanic · Rewards · Tutorial · Tracking
└── [<Game>] Resource order/
    └── Resource Order                     Overview · Artstyle · Element Order · Screen Order · Booster · Blocker · AnimFX Order · SoundFX Order
```

- **Một nguồn sự thật**: `jemmidk4-gdd-builder/scripts/gdd_spec.py` định nghĩa mọi workbook, sheet, cột, trường và bảng màu;
  `make_templates.py` sinh template từ đó. Template tự mô tả (sheet ẩn `_jemmidk4`).
- **Bố cục thống nhất**: banner · mục đích · nhóm cột · header (dòng 4) · dữ liệu; 4 loại sheet — table, card, flows, free.
- **Điền theo tên**: `gddlib.Book / Table / card / flow` tìm cột theo header, trường theo nhãn — không địa chỉ ô.
- **Kiểm tra hai lớp**: `coverage.py` đối chiếu inventory **và** cấu trúc (chữ mẫu, trường trống, flow thiếu sơ đồ).
- **Màu dịu mắt**: slate / sage trên nền sáng, chữ than mềm, ô cần điền kem nhạt, ô công thức xanh lá nhạt (xem `jemmidk4-gdd-builder/palette_preview.png`).
- **Flowchart không cần cài thêm**: `mmdc` nếu có, không thì bộ vẽ tích hợp (Pillow).
- **Ví dụ chạy được**: `jemmidk4-gdd-builder/examples/color_stack/` (game giả lập, 231 mục, coverage DONE).
## Cài đặt

Chép cả 3 thư mục `jemmidk4-*` vào thư mục skill của Claude (ví dụ `~/.claude/skills/`), **để chúng nằm cạnh nhau**:
- `jemmidk4-level-analyst/scripts/setup.py` tìm `jemmidk4-unity-extractor` bên cạnh;
- `jemmidk4-level-analyst/scripts/design_docs.py` dùng template và `gddlib` của `jemmidk4-gdd-builder` bên cạnh
  (hoặc đặt biến môi trường `JEMMIDK4_GDD_BUILDER`).

Lần chạy đầu, setup tự tạo `tools/` (venv, adb, Il2CppInspectorRedux) cho từng skill; thư mục `tools/` không cần
chép đi khi chia sẻ.

## Theme Jemmidk4

Báo cáo HTML, explorer, biểu đồ, flowchart và template Excel dùng chung một bảng màu và font `Segoe UI`:

| Vai trò | Màu |
|---|---|
| Banner / header chính | plum `#3B1F5C` · violet `#5B2A86` |
| Nhấn / series chính | violet `#7C3AED` / `#8B5CF6` |
| Card / gameplay / công thức | teal `#1F8A80` · teal nhạt `#DDF3EF` |
| Ô giá trị / tiền tệ | amber `#FFF1DE` · `#FFD79A` |
| Cảnh báo / thua | rose `#FBD9DF` · `#F2A7B4` · `#B4234A` |
| Nền phụ / zebra | lavender `#E9E1F5` · `#F4F0F9` |
