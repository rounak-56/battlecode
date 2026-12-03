# DEADLOCK '26 arena lab - Colab

Runs the tournament on a Colab VM from `DEADLOCK_ARENA_LAB.zip` (the folder that contains
`arena_lab/`). No `pip install`: the lab is pure standard library.

Two ways to use it:

* **Dashboard** - start the server and use the same upload / animated-replay page you use locally.
* **Headless** - run a whole schedule in one cell and download the report.

Reality check on speed: Colab's free CPU runtime exposes **2 cores**, so it is slower than your
own laptop running the parallel worker pool. Use it to keep work going while your machine is busy,
not to beat local throughput.
