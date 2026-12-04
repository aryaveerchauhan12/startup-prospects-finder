#!/usr/bin/env python3
"""Zero-dependency local Web UI server for Startup Prospect Finder.

Run: python server.py
Opens http://localhost:8765 so anyone can enter custom roles/topics/locations,
click 'Start Finding Leads', and view presentable startup cards with contacts.
"""
import http.server
import json
import os
import subprocess
import sys
import webbrowser
from pathlib import Path

ROOT = Path(__file__).resolve().parent
PORT = int(os.environ.get("PORT", "8765"))


class Handler(http.server.SimpleHTTPRequestHandler):
    def translate_path(self, path):
        clean_path = path.split("?", 1)[0].lstrip("/")
        if clean_path in ("", "index.html"):
            return str(ROOT / "docs" / "index.html")
        if clean_path == "prospects.csv":
            return str(ROOT / "prospects.csv")
        return str(ROOT / clean_path)

    def do_GET(self):
        if self.path.startswith("/api/health"):
            self._send_json({"ok": True})
            return
        super().do_GET()

    def do_POST(self):
        if self.path != "/api/run":
            self.send_error(404)
            return
        length = int(self.headers.get("Content-Length", "0"))
        body = json.loads(self.rfile.read(length) or b"{}")
        env = os.environ.copy()
        for key, env_name in (("roles", "ROLES"), ("topics", "TOPICS"), ("locations", "LOCATIONS")):
            if body.get(key, "").strip():
                env[env_name] = body[key].strip()
        env["USE_AGENT_REACH"] = "1"
        proc = subprocess.run(
            [sys.executable, str(ROOT / "prospect_finder.py"), "--enrich"],
            cwd=str(ROOT), env=env, capture_output=True, text=True, timeout=120,
        )
        summary = (proc.stdout or proc.stderr or "").strip().splitlines()[-1:] or ["Completed"]
        self._send_json({"ok": proc.returncode == 0, "summary": summary[0]})

    def _send_json(self, payload):
        raw = json.dumps(payload).encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)


if __name__ == "__main__":
    url = f"http://localhost:{PORT}"
    print(f"Startup Prospect Finder UI running at {url}")
    webbrowser.open(url)
    http.server.ThreadingHTTPServer(("127.0.0.1", PORT), Handler).serve_forever()
