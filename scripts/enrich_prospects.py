#!/usr/bin/env python3
"""
Zero-cost Prospect & Email Variation Enricher.
- Generates email variations (first@, first.last@, flast@, etc.)
- Verifies variations against Reacher (reacherhq/check-if-email-exists) when available
- Discovers missing startup team/investor contacts from public web/GitHub sources
- Updates docs/prospects_people.json incrementally
"""
import argparse
import json
import os
import pathlib
import re
import socket
import urllib.parse
import urllib.request

ROOT = pathlib.Path(__file__).resolve().parent.parent
DATA_PATH = ROOT / "docs" / "prospects_people.json"
REACHER_URL = os.environ.get("REACHER_URL", "http://127.0.0.1:8080/v0/check_email").strip()

EMAIL_RX = re.compile(r"\b([A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,})\b")
LI_ID_RX = re.compile(r"linkedin\.com/in/([A-Za-z0-9_-]+)", re.I)


def extract_domain(website: str) -> str:
    if not website:
        return ""
    m = re.search(r"https?://(?:www\.)?([^/\s?#]+)", website.strip(), re.I)
    return m.group(1).lower() if m else ""


def generate_variations(full_name: str, domain: str) -> list[str]:
    if not full_name or not domain:
        return []
    parts = [re.sub(r"[^a-z]", "", p.lower()) for p in full_name.strip().split()]
    parts = [p for p in parts if p]
    if not parts:
        return []
    first = parts[0]
    last = parts[-1] if len(parts) > 1 else ""
    out = [f"{first}@{domain}"]
    if last and last != first:
        out.extend([
            f"{first}.{last}@{domain}",
            f"{first[0]}{last}@{domain}",
            f"{first}{last[0]}@{domain}",
            f"{first}_{last}@{domain}",
            f"{last}@{domain}",
        ])
    return out


def reacher_available() -> bool:
    if not REACHER_URL:
        return False
    try:
        parsed = urllib.parse.urlparse(REACHER_URL)
        host = parsed.hostname or "127.0.0.1"
        port = parsed.port or 8080
        with socket.create_connection((host, port), timeout=2):
            return True
    except Exception:
        return False


def check_with_reacher(email: str) -> dict:
    try:
        payload = json.dumps({"to_email": email}).encode("utf-8")
        req = urllib.request.Request(
            REACHER_URL,
            data=payload,
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with urllib.request.urlopen(req, timeout=20) as resp:
            return json.loads(resp.read().decode("utf-8"))
    except Exception as e:
        return {"is_reachable": "unknown", "error": str(e)}


def ddg_search(query: str, max_results: int = 4) -> list[dict]:
    """Lightweight public DuckDuckGo HTML search without API keys."""
    try:
        url = "https://html.duckduckgo.com/html/?q=" + urllib.parse.quote(query)
        req = urllib.request.Request(
            url,
            headers={"User-Agent": "Mozilla/5.0 (compatible; ProspectFinderBot/1.0)"},
        )
        with urllib.request.urlopen(req, timeout=15) as resp:
            html = resp.read().decode("utf-8", errors="ignore")
        results = []
        for m in re.finditer(
            r'<a[^>]+class="result__a"[^>]+href="([^"]+)"[^>]*>(.*?)</a>',
            html,
            re.S | re.I,
        ):
            href = urllib.parse.unquote(m.group(1))
            if "uddg=" in href:
                qs = urllib.parse.parse_qs(urllib.parse.urlparse(href).query)
                href = qs.get("uddg", [href])[0]
            title = re.sub(r"<[^>]+>", "", m.group(2)).strip()
            results.append({"title": title, "url": href})
            if len(results) >= max_results:
                break
        return results
    except Exception:
        return []


def infer_category(role: str) -> str:
    r = (role or "").lower()
    if any(w in r for w in ("investor", "partner", "board", "advisor", "vc")):
        return "investor"
    if any(w in r for w in ("founder", "ceo", "cto", "coo", "cfo", "cro", "cpo", "cmo", "chief")):
        return "cxo"
    return "employee"


def discover_people_for_company(company: str) -> list[dict]:
    items = ddg_search(f'"{company}" (Founder OR CEO OR Growth OR Investor) site:linkedin.com/in', max_results=4)
    people = []
    seen = set()
    for it in items:
        m = LI_ID_RX.search(it.get("url", ""))
        if not m:
            continue
        lid = m.group(1)
        if lid.lower() in seen:
            continue
        seen.add(lid.lower())
        raw_title = it.get("title", "")
        name = raw_title.split("-")[0].split("|")[0].strip()
        if not name or len(name) > 50:
            continue
        role_part = raw_title.split("-")[1].split("|")[0].strip() if "-" in raw_title else f"Team at {company}"
        people.append({
            "name": name,
            "role": role_part[:80],
            "category": infer_category(role_part),
            "email": "",
            "email_status": "",
            "linkedin_id": lid,
            "linkedin_url": f"https://www.linkedin.com/in/{lid}",
        })
    return people


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--batch", type=int, default=20, help="Max startups to process per run")
    args = parser.parse_args()

    if not DATA_PATH.exists():
        raise SystemExit(f"Missing {DATA_PATH}")

    data = json.loads(DATA_PATH.read_text(encoding="utf-8"))
    has_reacher = reacher_available()
    print(f"Loaded {len(data)} startups. Reacher available: {has_reacher}")

    processed = 0
    updated_people = 0
    verified_emails = 0

    for key, entry in data.items():
        if processed >= args.batch:
            break

        company = entry.get("company", "")
        website = entry.get("website", "")
        domain = extract_domain(website)
        needs_people = not entry.get("people")
        needs_email = any(not p.get("email") for p in entry.get("people", []))

        if not needs_people and not (has_reacher and domain and needs_email):
            continue

        processed += 1

        if needs_people and company:
            found = discover_people_for_company(company)
            if found:
                entry["people"] = found
                updated_people += 1

        # Try email variations via Reacher (never mark unverified guesses as verified)
        if has_reacher and domain and entry.get("people"):
            for p in entry["people"]:
                if p.get("email"):
                    continue
                # Skip investors because their email is at their VC firm domain, not the startup domain
                if p.get("category") == "investor":
                    continue
                for candidate in generate_variations(p.get("name", ""), domain):
                    res = check_with_reacher(candidate)
                    reach = res.get("is_reachable", "unknown")
                    smtp = res.get("smtp") or {}
                    if reach == "safe":
                        p["email"] = candidate
                        p["email_status"] = "verified"
                        verified_emails += 1
                        break
                    if reach == "risky" and not smtp.get("is_catch_all", True):
                        p["email"] = candidate
                        p["email_status"] = "risky"
                        verified_emails += 1
                        break
                    if smtp.get("is_catch_all"):
                        # Domain is catch-all; stop testing variations to avoid wasted checks
                        break

    DATA_PATH.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"Batch complete: processed={processed}, new_people_companies={updated_people}, verified_emails={verified_emails}")


if __name__ == "__main__":
    main()
