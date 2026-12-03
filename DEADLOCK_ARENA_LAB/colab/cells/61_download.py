# Zip the run and hand it back. Falls back to a Drive copy when the browser download is blocked.
import os
import shutil

archive = shutil.make_archive("/content/deadlock_run", "zip", RUN)
print(archive, os.path.getsize(archive) // 1024, "KiB")
try:
    from google.colab import files
    files.download(archive)
except Exception as exc:
    print("auto-download unavailable (%s)" % type(exc).__name__)
    drive = "/content/drive/MyDrive"
    if os.path.isdir(drive):
        shutil.copy(archive, drive)
        print("copied to Drive:", os.path.join(drive, os.path.basename(archive)))
    else:
        print("copy it yourself:  cp %s /content/drive/MyDrive/" % archive)
