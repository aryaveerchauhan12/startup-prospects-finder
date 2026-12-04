#!/usr/bin/env python3
"""Finds recently funded startups and remote hiring posts that match your skills.

Sources (both free, no API key):
  - TechCrunch venture RSS (funding news)
  - Hacker News "Who is hiring" comments via the Algolia API

New leads scoring >= MIN_SCORE are appended to prospects.csv (and optionally
a Google Sheet). Edit the keyword lists below to change what counts as a match.
"""
import csv
import html
import json
import os
import re
import sys
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime, timezone

CSV_PATH = os.environ.get("CSV_PATH", "prospects.csv")
MIN_SCORE = int(os.environ.get("MIN_SCORE", "3"))
LOOKBACK_DAYS = int(os.environ.get("LOOKBACK_DAYS", "30"))

FUNDING_FEED = "https://techcrunch.com/category/venture/feed/"
HN_QUERIES = (
    "remote worldwide",
    "remote anywhere",
    "remote global",
    "remote india",
)

# ---- Edit these to tune matching -------------------------------------------
ROLE_RX = re.compile(
    r"(growth|partnership|business development|bizdev|founder'?s office|operations|"
    r"community|outbound|gtm|go-to-market|sales development|creator|ugc|\bintern(ship)?s?\b)", re.I)
STRONG_ROLE_RX = re.compile(
    r"(growth|partnership|business development|bizdev|founder'?s office|community|"
    r"outbound|gtm|sales development|creator|ugc)", re.I)
GEO_RX = re.compile(r"(worldwide|anywhere|global|india)", re.I)
BAD_GEO_RX = re.compile(
    r"(us only|u\.s\. only|us citizens? only|must be authorized to work in the us|"
    r"us-based only|us residents only)", re.I)
SEEKER_RX = re.compile(
    r"(^\s*location:\s*.*\bremote:\s*yes\b|\bseeking\s+(contract\s+)?work\b|\bwilling to relocate\b)",
    re.I)
ENTRY_RX = re.compile(r"(\bintern(ship)?s?\b|entry|junior|new grad|graduate)", re.I)
FUNDED_RX = re.compile(r"(seed|series a|raised|funded|y combinator|\byc\b)", re.I)
PAY_RX = re.compile(r"(\$\s?\d|\u20b9|usd|eur|salary)", re.I)
EMAIL_RX = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")
# -----------------------------------------------------------------------------

COLUMNS = ["score", "type", "company", "headline", "link", "email",
           "date", "signals", "found_on"]


def fetch(url):
    req = urllib.request.Request(url, headers={"User-Agent": "prospect-finder/1.0"})
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            return r.read().decode("utf-8", errors="replace")
    except Exception as e:  # one failing source should not kill the run
        print(f"WARNING: could not fetch {url}: {e}", file=sys.stderr)
        return None


def clean(text):
    text = re.sub(r"<[^>]+>", " ", text or "")
    return re.sub(r"\s+", " ", html.unescape(text)).strip()


def parse_funding(xml_text):
    out = []
    if not xml_text:
        return out
    try:
        root = ET.fromstring(xml_text)
    except ET.ParseError as e:
        print(f"WARNING: bad RSS: {e}", file=sys.stderr)
        return out
    for item in root.iter("item"):
        title = clean(item.findtext("title"))
        if not re.search(r"\b(raises?|raised|secures?|lands?|closes?|bags|nabs|snags|seed|series [a-d]|pre-seed)\b",
                         title, re.I):
            continue
        m = re.match(r"^(.+?)\s+(raises|raised|secures|lands|closes|bags|nabs|gets|snags)\b",
                     title, re.I)
        out.append({
            "type": "funding",
            "company": m.group(1).strip() if m else " ".join(title.split()[:3]),
            "headline": title,
            "link": (item.findtext("link") or "").strip(),
            "email": "",
            "date": (item.findtext("pubDate") or "").strip(),
            "signals": "recent funding",
        })
    return out


def parse_hiring(data):
    out = []
    for h in (data or {}).get("hits", []):
        story_title = (h.get("story_title") or "").lower()
        if "who wants to be hired" in story_title:
            continue
        text = clean(h.get("comment_text"))
        if not text or SEEKER_RX.search(text):
            continue
        if not ROLE_RX.search(text) or not GEO_RX.search(text) or BAD_GEO_RX.search(text):
            continue
        m = EMAIL_RX.search(text)
        out.append({
            "type": "hiring",
            "company": text.split("|")[0][:60].strip(),
            "headline": text[:280],
            "link": "https://news.ycombinator.com/item?id=" + str(h.get("objectID", "")),
            "email": m.group(0) if m else "",
            "date": h.get("created_at", ""),
            "signals": "hiring post",
        })
    return out


def fetch_hn_hits(since):
    """Fetch recent HN 'Who is hiring?' comments and remote-hiring matches."""
    hits_by_id = {}
    raw_stories = fetch(
        "https://hn.algolia.com/api/v1/search_by_date?tags=story,author_whoishiring&hitsPerPage=6"
    )
    if raw_stories:
        try:
            stories = json.loads(raw_stories).get("hits", [])
        except json.JSONDecodeError:
            stories = []
        for s in stories:
            if "who is hiring" not in (s.get("title") or "").lower():
                continue
            sid = str(s.get("objectID", ""))
            if not sid:
                continue
            raw_comments = fetch(
                f"https://hn.algolia.com/api/v1/search_by_date?tags=comment,story_{sid}&hitsPerPage=500"
            )
            if not raw_comments:
                continue
            try:
                comments = json.loads(raw_comments).get("hits", [])
            except json.JSONDecodeError:
                continue
            for h in comments:
                if str(h.get("parent_id")) == sid and h.get("created_at_i", 0) > since:
                    hits_by_id[h["objectID"]] = h

    for q in HN_QUERIES:
        hn_url = (
            "https://hn.algolia.com/api/v1/search_by_date?tags=comment&hitsPerPage=100"
            f"&query={urllib.parse.quote(q)}&numericFilters=created_at_i%3E{since}"
        )
        raw = fetch(hn_url)
        if not raw:
            continue
        try:
            for h in json.loads(raw).get("hits", []):
                if str(h.get("parent_id")) != str(h.get("story_id")):
                    continue
                if "|" not in (h.get("comment_text") or "") and "who is hiring" not in (h.get("story_title") or "").lower():
                    continue
                hits_by_id.setdefault(h["objectID"], h)
        except json.JSONDecodeError:
            continue

    return {"hits": list(hits_by_id.values())}


def score(rec):
    text = f"{rec['headline']} {rec['signals']}"
    s, sig = 0, []
    if rec["type"] == "funding":
        s += 3; sig.append("funded")
    if STRONG_ROLE_RX.search(text):
        s += 3; sig.append("role fit")
    if rec["type"] == "hiring" and GEO_RX.search(text):
        s += 2; sig.append("remote/global")
    if ENTRY_RX.search(text):
        s += 2; sig.append("entry-level")
    if rec["type"] == "hiring" and FUNDED_RX.search(text):
        s += 2; sig.append("funded/YC")
    if PAY_RX.search(text):
        s += 1; sig.append("pay listed")
    if rec["email"]:
        s += 1; sig.append("email in post")
    rec["score"] = s
    rec["signals"] = ", ".join(sig)
    return rec


def rank(records):
    seen, out = set(), []
    for r in records:
        key = re.sub(r"[^a-z0-9]", "", r["company"].lower())
        if not key or key in seen:
            continue
        seen.add(key)
        r = score(r)
        if r["score"] >= MIN_SCORE:
            out.append(r)
    out.sort(key=lambda r: r["score"], reverse=True)
    return out


def existing_links(path):
    if not os.path.exists(path):
        return set()
    with open(path, newline="", encoding="utf-8") as f:
        return {row.get("link", "") for row in csv.DictReader(f)}


def append_csv(path, rows):
    new_file = not os.path.exists(path)
    with open(path, "a", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=COLUMNS, extrasaction="ignore")
        if new_file:
            w.writeheader()
        w.writerows(rows)


def push_to_sheets(rows):
    sheet_id = os.environ.get("GOOGLE_SHEET_ID")
    creds = os.environ.get("GOOGLE_CREDENTIALS_JSON")
    if not (sheet_id and creds and rows):
        return
    try:
        import gspread
        ws = gspread.service_account_from_dict(json.loads(creds)).open_by_key(sheet_id).sheet1
        if not ws.get_all_values():
            ws.append_row(COLUMNS)
        ws.append_rows([[r.get(c, "") for c in COLUMNS] for r in rows],
                       value_input_option="RAW")
        print(f"Added {len(rows)} rows to Google Sheet")
    except Exception as e:
        print(f"WARNING: Google Sheets step failed: {e}", file=sys.stderr)


def main():
    since = int(datetime.now(timezone.utc).timestamp()) - LOOKBACK_DAYS * 86400
    funding = parse_funding(fetch(FUNDING_FEED))
    hiring = parse_hiring(fetch_hn_hits(since))
    ranked = rank(funding + hiring)

    known = existing_links(CSV_PATH)
    today = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    fresh = [dict(r, found_on=today) for r in ranked if r["link"] not in known]
    if fresh:
        append_csv(CSV_PATH, fresh)
        push_to_sheets(fresh)
    print(f"Funding items: {len(funding)} | hiring items: {len(hiring)} | "
          f"matches: {len(ranked)} | new: {len(fresh)}")


if __name__ == "__main__":
    main()
