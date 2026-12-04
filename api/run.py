"""Vercel Python Serverless Function for live startup & hidden job discovery."""
import json
import os
import sys
import traceback
from http.server import BaseHTTPRequestHandler
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import prospect_finder as pf  # noqa: E402


def _split_csv(val):
    return [x.strip() for x in (val or "").split(",") if x.strip()]


class handler(BaseHTTPRequestHandler):
    def do_GET(self):
        self._send_json(200, {"ok": True, "runtime": "vercel"})

    def do_POST(self):
        try:
            length = int(self.headers.get("Content-Length", "0"))
            body = json.loads(self.rfile.read(length) or b"{}")

            cfg_file = ROOT / "config.json"
            if cfg_file.exists():
                os.environ["CONFIG_PATH"] = str(cfg_file)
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
            cfg["sources"]["arbeitnow"] = True

            rows, stats = pf.search_prospects(cfg, enrich=False)
            summary = (
                f"Found {stats['matches']} matching leads "
                f"({stats['funding']} funding signals, {stats['hiring']} hidden/remote jobs)"
            )
            self._send_json(200, {"ok": True, "summary": summary, "rows": rows})
        except BaseException as e:
            self._send_json(
                500,
                {"ok": False, "summary": f"Search error: {e}", "trace": traceback.format_exc(), "rows": []},
            )

    def _send_json(self, status, payload):
        raw = json.dumps(payload).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)
