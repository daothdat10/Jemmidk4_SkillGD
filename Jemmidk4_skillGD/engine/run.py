"""Pipeline orchestrator.  python -m engine.run <apk|xapk|apks|folder> [...] --out <folder> [--no-dump] [--no-gdd]"""
import argparse, json, os, shutil, sys, time, traceback

if __package__ in (None, ""):
    sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    __package__ = "engine"

from . import log, stage, progress, APP_NAME, APP_VERSION  # noqa: E402


def main(argv=None):
    ap = argparse.ArgumentParser(prog="jemmidk4")
    ap.add_argument("inputs", nargs="+"); ap.add_argument("--out", required=True)
    ap.add_argument("--no-dump", action="store_true", help="bỏ qua dump IL2CPP"); ap.add_argument("--no-gdd", action="store_true")
    ap.add_argument("--no-levels", action="store_true"); ap.add_argument("--keep-work", action="store_true")
    a = ap.parse_args(argv)
    t0 = time.time()
    from . import unpack, scan as scanmod, dump, facts, levels, report
    os.makedirs(a.out, exist_ok=True)
    work = os.path.join(a.out, "_work"); os.makedirs(work, exist_ok=True)
    log(f"== {APP_NAME} {APP_VERSION} ==")
    result = dict(ok=False)
    try:
        stage("Giải nén APK"); progress(2, "giải nén")
        info = unpack.unpack(a.inputs, work)
        progress(8, "nhận diện engine")
        ext = os.path.join(work, "extracted")
        scan = None
        if info["engine"] == "Unity":
            stage("Quét dữ liệu Unity")
            scan = scanmod.scan(ext, work)
            info["unity_version"] = scan.get("unity_version", "")
        else:
            log(f"Engine {info['engine']}: không phải Unity — chỉ quét asset/level dạng file.")
        dump_cs = None
        if info["engine"] == "Unity" and info.get("scripting") == "IL2CPP" and not a.no_dump:
            stage("Dump IL2CPP"); progress(40, "dump IL2CPP (chậm nhất)")
            dump_cs = dump.run_dump(info, os.path.join(work, "dump"))
        stage("Phân tích class / config"); progress(55, "phân tích")
        F = facts.build_facts(info, scan, dump_cs, a.out, work)
        lv = dict(count=0, source="bỏ qua", metrics=[], flags=[], rows=[], csv=None)
        if not a.no_levels:
            stage("Trích level"); progress(60, "trích level")
            lv = levels.run(ext, info, scan, work, os.path.join(a.out, "levels"))
        stage("Báo cáo"); progress(66, "báo cáo")
        gdd_line, root = "bỏ qua", None
        if not a.no_gdd:
            stage("Dựng bộ GDD")
            from . import gdd
            root, gdd_line = gdd.build(F, info, scan, lv, a.out, work)
        rp = report.build(F, info, scan, lv, a.out, gdd_line)
        explorer_path = None
        if lv.get("rows"):
            stage("Level explorer"); progress(96, "level explorer")
            try:
                from . import design_page, explorer
                explorer_path = explorer.build(F, lv, a.out)
                design_page.build(F, lv, a.out)          # only when the agent has written something earlier
            except Exception as e:
                log(f"  ! không dựng được levels.html: {e}")
        # copy helpful artifacts
        for src, name in ((os.path.join(work, "scan.json"), "scan.json"), (os.path.join(work, "app_info.json"), "app_info.json")):
            if os.path.exists(src):
                shutil.copy2(src, os.path.join(a.out, name))
        if dump_cs and os.path.exists(dump_cs):
            os.makedirs(os.path.join(a.out, "dump"), exist_ok=True)
            shutil.copy2(dump_cs, os.path.join(a.out, "dump", "il2cpp.cs"))
        if not a.keep_work:
            shutil.rmtree(work, ignore_errors=True)
        result = dict(ok=True, game=F["game"]["name"], report=rp, explorer=explorer_path, gdd=root, levels=lv.get("count", 0), coverage=gdd_line, out=a.out)
        progress(100, "xong")
        log(f"\n✔ Xong trong {time.time() - t0:.0f}s · {F['game']['name']} · {lv.get('count', 0)} level")
        log(f"  Báo cáo: {rp}")
        if root:
            log(f"  GDD:     {root}")
        if explorer_path:
            log(f"  Level:   {explorer_path}")
    except SystemExit as e:
        log(f"\n✘ {e}")
        result["error"] = str(e)
    except Exception:
        log("\n✘ Lỗi:\n" + traceback.format_exc())
        result["error"] = traceback.format_exc()[-400:]
    print("##RESULT " + json.dumps(result, ensure_ascii=False), flush=True)
    return 0 if result.get("ok") else 1


if __name__ == "__main__":
    sys.exit(main())
