import socket
import subprocess
import time

PORT = 8765
LOG = "/content/arena_lab.log"


def port_up(port):
    return socket.socket().connect_ex(("127.0.0.1", port)) == 0


subprocess.run(["pkill", "-f", "lab.py serve"], capture_output=True)
time.sleep(1)
log = open(LOG, "ab")
subprocess.Popen(["python3", "lab.py", "serve", "--host", "0.0.0.0",
                  "--port", str(PORT), "--no-browser"],
                 cwd=LAB, stdout=log, stderr=log, start_new_session=True)
for _ in range(60):
    if port_up(PORT):
        break
    time.sleep(0.5)
assert port_up(PORT), "server did not start:\n" + open(LOG).read()[-1500:]

try:
    from google.colab import output as colab_output
    url = await colab_output.eval_js("google.colab.kernel.proxyPort(%d)" % PORT)
    print("dashboard:", url.rstrip("/") + "/")
except Exception as exc:
    print("no browser proxy from this kernel (%s)" % type(exc).__name__)
    print("the dashboard is listening on VM port %d; open it from a notebook UI instead," % PORT)
    print("or use the headless option below.")
