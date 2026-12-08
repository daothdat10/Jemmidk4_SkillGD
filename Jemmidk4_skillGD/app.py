"""Jemmidk4 — kéo APK vào, bấm nút, ra báo cáo + bộ GDD.   Chạy: Jemmidk4.bat"""
import json, os, queue, subprocess, sys, threading, time
import tkinter as tk
from tkinter import filedialog, messagebox, ttk

ROOT = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, ROOT)
try:
    from tkinterdnd2 import DND_FILES, TkinterDnD
    BaseTk = TkinterDnD.Tk
    HAS_DND = True
except Exception:                       # still usable with the file picker
    BaseTk, HAS_DND = tk.Tk, False

PLUM, VIOLET, LAV, PALE, TEAL, ROSE = "#3B1F5C", "#7C3AED", "#E9E1F5", "#F4F0F9", "#1F8A80", "#B4234A"
SETTINGS = os.path.join(ROOT, "settings.json")


def load_settings():
    try:
        return json.load(open(SETTINGS, encoding="utf-8"))
    except Exception:
        return {}


class App(BaseTk):
    def __init__(self):
        super().__init__()
        self.title("Jemmidk4 — APK Teardown")
        self.geometry("980x720"); self.minsize(820, 600); self.configure(bg=PALE)
        s = load_settings()
        self.files: list[str] = []
        self.out_var = tk.StringVar(value=s.get("out", os.path.join(ROOT, "output")))
        self.v_dump, self.v_levels, self.v_gdd = tk.BooleanVar(value=True), tk.BooleanVar(value=True), tk.BooleanVar(value=True)
        self.q: "queue.Queue[str]" = queue.Queue()
        self.proc = None; self.result = None; self.running = False
        self._build(); self.after(100, self._pump)

    # ------------------------------------------------------------ UI
    def _build(self):
        st = ttk.Style(self); st.theme_use("clam")
        st.configure("TProgressbar", troughcolor=LAV, background=VIOLET, thickness=14)
        head = tk.Frame(self, bg=PLUM); head.pack(fill="x")
        tk.Label(head, text="Jemmidk4", bg=PLUM, fg="white", font=("Segoe UI", 22, "bold")).pack(side="left", padx=24, pady=14)
        tk.Label(head, text="Kéo APK / XAPK vào → bấm PHÂN TÍCH → nhận báo cáo + bộ GDD", bg=PLUM, fg="#d8c8f0", font=("Segoe UI", 10)).pack(side="left", pady=18)

        body = tk.Frame(self, bg=PALE); body.pack(fill="both", expand=True, padx=24, pady=14)
        self.drop = tk.Label(body, text=("Thả file .apk / .xapk / .apks (hoặc thư mục split) vào đây\nhoặc bấm để chọn file" if HAS_DND
                                         else "Bấm để chọn file .apk / .xapk / .apks"),
                             bg="white", fg=VIOLET, font=("Segoe UI", 13), height=5, relief="solid", bd=1, cursor="hand2", justify="center")
        self.drop.pack(fill="x")
        self.drop.bind("<Button-1>", lambda e: self.pick())
        if HAS_DND:
            self.drop.drop_target_register(DND_FILES); self.drop.dnd_bind("<<Drop>>", self.on_drop)
        self.list = tk.Listbox(body, height=3, bg="white", relief="flat", highlightthickness=1, highlightbackground=LAV, font=("Segoe UI", 9))
        self.list.pack(fill="x", pady=(6, 0))
        row = tk.Frame(body, bg=PALE); row.pack(fill="x", pady=8)
        tk.Label(row, text="Thư mục kết quả:", bg=PALE, font=("Segoe UI", 10)).pack(side="left")
        tk.Entry(row, textvariable=self.out_var, font=("Segoe UI", 10)).pack(side="left", fill="x", expand=True, padx=8)
        tk.Button(row, text="Chọn…", command=self.pick_out, relief="flat", bg=LAV).pack(side="left")
        opts = tk.Frame(body, bg=PALE); opts.pack(fill="x")
        for text, var in (("Dump IL2CPP (lấy tên class, enum — chậm nhất)", self.v_dump), ("Trích level", self.v_levels), ("Dựng bộ GDD Excel", self.v_gdd)):
            tk.Checkbutton(opts, text=text, variable=var, bg=PALE, activebackground=PALE, font=("Segoe UI", 10)).pack(side="left", padx=(0, 16))
        bar = tk.Frame(body, bg=PALE); bar.pack(fill="x", pady=10)
        self.btn = tk.Button(bar, text="PHÂN TÍCH", command=self.start, bg=VIOLET, fg="white", font=("Segoe UI", 13, "bold"), relief="flat", padx=26, pady=8, cursor="hand2")
        self.btn.pack(side="left")
        self.btn_stop = tk.Button(bar, text="Dừng", command=self.stop, state="disabled", relief="flat", bg=LAV, padx=14, pady=8)
        self.btn_stop.pack(side="left", padx=8)
        self.btn_open = tk.Button(bar, text="Mở thư mục kết quả", command=self.open_out, state="disabled", relief="flat", bg=TEAL, fg="white", padx=14, pady=8)
        self.btn_open.pack(side="right")
        self.btn_rep = tk.Button(bar, text="Mở báo cáo", command=self.open_report, state="disabled", relief="flat", bg=TEAL, fg="white", padx=14, pady=8)
        self.btn_rep.pack(side="right", padx=8)
        self.status = tk.Label(body, text="Sẵn sàng.", bg=PALE, anchor="w", font=("Segoe UI", 10, "bold"), fg=PLUM); self.status.pack(fill="x")
        self.pb = ttk.Progressbar(body, maximum=100); self.pb.pack(fill="x", pady=(2, 8))
        self.log = tk.Text(body, bg="#1d1530", fg="#e9e1f5", font=("Consolas", 9), relief="flat", wrap="word", state="disabled")
        self.log.pack(fill="both", expand=True)
        self.log.tag_configure("err", foreground="#ff8fa8"); self.log.tag_configure("ok", foreground="#7be0cf"); self.log.tag_configure("stage", foreground="#c9a6ff", font=("Consolas", 9, "bold"))

    # ------------------------------------------------------------ input
    def on_drop(self, e):
        paths = self.tk.splitlist(e.data)
        self.add_files(paths)

    def pick(self):
        if self.running:
            return
        fs = filedialog.askopenfilenames(title="Chọn APK / XAPK / APKS", filetypes=[("Android package", "*.apk *.xapk *.apks *.zip"), ("Tất cả", "*.*")])
        if fs:
            self.add_files(fs)

    def add_files(self, paths):
        if self.running:
            return
        self.files = [p for p in paths if os.path.exists(p)]
        self.list.delete(0, "end")
        for p in self.files:
            self.list.insert("end", p)
        self.status.config(text=f"Đã chọn {len(self.files)} mục. Bấm PHÂN TÍCH.")

    def pick_out(self):
        d = filedialog.askdirectory(title="Thư mục kết quả")
        if d:
            self.out_var.set(d)

    # ------------------------------------------------------------ run
    def start(self):
        if self.running:
            return
        if not self.files:
            messagebox.showinfo("Jemmidk4", "Hãy kéo một file APK/XAPK vào trước."); return
        base = self.out_var.get().strip() or os.path.join(ROOT, "output")
        name = os.path.splitext(os.path.basename(self.files[0].rstrip("\\/")))[0][:60] or "app"
        self.out_dir = os.path.join(base, f"{name}_{time.strftime('%Y%m%d_%H%M%S')}")
        json.dump({"out": base}, open(SETTINGS, "w", encoding="utf-8"))
        py = os.path.join(ROOT, ".venv", "Scripts", "python.exe")
        cmd = [py if os.path.exists(py) else sys.executable, "-X", "utf8", "-m", "engine.run", *self.files, "--out", self.out_dir]
        if not self.v_dump.get(): cmd.append("--no-dump")
        if not self.v_levels.get(): cmd.append("--no-levels")
        if not self.v_gdd.get(): cmd.append("--no-gdd")
        self.clear_log(); self.result = None; self.running = True
        for b in (self.btn_open, self.btn_rep): b.config(state="disabled")
        self.btn.config(state="disabled", text="Đang chạy…"); self.btn_stop.config(state="normal"); self.pb["value"] = 0
        threading.Thread(target=self._worker, args=(cmd,), daemon=True).start()

    def _worker(self, cmd):
        env = dict(os.environ, PYTHONIOENCODING="utf-8", PYTHONUNBUFFERED="1")
        try:
            self.proc = subprocess.Popen(cmd, cwd=ROOT, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, encoding="utf-8", errors="replace",
                                         env=env, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
            for line in self.proc.stdout:
                self.q.put(line.rstrip("\n"))
            self.proc.wait()
        except Exception as e:
            self.q.put(f"✘ Không chạy được: {e}")
        self.q.put("##END")

    def stop(self):
        if self.proc and self.proc.poll() is None:
            subprocess.run(["taskkill", "/F", "/T", "/PID", str(self.proc.pid)], capture_output=True)
            self.q.put("✘ Đã dừng theo yêu cầu.")

    def _pump(self):
        try:
            while True:
                line = self.q.get_nowait()
                if line.startswith("##PROGRESS"):
                    parts = line.split(" ", 2)
                    self.pb["value"] = float(parts[1]); self.status.config(text=parts[2] if len(parts) > 2 else "")
                elif line.startswith("##STAGE"):
                    self.write(f"\n▶ {line[8:]}", "stage")
                elif line.startswith("##RESULT"):
                    try: self.result = json.loads(line[9:])
                    except Exception: pass
                elif line == "##END":
                    self.finish()
                else:
                    tag = "err" if line.lstrip().startswith(("✘", "!", "Traceback")) else "ok" if line.startswith("✔") else None
                    self.write(line, tag)
        except queue.Empty:
            pass
        self.after(80, self._pump)

    def finish(self):
        self.running = False
        self.btn.config(state="normal", text="PHÂN TÍCH"); self.btn_stop.config(state="disabled")
        r = self.result or {}
        if r.get("ok"):
            self.pb["value"] = 100; self.status.config(text=f"Xong · {r.get('game')} · {r.get('levels')} level · {r.get('coverage', '')}")
            self.btn_open.config(state="normal"); self.btn_rep.config(state="normal")
        else:
            self.status.config(text="Lỗi hoặc đã dừng — xem log.")
            if os.path.isdir(getattr(self, "out_dir", "")): self.btn_open.config(state="normal")

    def write(self, text, tag=None):
        self.log.config(state="normal"); self.log.insert("end", text + "\n", tag); self.log.see("end"); self.log.config(state="disabled")

    def clear_log(self):
        self.log.config(state="normal"); self.log.delete("1.0", "end"); self.log.config(state="disabled")

    def open_out(self):
        if os.path.isdir(self.out_dir): os.startfile(self.out_dir)

    def open_report(self):
        p = (self.result or {}).get("report")
        if p and os.path.exists(p): os.startfile(os.path.abspath(p))


if __name__ == "__main__":
    App().mainloop()
