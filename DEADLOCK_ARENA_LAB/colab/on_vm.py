"""Runs on the Colab VM. The local `to_colab.sh` uploads this file and invokes it
through `colab exec`, passing the action through the DEADLOCK_ACTION env var.

Actions: unpack, serve, status, logs, run, pull.
"""
import os
import shutil
import socket
import subprocess
import sys
import tarfile
import time

REMOTE = os.environ.get("REMOTE_DIR", "/content/deadlock_lab")
LAB = os.path.join(REMOTE, "arena_lab")
PORT = int(os.environ.get("COLAB_PORT", "8765"))
JOBS = os.environ.get("JOBS", "")
MATCHES = os.environ.get("MATCHES", "")
RUN_DIR = os.environ.get("RUN_DIR", "/content/results/latest")
LOG_PATH = "/content/arena_lab.log"
ACTION = os.environ.get("DEADLOCK_ACTION", "status")


def sh(argv, **kw):
    return subprocess.run([str(a) for a in argv], capture_output=True, text=True, **kw)


def unpack():
    tar = os.environ.get("UPLOAD_TAR", "/content/lab.tar")
    if not os.path.exists(tar):
        raise SystemExit("missing %s - run './to_colab.sh push' first" % tar)
    if os.path.isdir(LAB):
        shutil.rmtree(LAB)
    os.makedirs(REMOTE, exist_ok=True)
    with tarfile.open(tar) as tf:
        members = [m for m in tf.getmembers() if "__pycache__" not in m.name.split("/")]
        try:
            tf.extractall(REMOTE, members, filter="data")
        except TypeError:
            tf.extractall(REMOTE, members)
    os.remove(tar)
    n = sum(len(files) for _, _, files in os.walk(LAB))
    print("unpacked %s (%d files)" % (LAB, n))


def server_running():
    return socket.socket().connect_ex(("127.0.0.1", PORT)) == 0


def serve():
    if not os.path.isdir(LAB):
        raise SystemExit("run 'push' first: %s is missing" % LAB)
    sh(["pkill", "-f", "lab.py serve"])
    time.sleep(1)
    log = open(LOG_PATH, "ab", 1)
    subprocess.Popen([sys.executable, "lab.py", "serve", "--host", "0.0.0.0",
                      "--port", str(PORT), "--no-browser"],
                     cwd=LAB, stdout=log, stderr=log, start_new_session=True)
    for _ in range(60):
        if server_running():
            print("dashboard listening on VM port %d" % PORT)
            return
        time.sleep(0.5)
    print(open(LOG_PATH).read()[-1500:])
    raise SystemExit("server did not come up")


def status():
    import json
    import urllib.request
    if not server_running():
        print("not running")
        return
    meta = json.load(urllib.request.urlopen("http://127.0.0.1:%d/api/version" % PORT, timeout=10))
    print("build: %s" % meta.get("build"))
    print("project_dir: %s" % meta.get("project_dir"))
    print("port %d is up" % PORT)


def logs():
    print(open(LOG_PATH).read()[-4000:] if os.path.exists(LOG_PATH) else "no log yet")


def run():
    agents = os.environ.get("AGENTS", "my_agent.py starter rusher turtle").split()
    cmd = [sys.executable, "lab.py", "run", "--agents"] + agents + \
          ["--arena", "arenas", "--save-replays", "none", "--out", RUN_DIR]
    if JOBS:
        cmd += ["--jobs", JOBS]
    if MATCHES:
        cmd += ["--matches", MATCHES]
    print(" ".join(cmd), flush=True)
    proc = subprocess.Popen(cmd, cwd=LAB, stdout=subprocess.PIPE,
                            stderr=subprocess.STDOUT, text=True, bufsize=1)
    for line in proc.stdout:
        print(line.rstrip(), flush=True)
    code = proc.wait()
    print("exit=%d run_dir=%s" % (code, RUN_DIR))
    if code:
        raise SystemExit(code)


def pull():
    if not os.path.isdir(RUN_DIR):
        raise SystemExit("no such run dir on the VM: %s" % RUN_DIR)
    out = "/content/pull.tar"
    with tarfile.open(out, "w:gz") as tf:
        tf.add(RUN_DIR, arcname="run")
    print("archived %d KiB -> %s" % (os.path.getsize(out) // 1024, out))


{
    "unpack": unpack, "serve": serve, "status": status,
    "logs": logs, "run": run, "pull": pull,
}[ACTION]()
