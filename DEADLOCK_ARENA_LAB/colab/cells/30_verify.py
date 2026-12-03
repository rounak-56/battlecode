import os

LAB = os.path.join(REMOTE, "arena_lab")
os.chdir(LAB)
print("workdir:", os.getcwd())
assert os.path.isdir("arenas") and os.path.isfile("my_agent.py"), "lab did not unpack cleanly"
print("arenas:", len([n for n in os.listdir("arenas") if n.endswith(".json")]))
