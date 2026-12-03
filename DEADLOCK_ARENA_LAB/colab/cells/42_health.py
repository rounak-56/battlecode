# What the VM actually gave us, and whether the server answers.
import json
import urllib.request

meta = json.load(urllib.request.urlopen("http://127.0.0.1:%d/api/version" % PORT, timeout=10))
arenas = json.load(urllib.request.urlopen("http://127.0.0.1:%d/api/arenas" % PORT, timeout=10))
print("build:", meta["build"])
print("visible cores:", meta["cpus"], "-> default parallel workers:", meta["workers"])
print("arenas available:", len(arenas["arenas"]))
print("project dir on VM:", meta["project_dir"])
