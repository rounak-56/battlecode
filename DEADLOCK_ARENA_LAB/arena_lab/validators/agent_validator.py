"""Agent source validation.

Validates a candidate agent the way the tournament runner is about to use it, without
executing it. Syntax is checked with compile()/ast rather than py_compile, so validating
an agent never writes __pycache__ into the user's source folder.

The contract (see sdk/agent_sdk.py): the file defines ``decide(observation)`` and drives
it under a ``__main__`` guard -- either by handing it to the SDK's ``run()`` or by reading
the NDJSON protocol from stdin itself.
"""
from __future__ import annotations

import ast
import shutil
import subprocess
from pathlib import Path

MAX_AGENT_BYTES = 512 * 1024
AGENT_SUFFIXES = (".py",)
CPP_SUFFIXES = (".cpp", ".cc", ".cxx")

#: Legal, but worth surfacing: uploaded agents run as ordinary programs under the
#: uploader's own account, exactly like `lab.py run` does.
NOTABLE_IMPORTS = {
    "subprocess": "starts other programs",
    "socket": "opens network sockets",
    "requests": "makes outbound HTTP requests",
    "urllib": "makes outbound requests",
    "shutil": "can move or delete files",
    "threading": "starts background threads",
    "multiprocessing": "starts more processes",
    "os": "reaches the filesystem and environment",
}


def _result(name: str, path: str = "") -> dict:
    return {"name": name, "path": path, "kind": "python", "ok": True,
            "errors": [], "warnings": [], "info": {}}


def _module_level_names(tree: ast.Module):
    funcs, vars_ = set(), set()
    for node in tree.body:
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            funcs.add(node.name)
        elif isinstance(node, ast.ClassDef):
            vars_.add(node.name)
        elif isinstance(node, ast.Assign):
            for tgt in node.targets:
                if isinstance(tgt, ast.Name):
                    vars_.add(tgt.id)
        elif isinstance(node, ast.ImportFrom) and node.module == "agent_sdk":
            funcs.update(a.asname or a.name for a in node.names)
    return funcs, vars_


def _has_main_guard(tree: ast.Module) -> bool:
    for node in ast.walk(tree):
        if not isinstance(node, ast.If):
            continue
        test = node.test
        if isinstance(test, ast.Compare) and isinstance(test.left, ast.Name) and test.left.id == "__name__":
            return True
    return False


def _calls_in_main_guard(tree: ast.Module):
    """Every function name invoked inside the __main__ block."""
    names = set()
    for node in ast.walk(tree):
        if not (isinstance(node, ast.If) and isinstance(node.test, ast.Compare)
                and isinstance(node.test.left, ast.Name) and node.test.left.id == "__name__"):
            continue
        for inner in ast.walk(node):
            if isinstance(inner, ast.Call):
                fn = inner.func
                if isinstance(fn, ast.Name):
                    names.add(fn.id)
                elif isinstance(fn, ast.Attribute):
                    names.add(fn.attr)
    return names


def _imports_of(tree: ast.Module) -> set:
    mods = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            mods.update(a.name.split(".")[0] for a in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module:
            mods.add(node.module.split(".")[0])
    return mods


def validate_text(name: str, text: str, path: str = "") -> dict:
    """Validate agent source given as text (Colab upload arrives this way)."""
    rep = _result(name, path)
    suffix = Path(name).suffix.lower()

    if suffix in CPP_SUFFIXES:
        rep["kind"] = "cpp"
        rep["info"]["note"] = ("C/C++ agents are not run from source: runner.py treats any non-.py path as an "
                               "already-built executable. Compile it first (see compile_cpp) and register the binary.")
        return rep
    if suffix and suffix not in AGENT_SUFFIXES:
        rep["kind"] = "other"
        rep["info"]["note"] = ("treated as a prebuilt executable by runner.py (any non-.py path is exec'd directly); "
                               "source validation skipped")
        return rep

    raw = text.encode("utf-8", "replace")
    rep["info"]["bytes"] = len(raw)
    rep["info"]["lines"] = text.count("\n") + 1
    if len(raw) > MAX_AGENT_BYTES:
        rep["ok"] = False
        rep["errors"].append(f"agent is {len(raw):,} bytes, over the {MAX_AGENT_BYTES:,} byte limit")
        return rep

    try:
        tree = ast.parse(text, filename=name)
    except SyntaxError as exc:
        rep["ok"] = False
        rep["errors"].append(f"syntax error at line {exc.lineno}: {exc.msg}")
        return rep
    except (ValueError, UnicodeDecodeError) as exc:
        rep["ok"] = False
        rep["errors"].append(f"could not parse source: {type(exc).__name__}: {exc}")
        return rep

    funcs, vars_ = _module_level_names(tree)
    has_decide = "decide" in funcs or "decide" in vars_
    guarded = _has_main_guard(tree)
    main_calls = _calls_in_main_guard(tree)
    imports = _imports_of(tree)

    rep["info"].update({"has_decide": has_decide, "main_guard": guarded,
                        "main_calls": sorted(main_calls), "imports": sorted(imports)})

    if not has_decide:
        rep["ok"] = False
        rep["errors"].append("does not define a module-level decide(observation)")

    launches = bool({"run", "main"} & main_calls) or bool(imports & {"agent_sdk"})
    reads_stdin = any(isinstance(n, ast.Attribute) and n.attr in ("stdin", "readline") for n in ast.walk(tree))
    if not (launches or reads_stdin):
        rep["ok"] = False
        rep["errors"].append("never starts the protocol loop: no run(decide) call and no stdin reading")

    if guarded and not launches and not reads_stdin:
        rep["warnings"].append("__main__ guard present but it does not call the SDK run()")
    if not guarded and (launches or reads_stdin):
        rep["warnings"].append("protocol loop is not inside an if __name__ == '__main__' guard")
    risky = sorted(m for m in imports if m in NOTABLE_IMPORTS)
    if risky:
        rep["warnings"].append("uses " + ", ".join(f"{m} ({NOTABLE_IMPORTS[m]})" for m in risky))
    return rep


def validate_file(path) -> dict:
    p = Path(path)
    if not p.is_file():
        rep = _result(p.name, str(p))
        rep["ok"] = False
        rep["errors"].append("file not found")
        return rep
    suffix = p.suffix.lower()
    if suffix in CPP_SUFFIXES or suffix not in AGENT_SUFFIXES:
        rep = validate_text(p.name, "", str(p))
        return rep
    try:
        text = p.read_text(encoding="utf-8", errors="replace")
    except OSError as exc:
        rep = _result(p.name, str(p))
        rep["ok"] = False
        rep["errors"].append(f"unreadable: {exc}")
        return rep
    return validate_text(p.name, text, str(p))


def validate_dir(folder, patterns=("*_agent.py", "*.py")) -> list:
    found = []
    for pat in patterns:
        found.extend(sorted(Path(folder).glob(pat)))
    seen, out = set(), []
    for fp in found:
        if fp.resolve() in seen:
            continue
        seen.add(fp.resolve())
        out.append(validate_file(fp))
    return out


def unique_destination(dest_dir: Path, filename: str) -> Path:
    """Never overwrite an existing upload: stem gets _v2, _v3, ... instead."""
    dest_dir = Path(dest_dir)
    dest_dir.mkdir(parents=True, exist_ok=True)
    candidate = dest_dir / filename
    if not candidate.exists():
        return candidate
    stem, suffix = Path(filename).stem, Path(filename).suffix
    n = 2
    while (dest_dir / f"{stem}_v{n}{suffix}").exists():
        n += 1
    return dest_dir / f"{stem}_v{n}{suffix}"


def compile_cpp(source, output=None, std: str = "c++20", include_dirs=()) -> dict:
    """Build a C++ agent if a compiler is present. Never assumed to exist."""
    src = Path(source)
    out = Path(output) if output else src.with_suffix("")
    compiler = shutil.which("g++") or shutil.which("clang++") or shutil.which("c++")
    if not compiler:
        return {"ok": False, "compiler": None,
                "error": "no C++ compiler on PATH (g++/clang++); build the binary elsewhere and upload it"}
    cmd = [compiler, f"-std={std}", "-O2", str(src), "-o", str(out)]
    for inc in include_dirs:
        cmd.insert(1, f"-I{inc}")
    try:
        proc = subprocess.run(cmd, capture_output=True, text=True, timeout=180)
    except (subprocess.TimeoutExpired, OSError) as exc:
        return {"ok": False, "compiler": compiler, "error": f"{type(exc).__name__}: {exc}"}
    return {"ok": proc.returncode == 0, "compiler": compiler, "command": " ".join(cmd),
            "output": str(out), "stderr": proc.stderr[-2000:]}


if __name__ == "__main__":
    import json
    import sys
    targets = sys.argv[1:] or ["my_agent.py"]
    print(json.dumps([validate_file(t) for t in targets], indent=1))
