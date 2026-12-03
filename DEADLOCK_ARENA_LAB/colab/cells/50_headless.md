## Option B - headless tournament

`MODE = "hero"` is the fast one: your agent plays every match and you choose how many matches to pay
for. `MODE = "exhaustive"` plays every unique 4-agent group on every arena instead. `JOBS` overrides
the worker pool width - leave it `None` and the lab sizes it to the cores it can actually see.

`MATCHES = None` runs the default schedule; set a number for a quick pass. `JOBS` overrides the
worker pool width - leave it `None` and the lab sizes it to the cores it can actually see.
