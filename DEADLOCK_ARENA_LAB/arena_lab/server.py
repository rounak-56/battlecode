"""Local/Colab web UI for the arena lab (standard library only).

Start with:  python3 lab.py serve            (localhost, safe default)
             python3 lab.py serve --host 0.0.0.0 --port 8080 --no-browser   (Colab proxy)

Security: uploaded agents are ordinary programs that run as YOUR user, exactly like
`lab.py run`. Only upload code you trust. Binding to 0.0.0.0 publishes the dashboard to
everyone who can reach the machine, and the run controls have no authentication -- in
Google Colab that means anyone holding the port-proxy URL can start and stop tournaments.
Keep the URL private, and prefer stopping the server when you are done.
"""
from __future__ import annotations

import hashlib
import json
import re
import threading
import time
import uuid
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

from analyze import CRITICAL, FIELD_KEYS, TAG_HELP, diagnose, field_compare, leaderboard, tag_table, write_reports
from engine import Arena, ArenaError
from pool_worker import arena_index_of, finalize, match_row, run_match_task
from runner import BUILTIN, play_match
from utils.checkpoint import Checkpoint, CheckpointMismatch
from utils.config import RunConfig
from schedules import build_exhaustive_specs, build_hero_specs  # noqa: F401 (re-exported)
from utils.perf import LiveField, LiveLeaderboard, suggest_workers

LAB = Path(__file__).resolve().parent
BUILD_ID = "2026-11-02-hero-mode-1"
WEB = LAB / "web"
ARENAS = LAB / "arenas"
BUNDLE = LAB.parent
CHECKPOINTS = BUNDLE / "checkpoints"
JOBS: dict = {}
JOBS_LOCK = threading.Lock()
MAX_BODY = 8 * 1024 * 1024
MAX_MATCHES = 25000
ARTIFACT_DIRS = ("logs", "replays", "trace_data", "event_data", "traces", "repro")


def safe_name(name: str, default: str) -> str:
    name = re.sub(r"[^A-Za-z0-9_.-]", "_", Path(name or default).name)[:60] or default
    return name if name.endswith(".py") else name + ".py"


def list_arenas():
    out = []
    for fp in sorted(ARENAS.glob("*.json")):
        try:
            data = json.loads(fp.read_text(encoding="utf-8"))
            a = Arena(data, source=str(fp))
            out.append({"file": fp.name, "name": data.get("name", fp.stem), "grid": a.to_grid()})
        except (ArenaError, ValueError, KeyError):
            continue
    return out


def _write_selected_folder(files, target: Path, label: str):
    """Materialize browser-selected directory files without allowing path traversal."""
    if not isinstance(files, list) or not files:
        raise ValueError(f"select a {label} folder")
    total = 0
    written = []
    for item in files:
        rel = str(item.get("path", "")).replace("\\", "/")
        content = item.get("content", "")
        if not rel or rel.startswith("/") or any(part in ("", ".", "..") for part in rel.split("/")):
            raise ValueError(f"invalid path in {label} folder: {rel!r}")
        if not isinstance(content, str):
            raise ValueError(f"invalid file content in {label} folder")
        total += len(content.encode("utf-8"))
        if total > 6 * 1024 * 1024:
            raise ValueError(f"{label} folder exceeds 6 MiB")
        dest = target / rel
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_text(content, encoding="utf-8")
        written.append(dest)
    return written




def _refresh_live_summary(job):
    """Publish the live summary.

    The leaderboard and the hero-vs-field table come from additive accumulators, so this
    is O(agents) rather than a full rescan of every result. Only the diagnostic tag table
    still walks all results, and it runs on the batch boundary instead of after every
    single match -- that per-match call was the O(n^2) term.
    """
    results = job["live_results"]
    elapsed = max(0.001, time.time() - job["clock_start"])
    processed = job["done"] - job["clock_base_done"]
    rate = processed / elapsed if elapsed > 0 else 0.0
    remaining = max(0, job["total"] - job["done"])
    eta = (remaining / rate) if rate > 0.001 else None
    problems = tag_table(results, job["diagnostic_tags"]) if results else []
    job["rate_per_second"] = round(rate, 3)
    job["eta_seconds"] = round(eta, 1) if eta is not None else None
    job["summary"] = {
        "hero": job["hero"], "mode": "exhaustive combinations", "agent_count": job["agent_count"],
        "agent_names": job["agent_names"], "total_matches": job["total"],
        "completed_matches": len(results), "failed_matches": job["failed"], "remaining_matches": remaining,
        "leaderboard": job["live_board"].rows(), "problems": problems,
        "matches": [], "critical": sorted(CRITICAL), "help": TAG_HELP,
        "field": job["live_field"].rows(), "report_dir": job["out"],
        "arena_status": job["arena_status"], "workers": job["workers"],
        "resumed_matches": job["resumed"], "elapsed_seconds": round(time.time() - job["started"], 1),
        "eta_seconds": job["eta_seconds"], "matches_per_second": round(rate, 3),
        "avg_match_seconds": round(job["match_seconds"] / len(results), 3) if results else None,
        "config": job["cfg"].as_dict(), "checkpoint": str(job["checkpoint"].path),
    }


def _build_agent_labels(entries):
    """Return unique display labels for selected entrypoint paths."""
    stem_counts = {}
    for _fp, rel in entries:
        stem = Path(rel).stem
        stem_counts[stem] = stem_counts.get(stem, 0) + 1
    agents = []
    used = set()
    for fp, rel in entries:
        rel_path = Path(rel)
        label = rel_path.stem
        if stem_counts[label] > 1:
            parent = str(rel_path.parent).replace("\\", "_").replace("/", "_")
            if parent not in ("", "."):
                label = f"{parent}_{label}"
        base = label
        suffix = 2
        while label in used:
            label = f"{base}#{suffix}"
            suffix += 1
        used.add(label)
        agents.append((str(fp), label))
    return agents


def _clean_run_name(raw) -> str:
    """Filesystem-safe, stable label for a run so resume can find the same folder."""
    text = re.sub(r"[^A-Za-z0-9_.-]+", "-", str(raw or "")).strip("-.")[:48]
    return text


def _checkpoint_preview(path: Path) -> dict:
    """Cheap listing of a stored checkpoint for the resume picker."""
    preview = {"file": path.name, "modified": time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(path.stat().st_mtime)),
               "completed": 0, "failed": 0, "total_bytes": path.stat().st_size}
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        preview["error"] = f"{type(exc).__name__}: {exc}"
        return preview
    preview.update({"completed": len(data.get("completed", [])), "failed": len(data.get("failures", {})),
                    "run_tag": data.get("job_id", path.stem), "out_dir": data.get("out_dir"),
                    "elapsed_seconds": data.get("elapsed_seconds"),
                    "agents": (data.get("fingerprint") or {}).get("agents", []),
                    "arenas": (data.get("fingerprint") or {}).get("arenas", []),
                    "seed": (data.get("fingerprint") or {}).get("seed")})
    return preview


def _prior_rows(path: Path):
    """Rows already recorded in a checkpoint, used to rebuild arena progress on resume."""
    try:
        data = json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return []
    return data.get("rows", [])


def _hero_index(agents, requested):
    """Which seat is the hero. Accepts an entrypoint path or a label; empty means the first."""
    if not requested:
        return 0
    want = str(requested).strip().replace("\\", "/")
    for i, (path, label) in enumerate(agents):
        if label == requested or str(path).replace("\\", "/").endswith(want) or Path(path).name == want:
            return i
    return None


def make_job(body: dict) -> dict:
    job_id = uuid.uuid4().hex[:8]
    # Uploads and run output are separate: uploads are per request (uuid), the run folder is
    # keyed by schedule so a resumed run keeps writing into the same place (and Drive mount).
    out = LAB.parent / "results" / "web" / job_id
    out.mkdir(parents=True, exist_ok=True)
    selected_agent = out / "selected_agent"
    agent_paths = _write_selected_folder(body.get("agent_files", []), selected_agent, "agent")

    requested = body.get("selected_entrypoints") or []
    entries = []
    if requested:
        if not isinstance(requested, list):
            raise ValueError("selected_entrypoints must be a list")
        for rel in requested:
            rel = str(rel).replace("\\", "/")
            if not rel or rel.startswith("/") or any(part in ("", ".", "..") for part in rel.split("/")):
                raise ValueError(f"invalid selected entrypoint path: {rel!r}")
            fp = (selected_agent / rel).resolve()
            if selected_agent.resolve() not in fp.parents or not fp.is_file() or fp.suffix.lower() != ".py":
                raise ValueError(f"selected entrypoint is not an uploaded Python file: {rel}")
            entries.append((fp, rel))
    else:
        manifest = selected_agent / "agent.json"
        entry = None
        if manifest.is_file():
            try:
                entry_name = json.loads(manifest.read_text(encoding="utf-8")).get("entrypoint", "")
                entry = (selected_agent / entry_name).resolve()
                if selected_agent.resolve() not in entry.parents or not entry.is_file():
                    raise ValueError("agent.json entrypoint must refer to a file inside the selected agent folder")
            except (json.JSONDecodeError, TypeError) as exc:
                raise ValueError(f"invalid agent.json: {exc}") from exc
        if entry is None:
            candidates = sorted(p for p in agent_paths if p.suffix.lower() == ".py" and p.name not in {"__init__.py", "agent_sdk.py"})
            entry = next((p for p in candidates if p.parent == selected_agent), candidates[0] if candidates else None)
        if entry is not None:
            entries.append((entry, str(entry.relative_to(selected_agent))))
    if not entries:
        raise ValueError("could not find any selected Python agent entrypoints")

    agents = _build_agent_labels(entries)
    cfg = RunConfig(body)

    arena_dir = out / "selected_arenas"
    arena_paths = _write_selected_folder(body.get("arena_files", []), arena_dir, "arena")
    arenas = []
    for fp in sorted(p for p in arena_paths if p.suffix.lower() == ".json"):
        try:
            d = json.loads(fp.read_text(encoding="utf-8"))
            d.setdefault("name", fp.stem)
            Arena(d, source=str(fp))
            arenas.append(d)
        except (json.JSONDecodeError, ArenaError, ValueError, KeyError) as exc:
            raise ValueError(f"invalid arena {fp.name}: {exc}") from exc
    if not arenas:
        raise ValueError("the selected arena folder contains no .json arena files")

    hero_index = _hero_index(agents, cfg.hero)
    if cfg.mode == "hero":
        if len(agents) < 2:
            raise ValueError(f"Hero mode needs at least 2 selected agents: the hero and one rival; received {len(agents)}")
        if hero_index is None:
            raise ValueError(f"unknown hero entrypoint {cfg.hero!r}; pick one of {', '.join(label for _, label in agents)}")
        projected_matches = cfg.hero_matches * cfg.repetitions
        specs, arena_batches = build_hero_specs(agents, arenas, hero_index, cfg.fill, cfg.seed, out,
                                                cfg.timeout_ms, cfg.startup_ms, cfg.hero_matches, cfg.repetitions)
    else:
        if len(agents) < 4:
            raise ValueError(f"Exhaustive combination mode needs at least 4 selected agents; received {len(agents)}")
        import math
        projected_matches = math.comb(len(agents), 4) * len(arenas) * cfg.repetitions
        specs, arena_batches = build_exhaustive_specs(agents, arenas, cfg.seed, out, cfg.timeout_ms, cfg.startup_ms,
                                                       cfg.repetitions)
    if projected_matches > MAX_MATCHES:
        raise ValueError(f"this tournament requires {projected_matches:,} matches; limit is {MAX_MATCHES:,}. "
                         "Select fewer agents, arenas or repetitions"
                         + (", or lower the match count" if cfg.mode == "hero" else "") + ".")
    labels = [label for _, label in agents]
    arena_names = [a.get("name", f"Arena {i+1}") for i, a in enumerate(arenas)]
    fingerprint = cfg.fingerprint(labels, arena_names)
    digest = hashlib.sha1(json.dumps(fingerprint, sort_keys=True).encode()).hexdigest()[:10]
    slug = _clean_run_name(body.get("run_name") or "")
    run_tag = f"{slug}-{digest}" if slug else digest
    if slug:
        out = LAB.parent / "results" / "web" / run_tag        # stable folder so a resumed run finds its own replays
        out.mkdir(parents=True, exist_ok=True)
    for sub in ARTIFACT_DIRS:
        (out / sub).mkdir(parents=True, exist_ok=True)

    workers, worker_note = suggest_workers(cfg.max_workers)
    cfg.max_workers = workers
    resume_path = CHECKPOINTS / f"{run_tag}.json"
    resumed_ids: set = set()
    restored_board = None
    restored_field = None
    resume_note = ""
    if cfg.auto_resume and resume_path.exists():
        try:
            prior = Checkpoint.load(resume_path, fingerprint, job_id=run_tag)
            resumed_ids = set(prior.completed)
            restored_board, restored_field = prior.board_json, prior.field_json
            resume_note = f"resuming {len(resumed_ids):,} already-finished match(es) from {resume_path.name}"
            if not slug:
                resume_note += (" (this run has no run_name, so its output folder is per-request: replay files written "
                                "before the restart stay in the earlier folder)")
        except CheckpointMismatch as exc:
            resume_note = f"ignoring unusable checkpoint: {exc}"
            resumed_ids = set()
    pending_specs = [s for s in specs if s["match_id"] not in resumed_ids]

    arena_status = [{"index": i, "name": f"Arena {i+1} — {a.get('name', f'Arena {i+1}')}", "status": "waiting",
                     "total": len(batch), "done": 0, "failed": 0}
                    for i, (a, batch) in enumerate(zip(arenas, arena_batches))]
    for spec in specs:
        if spec["match_id"] in resumed_ids:
            arena_status[spec["arena_index"]]["done"] += 1
    checkpoint = Checkpoint(resume_path, fingerprint, job_id=run_tag)
    if resumed_ids:
        checkpoint.completed = set(resumed_ids)
        checkpoint.rows = list(_prior_rows(resume_path))
        checkpoint.failures = {}
    job = {
        "id": job_id, "run_tag": run_tag, "state": "running", "total": len(specs), "done": len(resumed_ids),
        "completed": len(resumed_ids), "failed": 0,
        "hero": (agents[hero_index][1] if cfg.mode == "hero" else "exhaustive 4-agent combinations"), "agent_count": len(agents),
        "agent_names": labels, "out": str(out), "results": {},
        "summary": None, "error": None, "log": [worker_note] + ([resume_note] if resume_note else []),
        "started": time.time(), "clock_start": time.time(), "clock_base_done": len(resumed_ids),
        "arena_status": arena_status, "current_arena": None, "current_match": None,
        "live": None, "live_watched": 0.0, "arena_batches": arena_batches, "match_updates": [], "diagnostic_tags": {},
        "pause_event": threading.Event(), "stop_event": threading.Event(),
        "cfg": cfg, "workers": workers, "worker_note": worker_note, "pending_specs": pending_specs,
        "specs": specs, "resumed": len(resumed_ids), "checkpoint": checkpoint,
        "live_results": [], "live_board": (LiveLeaderboard.from_json(restored_board) if restored_board else LiveLeaderboard()),
        "live_field": (LiveField.from_json(restored_field) if restored_field else LiveField(FIELD_KEYS)),
        "match_seconds": 0.0, "last_refresh": 0, "last_refresh_time": 0.0, "last_checkpoint": len(resumed_ids),
        "rate_per_second": None, "eta_seconds": None, "fingerprint": fingerprint,
    }
    job["pause_event"].set()
    _refresh_live_summary(job)
    with JOBS_LOCK:
        JOBS[job_id] = job
    threading.Thread(target=run_job, args=(job,), daemon=True).start()
    return job


def _watched(job) -> bool:
    """True while a browser has asked for the live panel within the last few seconds."""
    return time.time() - job.get("live_watched", 0.0) < 5.0


def _set_running_arena(job, spec):
    arena_state = job["arena_status"][spec.get("arena_index", 0)]
    if arena_state["status"] == "waiting":
        arena_state["status"] = "running"
    job["current_arena"] = arena_state["name"]


def _record_failure(job, spec, exc):
    """A failed match is counted as failed, never as completed."""
    arena_state = job["arena_status"][spec.get("arena_index", 0)]
    detail = f"{spec['match_id']} failed: {type(exc).__name__}: {exc}"
    job["log"].append(detail)
    job["failed"] += 1
    job["done"] += 1
    arena_state["done"] += 1
    arena_state["failed"] += 1
    job["checkpoint"].note_failure(spec["match_id"], detail)


def _ingest(job, payload) -> bool:
    """Fold one finished match into counters, accumulators, checkpoint and live view."""
    result, row = payload["result"], payload["row"]
    match_id = result["match_id"]
    if not job["checkpoint"].note_match(row, payload["seconds"]):
        return False              # duplicate after a pool restart: never fold a match twice
    job["diagnostic_tags"][match_id] = payload["tags"]
    stored = {"labels": payload["labels"], "hero_seat": payload["hero_seat"], "arena": result["arena"],
              "tags": [list(t) for t in payload["tags"]], "problems": payload["problems"]}
    stored.update(payload["files"])
    job["results"][match_id] = stored
    job["live_results"].append(result)
    job["live_board"].add(result)
    job["live_field"].add(result)
    job["match_updates"].append(row)
    job["completed"] += 1
    job["done"] += 1
    job["match_seconds"] += payload["seconds"]
    job["arena_status"][payload["arena_index"]]["done"] += 1
    if payload.get("live"):
        job["live"] = payload["live"]
    return True


def _save_checkpoint(job):
    cp = job["checkpoint"]
    try:
        cp.save(extra={
            "out_dir": job["out"],
            "board": job["live_board"].to_json(),
            "field": job["live_field"].to_json(),
            "elapsed_seconds": round(time.time() - job["started"], 2),
            "config": job["cfg"].as_dict(),
            "arena_status": [{k: a[k] for k in ("index", "name", "status", "total", "done", "failed")}
                             for a in job["arena_status"]],
        })
        job["checkpoint_saved_at"] = time.time()
    except OSError as exc:
        job["log"].append(f"checkpoint write failed: {type(exc).__name__}: {exc}")


def _maintain(job, cfg, force=False):
    """Batched summary refresh and checkpointing, replacing the old every-match rescan."""
    if force or (job["done"] - job["last_refresh"] >= cfg.batch_size
                 or time.time() - job["last_refresh_time"] >= 2.0):
        _refresh_live_summary(job)
        job["last_refresh"] = job["done"]
        job["last_refresh_time"] = time.time()
    interval = cfg.checkpoint_interval
    if interval and (force or job["done"] - job["last_checkpoint"] >= interval):
        _save_checkpoint(job)
        job["last_checkpoint"] = job["done"]


def _run_serial(job, specs, cfg, policy):
    """Single-worker path: runs in the parent so per-tick live frames still stream."""
    for spec in specs:
        if job["stop_event"].is_set():
            job["state"] = "stopped"
            break
        job["pause_event"].wait()
        if job["stop_event"].is_set():
            job["state"] = "stopped"
            break
        _set_running_arena(job, spec)
        job["current_match"] = spec["match_id"]

        def on_tick(update, _job=job, _spec=spec):
            _job["pause_event"].wait()
            if _job["stop_event"].is_set():
                return False
            live = _job.get("live")
            if not live or live.get("match_id") != _spec["match_id"]:
                live = {"match_id": _spec["match_id"], "arena": _spec["arena"].get("name", "arena"),
                        "labels": [a[1] for a in _spec["agents"]], "map": update["map"], "events": [], "frames": [], "complete": False}
                _job["live"] = live
            live["frames"].append(update["frame"])
            live["events"] = update.get("events", [])
            live["tick"] = update["tick"]
            return True

        started = time.monotonic()
        try:
            result = play_match(spec, on_tick=on_tick)
        except Exception as exc:
            _record_failure(job, spec, exc)
            _maintain(job, cfg)
            continue
        payload = finalize(spec, result, dict(policy, live=False), time.monotonic() - started)
        _ingest(job, payload)
        _maintain(job, cfg)
        if job["stop_event"].is_set():
            job["state"] = "stopped"
            break


def _run_parallel(job, specs, cfg, policy):
    """Pool path: one persistent pool for the whole job, so worker processes are reused.

    Pause and stop gate *dispatch*. Matches already running finish normally, which is the
    only sane granularity once up to `workers` matches are in flight, and their results are
    kept rather than thrown away.
    """
    from collections import deque
    from concurrent.futures import FIRST_COMPLETED, ProcessPoolExecutor, wait
    from concurrent.futures.process import BrokenProcessPool

    workers = cfg.max_workers
    window = max(workers * 2, workers + 2)
    queue = deque(specs)
    futs = {}
    pool = ProcessPoolExecutor(max_workers=workers)
    pool_restarts = 0
    try:
        while True:
            while len(futs) < window:
                if job["stop_event"].is_set() or not queue:
                    break
                if not job["pause_event"].wait(0.25):
                    continue
                if job["stop_event"].is_set():
                    break
                spec = queue.popleft()
                _set_running_arena(job, spec)
                job["current_match"] = spec["match_id"]
                futs[pool.submit(run_match_task, spec, dict(policy, live=_watched(job)))] = spec
            if not futs:
                break
            done_futs, _not_done = wait(list(futs), timeout=5.0, return_when=FIRST_COMPLETED)
            if not done_futs:
                if job["stop_event"].is_set() and queue:
                    for fut in list(futs):        # queued work is cancelled, running work finishes
                        if fut.cancel():
                            spec = futs.pop(fut)
                            queue.appendleft(spec)
                continue
            for fut in done_futs:
                spec = futs.pop(fut)
                try:
                    payload = fut.result()
                except BrokenProcessPool as exc:
                    if pool_restarts >= 3:
                        raise RuntimeError(f"worker pool died repeatedly ({pool_restarts} restarts); last error: {exc}") from exc
                    pool_restarts += 1
                    job["log"].append(f"worker pool lost; requeueing {len(futs) + 1} match(es) "
                                      f"({type(exc).__name__}: {exc})")
                    for pending in list(futs):
                        pending.cancel()
                    requeue = [spec] + [futs.pop(p) for p in list(futs) if p not in done_futs]
                    pool.shutdown(wait=False, cancel_futures=True)
                    pool = ProcessPoolExecutor(max_workers=workers)
                    if not job["stop_event"].is_set():
                        queue.extendleft(reversed(requeue))
                    continue
                except Exception as exc:
                    _record_failure(job, spec, exc)
                    _maintain(job, cfg)
                    continue
                _ingest(job, payload)
                _maintain(job, cfg)
            if job["stop_event"].is_set() and not queue:
                still = [f for f in list(futs) if f.cancel()]
                for f in still:
                    futs.pop(f)
                if not futs:
                    break
    finally:
        pool.shutdown(wait=True, cancel_futures=True)
    if job["stop_event"].is_set():
        job["state"] = "stopped"


def run_job(job):
    cfg = job["cfg"]
    policy = {"save_replays": cfg.save_replays, "out_dir": job["out"],
              "replay_ids": cfg.selected_replay_ids, "bad_place": 3, "live": False}
    specs = job["pending_specs"]
    try:
        if specs:
            if cfg.max_workers <= 1:
                _run_serial(job, specs, cfg, policy)
            else:
                _run_parallel(job, specs, cfg, policy)
        _maintain(job, cfg, force=True)
        results = job["live_results"]
        if job["state"] == "stopped":
            for arena_state in job["arena_status"]:
                if arena_state["status"] != "done":
                    arena_state["status"] = "stopped"
            _refresh_live_summary(job)
            if results:
                rep = write_reports(results, job["out"], job["hero"], save_replays="pre_saved",
                                    precomputed_tags_by_match=job["diagnostic_tags"])
                job["summary"] = {**job["summary"], "leaderboard": rep["board"], "problems": rep["tags"],
                                  "field": rep["field"], "arena_status": job["arena_status"]}
            _save_checkpoint(job)
            return
        if not results:
            raise RuntimeError("no match completed; see log")
        rep = write_reports(results, job["out"], job["hero"], save_replays="pre_saved",
                            precomputed_tags_by_match=job["diagnostic_tags"])
        job["summary"] = {
            "hero": job["hero"], "mode": "exhaustive combinations", "agent_count": job["agent_count"],
            "agent_names": job["agent_names"], "total_matches": job["total"], "completed_matches": len(results),
            "failed_matches": job["failed"], "leaderboard": rep["board"], "problems": rep["tags"], "matches": [],
            "help": TAG_HELP, "critical": sorted(CRITICAL), "field": rep["field"],
            "report_dir": job["out"], "arena_status": job["arena_status"],
            "config": cfg.as_dict(), "resumed_matches": job["resumed"],
        }
        for arena_index, arena_state in enumerate(job["arena_status"]):
            arena_state["status"] = "done"
            arena_state["completed_matches"] = arena_state["done"] - arena_state["failed"]
            arena_state["leaderboard"] = leaderboard([r for r in results if r["match_id"].startswith(f"a{arena_index:02d}_")])
        job["state"] = "done"
        _save_checkpoint(job)
    except Exception as exc:
        job["state"] = "error"
        job["error"] = f"{type(exc).__name__}: {exc}"
        try:
            _save_checkpoint(job)
        except Exception:
            pass


class Handler(BaseHTTPRequestHandler):
    server_version = f"ArenaLab/{BUILD_ID}"

    def log_message(self, fmt, *a):  # quiet
        pass

    def _send(self, code, payload, ctype="application/json"):
        body = payload if isinstance(payload, bytes) else json.dumps(payload).encode()
        self.send_response(code)
        self.send_header("Content-Type", ctype + ("; charset=utf-8" if ctype.startswith("text") or ctype == "application/json" else ""))
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        u = urlparse(self.path)
        q = {k: v[0] for k, v in parse_qs(u.query).items()}
        if u.path in ("/", "/index.html"):
            return self._send(200, (WEB / "index.html").read_bytes(), "text/html")
        if u.path == "/api/version":
            from utils.perf import default_workers, visible_cpus
            return self._send(200, {"build": BUILD_ID, "project_dir": str(LAB),
                                    "cpus": visible_cpus(), "workers": default_workers()})
        if u.path == "/api/arenas":
            return self._send(200, {"arenas": list_arenas(), "builtins": list(BUILTIN)})
        if u.path == "/api/job":
            j = JOBS.get(q.get("id", ""))
            if not j:
                return self._send(404, {"error": "unknown job"})
            try:
                cursor = max(0, int(q.get("since", "0")))
            except ValueError:
                return self._send(400, {"error": "since must be an integer"})
            summary = dict(j["summary"]) if j.get("summary") else None
            updates = j.get("match_updates", [])[cursor:]
            if summary is not None:
                summary["matches"] = []  # match rows are delivered incrementally below
                summary["is_final"] = j["state"] == "done"
            return self._send(200, {"id": j["id"], "run_tag": j.get("run_tag"), "state": j["state"],
                                    "total": j["total"], "done": j["done"],
                                    "completed": j["completed"], "failed": j.get("failed", 0),
                                    "hero": j["hero"], "agent_count": j["agent_count"],
                                    "error": j["error"], "log": j["log"][-20:], "summary": summary,
                                    "arena_status": [dict(a) for a in j["arena_status"]],
                                    "current_arena": j["current_arena"],
                                    "current_match": j["current_match"], "match_updates": updates,
                                    "match_cursor": cursor + len(updates),
                                    "workers": j.get("workers"), "resumed": j.get("resumed", 0),
                                    "eta_seconds": j.get("eta_seconds"),
                                    "matches_per_second": j.get("rate_per_second"),
                                    "elapsed_seconds": round(time.time() - j["started"], 1),
                                    "checkpoint": str(j["checkpoint"].path) if j.get("checkpoint") else None})
        if u.path == "/api/checkpoints":
            files = sorted(CHECKPOINTS.glob("*.json"), key=lambda p: p.stat().st_mtime, reverse=True)[:40]
            return self._send(200, {"checkpoints": [_checkpoint_preview(p) for p in files]})
        if u.path == "/api/match":
            j = JOBS.get(q.get("job", ""))
            m = j and j["results"].get(q.get("id", ""))
            if not m:
                return self._send(404, {"error": "unknown match"})
            missing = [key for key in ("replay_path", "trace_path", "events_path")
                       if not (m.get(key) and Path(m[key]).is_file())]
            if missing:
                policy = (j.get("cfg").save_replays) if j.get("cfg") else "unknown"
                return self._send(409, {"error": f"replay for {q.get('id')} was not stored (SAVE_REPLAYS={policy}). "
                                                 "Use SAVE_REPLAYS=all to keep every replay, or =selected with match ids."})
            payload = dict(m)
            try:
                payload["replay"] = json.loads(Path(m["replay_path"]).read_text(encoding="utf-8"))
                payload["trace"] = json.loads(Path(m["trace_path"]).read_text(encoding="utf-8"))
                payload["events"] = json.loads(Path(m["events_path"]).read_text(encoding="utf-8"))
            except (OSError, json.JSONDecodeError) as exc:
                return self._send(500, {"error": f"stored match data unreadable: {type(exc).__name__}: {exc}"})
            for key in ("replay_path", "trace_path", "events_path"):
                payload.pop(key, None)
            return self._send(200, payload)
        if u.path == "/api/live":
            j = JOBS.get(q.get("job", ""))
            if not j or not j.get("live"):
                return self._send(404, {"error": "no live match yet"})
            j["live_watched"] = time.time()      # keeps the worker sending frames only while watched
            live = j["live"]
            return self._send(200, {**live, "frames": list(live["frames"])})
        self._send(404, {"error": "not found"})

    def do_POST(self):
        path = urlparse(self.path).path
        if path == "/api/control":
            n = int(self.headers.get("Content-Length", 0))
            if n > 64 * 1024:
                return self._send(413, {"error": "control request too large"})
            try:
                body = json.loads(self.rfile.read(n))
                j = JOBS.get(str(body.get("id", "")))
                action = body.get("action")
                if not j:
                    return self._send(404, {"error": "unknown job"})
                if action == "pause" and j["state"] == "running":
                    j["pause_event"].clear(); j["state"] = "paused"
                elif action == "resume" and j["state"] == "paused":
                    j["pause_event"].set(); j["state"] = "running"
                elif action == "stop" and j["state"] in ("running", "paused"):
                    j["stop_event"].set(); j["pause_event"].set()
                else:
                    return self._send(400, {"error": f"cannot {action} while job is {j['state']}"})
                return self._send(200, {"id": j["id"], "state": j["state"], "action": action})
            except (ValueError, TypeError) as exc:
                return self._send(400, {"error": str(exc)})
        if path != "/api/run":
            return self._send(404, {"error": "not found"})
        n = int(self.headers.get("Content-Length", 0))
        if n > MAX_BODY:
            return self._send(413, {"error": "upload too large"})
        try:
            body = json.loads(self.rfile.read(n))
            job = make_job(body)
        except (ValueError, KeyError, ArenaError, FileNotFoundError, TypeError) as exc:
            return self._send(400, {"error": str(exc)})
        except Exception as exc:
            # Never let an unexpected validator/engine exception close the HTTP
            # connection: the browser loading screen needs a readable error.
            import traceback
            traceback.print_exc()
            return self._send(500, {"error": f"Internal Arena Lab error: {type(exc).__name__}: {exc}"})
        self._send(200, {"id": job["id"], "total": job["total"], "hero": job["hero"], "agent_count": job["agent_count"], "arena_count": len(job["arena_status"])})


def serve(host="127.0.0.1", port=8765, open_browser=True):
    httpd = ThreadingHTTPServer((host, port), Handler)
    url = f"http://{host}:{port}/"
    print(f"Arena lab UI: {url}   (Ctrl+C to stop)")
    print(f"Arena Lab build: {BUILD_ID}")
    print(f"Project directory: {LAB}")
    print("Uploaded agents run as local programs under your user: only use code you trust.")
    if open_browser:
        import webbrowser
        threading.Timer(0.6, lambda: webbrowser.open(url)).start()
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        print("\nbye")
