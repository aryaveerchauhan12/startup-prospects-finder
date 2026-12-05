#!/usr/bin/env python3
"""
24/7 Health Check for Startup Prospect Finder.
Verifies:
1. Live Vercel homepage returns 200 and contains key UI markers.
2. Live /docs/prospects_people.json returns 200 and valid JSON.
3. Live POST /api/run returns ok=True with > 0 rows.
"""
import json
import sys
import urllib.request

BASE_URL = "https://startup-prospects-finder.vercel.app"


def check():
    errors = []

    # 1. Homepage
    try:
        with urllib.request.urlopen(BASE_URL + "/", timeout=20) as r:
            html = r.read().decode("utf-8", errors="ignore")
            if r.status != 200 or "Prospect Search" not in html or "Outreach Studio" not in html:
                errors.append(f"Homepage check failed: status={r.status}")
            else:
                print("OK: Homepage 200 + Prospect Search + Outreach Studio present")
    except Exception as e:
        errors.append(f"Homepage error: {e}")

    # 2. Prospect directory JSON
    try:
        with urllib.request.urlopen(BASE_URL + "/docs/prospects_people.json", timeout=20) as r:
            data = json.loads(r.read().decode("utf-8"))
            if not isinstance(data, dict) or len(data) < 10:
                errors.append("prospects_people.json invalid or too small")
            else:
                print(f"OK: prospects_people.json loaded ({len(data)} startups)")
    except Exception as e:
        errors.append(f"prospects_people.json error: {e}")

    # 3. Live /api/run
    try:
        req = urllib.request.Request(
            BASE_URL + "/api/run",
            data=json.dumps({"roles": "growth, gtm", "topics": "ai, saas", "locations": "remote"}).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with urllib.request.urlopen(req, timeout=30) as r:
            res = json.loads(r.read().decode("utf-8"))
            if not res.get("ok") or not res.get("rows"):
                errors.append(f"/api/run returned empty or error: {res}")
            else:
                print(f"OK: /api/run returned {len(res['rows'])} rows")
    except Exception as e:
        errors.append(f"/api/run error: {e}")

    if errors:
        print("HEALTH_CHECK_FAILED:")
        for err in errors:
            print(" -", err)
        sys.exit(1)

    print("ALL HEALTH CHECKS PASSED")


if __name__ == "__main__":
    check()
