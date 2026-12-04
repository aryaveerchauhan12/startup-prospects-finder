#!/usr/bin/env python3
"""Zero-dependency local Web UI server for Startup Prospect Finder.

Run: python server.py
Opens http://localhost:8765 so anyone can enter custom roles/topics/locations,
click 'Start Finding Leads', and view presentable startup cards with contacts.
"""
import http.server
import json
import os
import webbrowser
from pathlib import Path

import prospect_finder as pf

ROOT = Path(__file__).resolve().parent
PORT = int(os.environ.get("PORT", "8765"))


def _split_csv(val):
    return [x.strip() for x in (val or "").split(",") if x.strip()]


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

        os.environ["CONFIG_PATH"] = str(ROOT / "config.json")
        cfg = pf.load_config()
        roles = _split_csv(body.get("roles"))
        topics = _split_csv(body.get("topics"))
        locations = _split_csv(body.get("locations"))
        if roles:
            cfg["roles"] = roles
            cfg["strong_roles"] = roles
        if topics:
            cfg["topics"] = topics
        cfg["locations"] = locations or ["worldwide", "anywhere", "global", "india", "remote"]
        cfg["min_score"] = 2

        rows, stats = pf.search_prospects(cfg, enrich=True)
        known = pf.existing_links(str(ROOT / "prospects.csv"))
        fresh = [r for r in rows if r.get("link") and r["link"] not in known]
        if fresh:
            pf.append_csv(str(ROOT / "prospects.csv"), fresh)

        summary = (
            f"Found {stats['matches']} matching leads ({len(fresh)} new saved) — "
            f"{stats['funding']} funding signals, {stats['hiring']} hidden/remote jobs"
        )
        self._send_json({"ok": True, "summary": summary, "rows": rows})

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
