import os
import subprocess
import sys
import time

MODE = "hero"          # "hero" = your agent in every match (fast) | "exhaustive" = all 4-agent groups
MATCHES = 64           # hero mode only; rounded up to whole 4-match rotations
JOBS = None
RUN = "/content/results/colab_run"

cmd = ["python3", "lab.py", "run", "--mode", MODE, "--out", RUN, "--save-replays", "bad"]
if MATCHES:
    cmd += ["--matches", str(MATCHES)]
if JOBS:
    cmd += ["--jobs", str(JOBS)]
print(" ".join(cmd), flush=True)

started = time.time()
proc = subprocess.Popen(cmd, cwd=LAB, stdout=subprocess.PIPE,
                        stderr=subprocess.STDOUT, text=True, bufsize=1)
for line in proc.stdout:
    print(line.rstrip(), flush=True)
code = proc.wait()
elapsed = time.time() - started
print("exit=%d  elapsed=%.1fs" % (code, elapsed))
if MATCHES:
    print("%.2f s/match on this VM" % (elapsed / MATCHES))
assert code == 0, "tournament failed - see the output above"
