import subprocess

subprocess.run(["pkill", "-f", "lab.py serve"], capture_output=True)
print("dashboard server stopped")
print("Release the VM: Runtime -> Disconnect and delete runtime.")
