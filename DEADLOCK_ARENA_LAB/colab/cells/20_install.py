# Unpack the lab. Looks in Drive first, then anywhere under /content, then asks you to upload.
import glob
import os
import shutil
import zipfile

ZIP = "/content/drive/MyDrive/DEADLOCK_ARENA_LAB.zip"
REMOTE = "/content/deadlock_lab"

if not os.path.exists(ZIP):
    found = sorted(glob.glob("/content/**/DEADLOCK_ARENA_LAB.zip", recursive=True))
    if found:
        ZIP = found[0]
    else:
        from google.colab import files
        uploaded = files.upload()
        ZIP = [n for n in uploaded if n.endswith(".zip")][0]
        os.makedirs("/content", exist_ok=True)

if os.path.isdir(REMOTE):
    shutil.rmtree(REMOTE)
os.makedirs(REMOTE, exist_ok=True)

with zipfile.ZipFile(ZIP) as zf:
    names = [n for n in zf.namelist() if "__pycache__" not in n and not n.endswith("/")]
    root = os.path.commonpath([os.path.dirname(n) or "." for n in names]) or "."
    placed = 0
    for name in names:
        relative = os.path.relpath(name, root)
        if relative.startswith(".."):
            continue
        target = os.path.join(REMOTE, relative)
        os.makedirs(os.path.dirname(target), exist_ok=True)
        with open(target, "wb") as handle:
            handle.write(zf.read(name))
        placed += 1
print("installed %d files from %s into %s" % (placed, ZIP, REMOTE))
