"""Builds the distributable DEADLOCK_ARENA_LAB.zip for local use and for the Colab notebook.

Everything lands under one top-level folder, because the notebook's unpack cell strips a single
common root. __pycache__ and run output never ship.

    python3 package.py            # writes ../DEADLOCK_ARENA_LAB.zip
"""
import os
import zipfile

BUNDLE = os.path.dirname(os.path.abspath(__file__))
ROOT = "DEADLOCK_ARENA_LAB"
OUT = os.path.join(os.path.dirname(BUNDLE), ROOT + ".zip")
INCLUDE = ("arena_lab", "colab")
EXCLUDE_DIRS = {"__pycache__", ".ipynb_checkpoints", "results", "uploads", "checkpoints", "replays", "logs"}
EXCLUDE_NAMES = {"colab_results"}
# Executed-output copies of the notebook are verification scratch, not distribution.
EXCLUDE_SUFFIXES = ("_output.ipynb",)
MAX_FILE_BYTES = 256 * 1024       # replay dumps are data you generate, not code you ship


def wanted(relative):
    parts = relative.split(os.sep)
    if parts[0] not in INCLUDE:
        return False
    if any(p in EXCLUDE_DIRS for p in parts):
        return False
    return not any(n in EXCLUDE_NAMES for n in parts)


def build():
    written, oversize = 0, []
    with zipfile.ZipFile(OUT, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        # SETUP.md is the how-to-run guide, shipped as the folder's README so it is what you open first.
        zf.writestr(ROOT + "/README.md", open(os.path.join(BUNDLE, "SETUP.md"), encoding="utf-8").read())
        for base, dirs, files in os.walk(BUNDLE):
            dirs[:] = [d for d in dirs if d not in EXCLUDE_DIRS]
            for name in files:
                full = os.path.join(base, name)
                relative = os.path.relpath(full, BUNDLE)
                if not wanted(relative) or name.endswith(EXCLUDE_SUFFIXES):
                    continue
                if not name.endswith((".py", ".md", ".json", ".html", ".js", ".css", ".ipynb", ".txt", ".sh", ".csv")):
                    continue
                if os.path.getsize(full) > MAX_FILE_BYTES:
                    oversize.append(relative)
                    continue
                zf.write(full, os.path.join(ROOT, relative))
                written += 1
        for name in ("to_colab.sh", "package.py"):
            zf.write(os.path.join(BUNDLE, name), os.path.join(ROOT, name))
            written += 1
    for skipped in oversize:
        print("skipped (data, not code): %s" % skipped)
    print("%s: %d entries, %d KiB" % (OUT, written + 1, os.path.getsize(OUT) // 1024))
    return OUT


if __name__ == "__main__":
    build()
