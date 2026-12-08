"""Jemmidk4 engine: APK -> data -> analysis -> GDD pipeline (reuses the jemmidk4-* skills in ../skills)."""
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SKILLS = os.path.join(ROOT, "skills")
EXTRACTOR = os.path.join(SKILLS, "jemmidk4-unity-extractor")
ANALYST = os.path.join(SKILLS, "jemmidk4-level-analyst")
BUILDER = os.path.join(SKILLS, "jemmidk4-gdd-builder")
APP_NAME = "Jemmidk4"
APP_VERSION = "1.0"


def log(msg=""):
    """All pipeline output goes through stdout so the GUI can stream it."""
    print(msg, flush=True)


def stage(name):
    print(f"##STAGE {name}", flush=True)


def progress(pct, text=""):
    print(f"##PROGRESS {int(pct)} {text}", flush=True)
