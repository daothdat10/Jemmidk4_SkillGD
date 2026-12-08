# Jemmidk4 — APK Teardown tool

Kéo APK / XAPK / APKS (hoặc thư mục split) vào cửa sổ → bấm **PHÂN TÍCH** → nhận báo cáo + bộ GDD Excel.
Chạy lại đúng chuỗi của 3 skill Jemmidk4 (`skills/jemmidk4-unity-extractor` → `level-analyst` → `gdd-builder`).

## Chạy
Nhấp đúp `Jemmidk4.bat` (lần đầu tự tạo `.venv` và cài thư viện, cần Internet).
CLI không giao diện: `.venv\Scripts\python.exe -m engine.run <apk...> --out <thư mục> [--no-dump] [--no-levels] [--no-gdd]`

## Pipeline
| Bước | Việc | Module |
|---|---|---|
| 1 | Mở APK/XAPK/APKS, đọc AndroidManifest (package, version), nhận diện engine + SDK (ads / analytics / IAP), nối `.splitN` | `engine/unpack.py` |
| 2 | Quét mọi file Unity (player data, `data.unity3d`, Addressables bundle): class, TextAsset, tên sprite/audio/animation | `engine/scan.py` |
| 3 | Dump IL2CPP bằng Il2CppInspectorRedux (class, enum, dummy DLL) | `engine/dump.py` |
| 4 | Phân loại: booster, blocker, màn hình, feature, IAP, quảng cáo, remote-config key (kể cả giá trị mặc định trong TextAsset) | `engine/facts.py` |
| 5 | Trích level (TextAsset / file CSV-JSON trong assets / MonoBehaviour qua typetree) → `levels_summary.csv` | `engine/levels.py` |
| 6 | Báo cáo HTML + biểu đồ level theo thứ tự chơi | `engine/report.py` |
| 7 | Điền 7 workbook GDD Jemmidk4 + flowchart + kiểm coverage | `engine/gdd.py` |

## Kết quả (`output/<tên>_<giờ>/`)
`bao_cao.html` · `bao_cao_level.html` · `[Game] GDD/` (Quy chuẩn GDD, Level Design & Optimize, Remote Config,
Core Gameplay, Monetize, Resource Order, Feature and Liveops/) · `levels/levels_summary.csv` + `levels/json/` · `facts.json` ·
`dump/il2cpp.cs` · `gdd_coverage.json`.

## Giới hạn (nói thẳng)
- Tool tự động nên **không thay phần chơi thử**: luật core loop, giá, level mở, thưởng… ghi `chưa có (cần chơi)`; mọi suy luận có nhãn `[inferred]`.
- Metadata IL2CPP bị mã hoá → chỉ ra blocker report (asset, manifest, SDK).
- Game không phải Unity: vẫn lấy level từ file CSV/JSON trong `assets/`, nhưng không có booster/blocker/class.
- Level trong Addressables tải từ CDN lúc chạy thì không nằm trong APK (tool không tự tải CDN).
- Chỉ dùng cho phân tích cạnh tranh game phát hành công khai.
