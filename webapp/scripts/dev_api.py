#!/usr/bin/env python3
"""Local stand-in for the Vercel Python functions.

Vite proxies /api here, so `npm run dev` + `npm run dev:api` works without a
Vercel login. Usage: python3 scripts/dev_api.py [port]
"""
from __future__ import annotations

import sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

WEBAPP = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(WEBAPP / "api"))

import health  # noqa: E402
import simulate  # noqa: E402


class DevRouter(simulate.handler):
    def do_GET(self) -> None:  # noqa: N802
        if self.path.rstrip("/") in ("/api/health", "/health"):
            health.handler.do_GET(self)
        else:
            self.send_error(404)

    def do_POST(self) -> None:  # noqa: N802
        if self.path.rstrip("/") in ("/api/simulate", "/simulate"):
            super().do_POST()
        else:
            self.send_error(404)

    def log_message(self, fmt: str, *args) -> None:
        sys.stderr.write("[dev-api] " + (fmt % args) + "\n")


def main() -> None:
    port = int(sys.argv[1]) if len(sys.argv) > 1 else 8000
    server = ThreadingHTTPServer(("127.0.0.1", port), DevRouter)
    print(f"dev API on http://127.0.0.1:{port}  (POST /api/simulate, GET /api/health)")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
