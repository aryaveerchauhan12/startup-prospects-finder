#!/usr/bin/env python3
"""Finds recently funded startups and remote/hidden hiring posts matching your config.

Free, no-API-key sources:
  - Funding & startup news RSS: TechCrunch Venture, EU-Startups, Inc42 (customizable)
  - Direct startup ATS portals: AshbyHQ & Greenhouse job boards (funded startups)
  - Remote & founder-led boards: Hacker News "Who is hiring", Remotive, RemoteOK
  - Optional local enrichment via Agent Reach (web/github/linkedin) when enabled

Customize filters and sources in config.json (or via GitHub Actions / Web UI).
"""
import argparse
import concurrent.futures
import csv
import html
import json
import os
import re
import shutil
import subprocess
import sys
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime, timezone

CONFIG_PATH = os.environ.get("CONFIG_PATH", "config.json")
CSV_PATH = os.environ.get("CSV_PATH", "prospects.csv")

DEFAULT_CONFIG = {
    "roles": [
        "growth", "partnership", "business development", "bizdev",
        "founder's office", "operations", "community", "outbound",
        "gtm", "go-to-market", "sales development", "creator", "ugc", "intern",
    ],
    "strong_roles": [
        "growth", "partnership", "business development", "bizdev",
        "founder's office", "community", "outbound", "gtm",
        "sales development", "creator", "ugc",
    ],
    "locations": ["worldwide", "anywhere", "global", "india"],
    "exclude_locations": [
        "us only", "u.s. only", "us citizens? only",
        "must be authorized to work in the us", "us-based only",
        "us residents only", "amer only", "americas only", "north america only",
    ],
    "seniority": ["intern", "entry", "junior", "new grad", "graduate"],
    "topics": [],
    "min_score": 3,
    "lookback_days": 30,
    "sources": {
        "funding_feeds": [
            {"name": "TechCrunch", "url": "https://techcrunch.com/category/venture/feed/"},
            {"name": "EU-Startups", "url": "https://www.eu-startups.com/feed/"},
            {"name": "Inc42", "url": "https://inc42.com/feed/"},
        ],
        "hn_hiring": True,
        "remotive": True,
        "remoteok": True,
        "arbeitnow": True,
        "ashby": [],
        "greenhouse": [],
    },
}

COMPANY_DOMAINS = {
    "linear": "https://linear.app",
    "ramp": "https://ramp.com",
    "perplexity": "https://perplexity.ai",
    "supabase": "https://supabase.com",
    "posthog": "https://posthog.com",
    "raycast": "https://raycast.com",
    "elevenlabs": "https://elevenlabs.io",
    "langchain": "https://langchain.com",
    "vercel": "https://vercel.com",
    "modal": "https://modal.com",
    "vanta": "https://vanta.com",
    "deel": "https://deel.com",
    "figma": "https://figma.com",
    "stripe": "https://stripe.com",
    "anthropic": "https://anthropic.com",
    "databricks": "https://databricks.com",
    "scaleai": "https://scale.com",
    "airtable": "https://airtable.com",
    "brex": "https://brex.com",
    "coinbase": "https://coinbase.com",
    "replit": "https://replit.com",
    "cohere": "https://cohere.com",
    "notion": "https://notion.so",
    "loom": "https://loom.com",
    "resend": "https://resend.com",
    "render": "https://render.com",
    "harvey": "https://harvey.ai",
    "decagon": "https://decagon.ai",
    "mercor": "https://mercor.com",
    "suno": "https://suno.com",
    "webflow": "https://webflow.com",
    "gusto": "https://gusto.com",
    "discord": "https://discord.com",
    "reddit": "https://redditinc.com",
    "cloudflare": "https://cloudflare.com",
}

FOUNDER_RX = re.compile(
    r"(?:co-?founders?(?:\s+and\s+(?:CEO|CTO|COO))?|CEO|founded by)\s+([A-Z][a-z]+(?:\s+[A-Z][a-z]+){1,2})"
    r"|^([A-Z][a-z]+\s+[A-Z][a-z]+)(?:'s|’s)\s+(?:new|startup|ai|fintech|company)",
    re.M,
)

COLUMNS = [
    "score", "type", "source", "company", "headline",
    "contact_target", "email", "website", "linkedin_search",
    "link", "date", "signals", "found_on",
]

FUNDED_RX = re.compile(r"(seed|series [a-d]|raised|funded|y combinator|\byc\b)", re.I)
PAY_RX = re.compile(r"(\$\s?\d|\u20b9|usd|eur|salary)", re.I)
EMAIL_RX = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")
URL_RX = re.compile(r"https?://[^\s<>\"')]+", re.I)
SEEKER_RX = re.compile(
    r"(^\s*location:\s*.*\bremote:\s*yes\b|\bseeking\s+(contract\s+)?work\b|\bwilling to relocate\b)",
    re.I,
)
FUNDING_TITLE_RX = re.compile(
    r"\b(raises?|raised|secures?|lands?|closes?|bags|nabs|snags|seed round|series [a-d]|pre-seed)\b",
    re.I,
)
MONEY_OR_ROUND_RX = re.compile(
    r"(\$\s?\d|€\s?\d|£\s?\d|₹\s?\d|\b(?:seed|series [a-d]|pre-seed|funding|valuation|y combinator)\b)",
    re.I,
)
NON_FUNDING_RX = re.compile(
    r"\b(?:raises?\s+(?:[\w'\u2019-]+\s+){0,3}(?:prices?|concerns?|taxes?|tariffs?|awareness|questions?|alarms?|rates?|wages?)|"
    r"\$0\s+raised|show\s+hn|ask\s+hn|in\s+talks\s+to\s+raise|looks\s+to\s+raise|plans\s+to\s+raise|aims\s+to\s+raise|seeks\s+to\s+raise|ipo\b|\blisting\b)\b",
    re.I,
)
VC_FUND_RX = re.compile(
    r"\b(?:(?:new|debut|second|third|fourth|venture|seed|growth)\s+funds?|across\s+\w+\s+funds?|"
    r"to\s+(?:back|fund|invest\s+in)\s+(?:early-stage|late-stage|europe|india|ai|climate)?(?:'s|’s)?\s*(?:next\s+)?(?:startups?|moonshots?)|"
    r"for\s+late-stage\s+startups|startups?\s+raised\s+about)\b|"
    r"\b(?:ventures?|capital|partners|t\.\s*rowe\s+price)\s+(?:files?\s+to\s+)?(?:raises?|closes?)\b",
    re.I,
)
COMPANY_SPLIT_RX = re.compile(
    r"^(.+?)\s+(?:announces?|files\s+to\s+raise|raises|raised|secures|lands|closes|bags|nabs|gets|snags|eyes)\b",
    re.I,
)
BACK_SPLIT_RX = re.compile(r"\bback\s+([A-Z][A-Za-z0-9.-]+(?:\s+[A-Z][A-Za-z0-9.-]+)?)\s+in\b")
COMPANY_PREFIX_RX = re.compile(
    r"^(?:.*\b(?:startup|maker|chipmaker|platform|crm|company|firm|app|backer|studio|rollup)\s+|.*?:)",
    re.I,
)


def _csv_env(name):
    val = os.environ.get(name, "").strip()
    return [x.strip() for x in val.split(",") if x.strip()] if val else None


def load_config():
    """Load config.json merged with defaults and optional environment overrides."""
    cfg = json.loads(json.dumps(DEFAULT_CONFIG))
    if os.path.exists(CONFIG_PATH):
        with open(CONFIG_PATH, encoding="utf-8") as f:
            user_cfg = json.load(f)
        for k, v in user_cfg.items():
            if k == "sources" and isinstance(v, dict):
                cfg["sources"].update(v)
            else:
                cfg[k] = v

    for env_key, cfg_key in (("ROLES", "roles"), ("TOPICS", "topics"), ("LOCATIONS", "locations")):
        override = _csv_env(env_key)
        if override is not None:
            cfg[cfg_key] = override
            if env_key == "ROLES":
                cfg["strong_roles"] = override

    if os.environ.get("MIN_SCORE"):
        cfg["min_score"] = int(os.environ["MIN_SCORE"])
    if os.environ.get("LOOKBACK_DAYS"):
        cfg["lookback_days"] = int(os.environ["LOOKBACK_DAYS"])
    return cfg


def compile_keywords(words, exact_short=True):
    """Compile a list of keywords/patterns into a single case-insensitive regex."""
    parts = []
    for w in words or []:
        w = w.strip()
        if not w:
            continue
        if w.lower() == "intern" and exact_short:
            parts.append(r"\bintern(ship)?s?\b")
        elif w.lower() == "founder's office":
            parts.append(r"founder'?s office")
        elif any(ch in w for ch in "?.*+[]()|\\"):
            parts.append(w)
        else:
            parts.append(re.escape(w))
    if not parts:
        return re.compile(r"(?!)")
    return re.compile("(" + "|".join(parts) + ")", re.I)


def fetch(url):
    req = urllib.request.Request(url, headers={"User-Agent": "prospect-finder/2.0"})
    timeout_s = 4 if os.environ.get("VERCEL") else 8
    try:
        with urllib.request.urlopen(req, timeout=timeout_s) as r:
            return r.read().decode("utf-8", errors="replace")
    except Exception as e:
        print(f"WARNING: could not fetch {url}: {e}", file=sys.stderr)
        return None


def fetch_json(url):
    raw = fetch(url)
    if not raw:
        return None
    try:
        return json.loads(raw)
    except json.JSONDecodeError as e:
        print(f"WARNING: bad JSON from {url}: {e}", file=sys.stderr)
        return None


def clean(text):
    text = re.sub(r"<[^>]+>", " ", text or "")
    return re.sub(r"\s+", " ", html.unescape(text)).strip()


def clean_company_name(raw_name):
    """Strip descriptive prefixes like 'AI rollup startup ' to get a clear startup name."""
    name = clean(raw_name)
    name = COMPANY_PREFIX_RX.sub("", name).strip(" :-–—")
    name = re.sub(r"^(?:the|a|an)\s+", "", name, flags=re.I).strip()
    return name or clean(raw_name)


def linkedin_people_url(company, role_hint="Founder OR CEO OR Growth"):
    q = f"{company} {role_hint}".strip()
    return "https://www.linkedin.com/search/results/people/?keywords=" + urllib.parse.quote(q)


def extract_website(text, fallback=""):
    for u in URL_RX.findall(text or ""):
        if not any(bad in u.lower() for bad in ("news.ycombinator.com", "linkedin.com", "twitter.com", "x.com")):
            return u.rstrip(".,;)")
    return fallback


def extract_founder(text):
    m = FOUNDER_RX.search(text or "")
    if not m:
        return ""
    return (m.group(1) or m.group(2) or "").strip()


def role_contact_target(title, company):
    t = (title or "").lower()
    if any(k in t for k in ("growth", "gtm", "partnership", "business development", "sales", "marketing", "community", "creator")):
        return f"Head of Growth / VP Partnerships at {company}", "Head of Growth OR VP Partnerships"
    if any(k in t for k in ("engineer", "developer", "ai", "ml", "data", "infra", "backend", "frontend", "fullstack")):
        return f"VP Engineering / Tech Recruiter at {company}", "VP Engineering OR Technical Recruiter"
    if any(k in t for k in ("product", "design", "ux", "ui")):
        return f"Head of Product / Design Lead at {company}", "Head of Product OR Design"
    if any(k in t for k in ("operations", "ops", "chief of staff", "founder")):
        return f"Founder / COO / Chief of Staff at {company}", "Founder OR Chief of Staff OR COO"
    return f"Hiring Manager / Recruiter at {company}", "Hiring Manager OR Recruiter"


def parse_funding(xml_text, source_name, topic_rx=None):
    """Parse an RSS feed for startup funding announcements (filtered by topics if set)."""
    out = []
    if not xml_text:
        return out
    try:
        root = ET.fromstring(xml_text)
    except ET.ParseError as e:
        print(f"WARNING: bad RSS from {source_name}: {e}", file=sys.stderr)
        return out
    for item in root.iter("item"):
        title = clean(item.findtext("title"))
        desc = clean(item.findtext("description"))
        if not FUNDING_TITLE_RX.search(title) or not MONEY_OR_ROUND_RX.search(title) or NON_FUNDING_RX.search(title) or VC_FUND_RX.search(title):
            continue
        if topic_rx and not topic_rx.search(f"{title} {desc}"):
            continue
        bm = BACK_SPLIT_RX.search(title)
        m = COMPANY_SPLIT_RX.match(title)
        raw_comp = bm.group(1) if bm else (m.group(1).strip() if m else " ".join(title.split()[:3]))
        company = clean_company_name(raw_comp)
        email_m = EMAIL_RX.search(desc)
        founder = extract_founder(f"{title}. {desc}")
        contact_target = f"{founder} (Founder/CEO)" if founder else f"Founder / CEO at {company}"
        li_hint = founder if founder else "Founder OR CEO"
        out.append({
            "type": "funding",
            "source": source_name,
            "company": company,
            "headline": title,
            "contact_target": contact_target,
            "email": email_m.group(0) if email_m else "",
            "website": "",
            "linkedin_search": linkedin_people_url(company, li_hint),
            "link": (item.findtext("link") or "").strip(),
            "date": (item.findtext("pubDate") or "").strip(),
            "signals": "recent funding",
            "ats_funded": False,
        })
    return out


def fetch_hn_hits(since):
    """Fetch recent HN 'Who is hiring?' comments and remote-hiring matches in parallel."""
    hits_by_id = {}
    stories = fetch_json(
        "https://hn.algolia.com/api/v1/search_by_date?tags=story,author_whoishiring&hitsPerPage=4"
    ) or {}
    urls = []
    for s in stories.get("hits", []):
        if "who is hiring" in (s.get("title") or "").lower():
            sid = str(s.get("objectID", ""))
            if sid:
                urls.append(("story", sid, f"https://hn.algolia.com/api/v1/search_by_date?tags=comment,story_{sid}&hitsPerPage=500"))
    for q in ("remote worldwide", "remote anywhere"):
        urls.append(("query", "", f"https://hn.algolia.com/api/v1/search_by_date?tags=comment&hitsPerPage=100&query={urllib.parse.quote(q)}&numericFilters=created_at_i%3E{since}"))

    pool = concurrent.futures.ThreadPoolExecutor(max_workers=len(urls) or 1)
    try:
        futs = [(kind, sid, pool.submit(fetch_json, u)) for kind, sid, u in urls]
        done, _ = concurrent.futures.wait([f for _, _, f in futs], timeout=4.0)
        for kind, sid, fut in futs:
            if fut not in done:
                continue
            data = fut.result() or {}
            for h in data.get("hits", []):
                if kind == "story":
                    if str(h.get("parent_id")) == sid and h.get("created_at_i", 0) > since:
                        hits_by_id[h["objectID"]] = h
                else:
                    if str(h.get("parent_id")) == str(h.get("story_id")) and (
                        "|" in (h.get("comment_text") or "") or "who is hiring" in (h.get("story_title") or "").lower()
                    ):
                        hits_by_id.setdefault(h["objectID"], h)
    finally:
        pool.shutdown(wait=False, cancel_futures=True)
    return list(hits_by_id.values())


def parse_hn_hiring(hits, role_rx, geo_rx, bad_geo_rx, topic_rx=None):
    out = []
    for h in hits:
        if "who wants to be hired" in (h.get("story_title") or "").lower():
            continue
        text = clean(h.get("comment_text"))
        if not text or SEEKER_RX.search(text):
            continue
        if not role_rx.search(text) or not geo_rx.search(text) or bad_geo_rx.search(text):
            continue
        if topic_rx and not topic_rx.search(text):
            continue
        m = EMAIL_RX.search(text)
        company = clean_company_name(text.split("|")[0][:60])
        author = (h.get("author") or "").strip()
        target = f"HN Poster: @{author} (Founder/Team)" if author else f"Founder / Hiring Manager at {company}"
        out.append({
            "type": "hiring",
            "source": "hn",
            "company": company,
            "headline": text[:280],
            "contact_target": target,
            "email": m.group(0) if m else "",
            "website": extract_website(text),
            "linkedin_search": linkedin_people_url(company, "Founder OR Hiring"),
            "link": "https://news.ycombinator.com/item?id=" + str(h.get("objectID", "")),
            "date": h.get("created_at", ""),
            "signals": "hiring post",
            "ats_funded": False,
        })
    return out


def location_ok(loc_text, is_remote, geo_rx, bad_geo_rx):
    """Allow jobs matching configured locations (or unrestricted 'Remote'), excluding bad_geo."""
    if bad_geo_rx.search(loc_text):
        return False
    if geo_rx.search(loc_text):
        return True
    if is_remote and loc_text.strip().lower() in ("remote", "anywhere", ""):
        return True
    return False


def fetch_ashby(slugs, role_rx, geo_rx, bad_geo_rx, topic_rx=None):
    out = []
    for slug in slugs:
        data = fetch_json(f"https://api.ashbyhq.com/posting-api/job-board/{urllib.parse.quote(slug)}")
        company = slug.capitalize()
        for j in (data or {}).get("jobs", []):
            title = clean(j.get("title"))
            loc = clean(j.get("location"))
            if not role_rx.search(title):
                continue
            if not location_ok(loc, bool(j.get("isRemote")), geo_rx, bad_geo_rx):
                continue
            desc = clean(j.get("descriptionPlain"))[:600]
            if topic_rx and not topic_rx.search(f"{title} {slug} {desc}"):
                continue
            email_m = EMAIL_RX.search(desc)
            target, li_hint = role_contact_target(title, company)
            out.append({
                "type": "hiring",
                "source": f"ashby:{slug}",
                "company": company,
                "headline": f"{title} | {loc}" if loc else title,
                "contact_target": target,
                "email": email_m.group(0) if email_m else "",
                "website": COMPANY_DOMAINS.get(slug.lower(), f"https://jobs.ashbyhq.com/{slug}"),
                "linkedin_search": linkedin_people_url(company, li_hint),
                "link": (j.get("jobUrl") or "").strip(),
                "date": (j.get("publishedAt") or "")[:10],
                "signals": "ashby ats",
                "ats_funded": True,
            })
    return out


def fetch_greenhouse(slugs, role_rx, geo_rx, bad_geo_rx, topic_rx=None):
    out = []
    for slug in slugs:
        data = fetch_json(f"https://boards-api.greenhouse.io/v1/boards/{urllib.parse.quote(slug)}/jobs")
        for j in (data or {}).get("jobs", []):
            title = clean(j.get("title"))
            loc = clean((j.get("location") or {}).get("name"))
            if not role_rx.search(title):
                continue
            if not location_ok(loc, False, geo_rx, bad_geo_rx):
                continue
            if topic_rx and not topic_rx.search(f"{title} {slug}"):
                continue
            company = clean(j.get("company_name")) or slug.capitalize()
            target, li_hint = role_contact_target(title, company)
            out.append({
                "type": "hiring",
                "source": f"greenhouse:{slug}",
                "company": company,
                "headline": f"{title} | {loc}" if loc else title,
                "contact_target": target,
                "email": "",
                "website": COMPANY_DOMAINS.get(slug.lower(), f"https://boards.greenhouse.io/{slug}"),
                "linkedin_search": linkedin_people_url(company, li_hint),
                "link": (j.get("absolute_url") or "").strip(),
                "date": (j.get("updated_at") or "")[:10],
                "signals": "greenhouse ats",
                "ats_funded": True,
            })
    return out


def fetch_remotive(role_rx, geo_rx, bad_geo_rx, topic_rx=None):
    out = []
    data = fetch_json("https://remotive.com/api/remote-jobs?limit=200") or {}
    for j in data.get("jobs", []):
        title = clean(j.get("title"))
        loc = clean(j.get("candidate_required_location"))
        if not role_rx.search(title):
            continue
        if not location_ok(loc, True, geo_rx, bad_geo_rx):
            continue
        if topic_rx and not topic_rx.search(f"{title} {j.get('category', '')}"):
            continue
        company = clean(j.get("company_name"))
        salary = clean(j.get("salary"))
        out.append({
            "type": "hiring",
            "source": "remotive",
            "company": company,
            "headline": f"{title} | {loc}" + (f" | {salary}" if salary else ""),
            "contact_target": "Hiring Manager / People Ops",
            "email": "",
            "website": "",
            "linkedin_search": linkedin_people_url(company, "Founder OR Recruiter"),
            "link": (j.get("url") or "").strip(),
            "date": (j.get("publication_date") or "")[:10],
            "signals": "remotive",
            "ats_funded": False,
        })
    return out


def fetch_remoteok(role_rx, geo_rx, bad_geo_rx, topic_rx=None):
    out = []
    data = fetch_json("https://remoteok.com/api")
    if not isinstance(data, list):
        return out
    for j in data[1:]:
        if not isinstance(j, dict):
            continue
        title = clean(j.get("position"))
        loc = clean(j.get("location"))
        if not title or not role_rx.search(title):
            continue
        if not location_ok(loc, True, geo_rx, bad_geo_rx):
            continue
        tags = " ".join(j.get("tags") or [])
        if topic_rx and not topic_rx.search(f"{title} {tags}"):
            continue
        company = clean(j.get("company"))
        out.append({
            "type": "hiring",
            "source": "remoteok",
            "company": company,
            "headline": f"{title} | {loc or 'Remote'}",
            "contact_target": "Founder / Hiring Manager",
            "email": "",
            "website": "",
            "linkedin_search": linkedin_people_url(company, "Founder OR Recruiter"),
            "link": (j.get("url") or "").strip(),
            "date": (j.get("date") or "")[:10],
            "signals": "remoteok",
            "ats_funded": False,
        })
    return out


def fetch_arbeitnow(role_rx, geo_rx, bad_geo_rx, topic_rx=None):
    out = []
    data = fetch_json("https://www.arbeitnow.com/api/job-board-api") or {}
    for j in data.get("data", []):
        title = clean(j.get("title"))
        loc = clean(j.get("location"))
        is_remote = bool(j.get("remote"))
        if not title or not role_rx.search(title):
            continue
        if not location_ok("Remote" if is_remote and not loc else loc, is_remote, geo_rx, bad_geo_rx):
            continue
        tags = " ".join(j.get("tags") or [])
        if topic_rx and not topic_rx.search(f"{title} {tags}"):
            continue
        company = clean(j.get("company_name"))
        target, li_hint = role_contact_target(title, company)
        out.append({
            "type": "hiring",
            "source": "arbeitnow",
            "company": company,
            "headline": f"{title} | {loc or 'Remote'}" + (" (Remote)" if is_remote and "remote" not in loc.lower() else ""),
            "contact_target": target,
            "email": "",
            "website": "",
            "linkedin_search": linkedin_people_url(company, li_hint),
            "link": (j.get("url") or "").strip(),
            "date": "",
            "signals": "arbeitnow",
            "ats_funded": False,
        })
    return out


def find_agent_reach_bin():
    exe = shutil.which("agent-reach")
    if exe:
        return exe
    candidate = os.path.expanduser(r"~\.local\bin\agent-reach.exe")
    return candidate if os.path.exists(candidate) else None


def enrich_with_agent_reach(rows, limit=8):
    """Optionally enrich top leads missing email/website using local Agent Reach web search."""
    ar_bin = find_agent_reach_bin()
    if not ar_bin:
        return
    enriched = 0
    for r in rows:
        if enriched >= limit:
            break
        if r.get("email") and r.get("website"):
            continue
        query = f"{r['company']} official website founder contact"
        try:
            proc = subprocess.run(
                [ar_bin, "web", "search", query],
                capture_output=True, text=True, timeout=15,
            )
            if proc.returncode != 0 or not proc.stdout:
                continue
            if not r.get("email"):
                em = EMAIL_RX.search(proc.stdout)
                if em:
                    r["email"] = em.group(0)
            if not r.get("website"):
                site = extract_website(proc.stdout)
                if site:
                    r["website"] = site
            enriched += 1
        except Exception:
            continue


def score(rec, strong_role_rx, geo_rx, entry_rx, topic_rx=None):
    text = f"{rec['headline']} {rec['signals']} {rec['company']}"
    s, sig = 0, []
    if rec["type"] == "funding":
        s += 3
        sig.append("funded")
    if strong_role_rx.search(text):
        s += 3
        sig.append("role fit")
    if topic_rx and topic_rx.search(text):
        s += 3
        sig.append("topic match")
    if rec["type"] == "hiring" and (geo_rx.search(text) or rec.get("ats_funded")):
        s += 2
        sig.append("remote/global")
    if entry_rx.search(text):
        s += 2
        sig.append("entry-level")
    if rec["type"] == "hiring" and (rec.get("ats_funded") or FUNDED_RX.search(text)):
        s += 2
        sig.append("funded/YC")
    if PAY_RX.search(text):
        s += 1
        sig.append("pay listed")
    if rec["email"]:
        s += 1
        sig.append("email in post")
    rec["score"] = s
    rec["signals"] = ", ".join(sig)
    return rec


STOP_WORDS = {
    "startup", "startups", "raises", "raised", "seed", "series", "round",
    "funding", "million", "billion", "company", "platform", "ventures",
    "capital", "with", "from", "that", "this", "for", "and", "the", "new",
    "build", "make", "labs",
}
AMOUNT_RX = re.compile(r"(?:\$|€|£|₹)\s?\d+(?:\.\d+)?\s?[mbk]", re.I)


def _is_dup_funding(r, comp_key, seen_funding):
    words = {
        w for w in re.sub(r"[^a-z0-9\s]", " ", f"{r['company']} {r['headline']}".lower()).split()
        if len(w) >= 4 and w not in STOP_WORDS
    }
    amt_m = AMOUNT_RX.search(r["headline"])
    amt = amt_m.group(0).lower().replace(" ", "") if amt_m else ""
    for prev_ck, prev_words, prev_amt in seen_funding:
        if prev_ck == comp_key or (len(prev_ck) >= 5 and prev_ck in comp_key) or (len(comp_key) >= 5 and comp_key in prev_ck):
            return True
        overlap = len(words & prev_words)
        if overlap >= 2 or (amt and amt == prev_amt and overlap >= 1):
            return True
    seen_funding.append((comp_key, words, amt))
    return False


def rank(records, cfg, strong_role_rx, geo_rx, entry_rx, topic_rx=None):
    seen, seen_funding, out = set(), [], []
    min_score = cfg["min_score"]
    for r in records:
        comp_clean = re.sub(r"\b(?:\d+(?:\.\d+)?[mbk]|seed|series\s*[a-d]|round|funding)\b", "", r["company"].lower())
        comp_key = re.sub(r"[^a-z0-9]", "", comp_clean)
        if not comp_key:
            continue
        if r["type"] == "funding":
            if _is_dup_funding(r, comp_key, seen_funding):
                continue
        else:
            role_key = re.sub(r"[^a-z0-9]", "", r["headline"][:40].lower())
            key = ("hiring", comp_key, role_key)
            if key in seen:
                continue
            seen.add(key)
        r = score(r, strong_role_rx, geo_rx, entry_rx, topic_rx)
        if r["score"] >= min_score:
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
        ws.append_rows(
            [[r.get(c, "") for c in COLUMNS] for r in rows],
            value_input_option="RAW",
        )
        print(f"Added {len(rows)} rows to Google Sheet")
    except Exception as e:
        print(f"WARNING: Google Sheets step failed: {e}", file=sys.stderr)


def search_prospects(cfg=None, enrich=False):
    """Run all configured sources in parallel and return (ranked_rows, stats_dict)."""
    cfg = cfg or load_config()
    role_rx = compile_keywords(cfg["roles"])
    strong_role_rx = compile_keywords(cfg["strong_roles"])
    geo_rx = compile_keywords(cfg["locations"], exact_short=False)
    bad_geo_rx = compile_keywords(cfg["exclude_locations"], exact_short=False)
    entry_rx = compile_keywords(cfg["seniority"])
    topic_rx = compile_keywords(cfg["topics"], exact_short=False) if cfg.get("topics") else None

    since = int(datetime.now(timezone.utc).timestamp()) - cfg["lookback_days"] * 86400
    sources = cfg["sources"]

    funding, hiring = [], []
    tasks = []
    pool = concurrent.futures.ThreadPoolExecutor(max_workers=24)
    try:
        for feed in sources.get("funding_feeds", []):
            tasks.append(("funding", pool.submit(lambda f=feed: parse_funding(fetch(f["url"]), f["name"], topic_rx))))
        if sources.get("hn_hiring"):
            tasks.append(("hiring", pool.submit(lambda: parse_hn_hiring(fetch_hn_hits(since), role_rx, geo_rx, bad_geo_rx, None))))
        for slug in sources.get("ashby", []):
            tasks.append(("hiring", pool.submit(lambda s=slug: fetch_ashby([s], role_rx, geo_rx, bad_geo_rx, None))))
        for slug in sources.get("greenhouse", []):
            tasks.append(("hiring", pool.submit(lambda s=slug: fetch_greenhouse([s], role_rx, geo_rx, bad_geo_rx, None))))
        if sources.get("remotive"):
            tasks.append(("hiring", pool.submit(lambda: fetch_remotive(role_rx, geo_rx, bad_geo_rx, None))))
        if sources.get("remoteok"):
            tasks.append(("hiring", pool.submit(lambda: fetch_remoteok(role_rx, geo_rx, bad_geo_rx, None))))
        if sources.get("arbeitnow"):
            tasks.append(("hiring", pool.submit(lambda: fetch_arbeitnow(role_rx, geo_rx, bad_geo_rx, None))))

        wait_budget = 3.8 if os.environ.get("VERCEL") else 5.5
        done, _ = concurrent.futures.wait([f for _, f in tasks], timeout=wait_budget)
        for kind, fut in tasks:
            if fut not in done:
                continue
            try:
                res = fut.result()
                if kind == "funding":
                    funding.extend(res)
                else:
                    hiring.extend(res)
            except Exception as e:
                print(f"WARNING: source task failed: {e}", file=sys.stderr)
    finally:
        pool.shutdown(wait=False, cancel_futures=True)

    ranked = rank(funding + hiring, cfg, strong_role_rx, geo_rx, entry_rx, topic_rx)
    today = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    for r in ranked:
        r["found_on"] = today

    if ranked and enrich:
        enrich_with_agent_reach(ranked)

    return ranked, {"funding": len(funding), "hiring": len(hiring), "matches": len(ranked)}


def main():
    parser = argparse.ArgumentParser(description="Find startup funding & hidden hiring leads.")
    parser.add_argument("--enrich", action="store_true", help="Use local Agent Reach to enrich contacts.")
    args = parser.parse_args()

    cfg = load_config()
    ranked, stats = search_prospects(
        cfg,
        enrich=(args.enrich or os.environ.get("USE_AGENT_REACH") == "1"),
    )
    known = existing_links(CSV_PATH)
    fresh = [r for r in ranked if r["link"] and r["link"] not in known]

    if fresh:
        append_csv(CSV_PATH, fresh)
        push_to_sheets(fresh)

    print(
        f"Funding items: {stats['funding']} | hiring items: {stats['hiring']} | "
        f"matches: {stats['matches']} | new: {len(fresh)}"
    )


if __name__ == "__main__":
    main()
