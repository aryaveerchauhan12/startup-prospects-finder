# Startup Prospect Finder

Free, zero-API-key automation that runs daily on GitHub Actions and saves high-signal startup leads to [`prospects.csv`](prospects.csv).

## What It Tracks
1. **Funding & Startup News Signals** (customizable by topic/industry):
   - **TechCrunch Venture** (Global/US funding & venture news)
   - **EU-Startups** (European startup funding)
   - **Inc42** (Indian startup funding & ecosystem news)
2. **Hidden & Direct Startup Job Portals** (roles often not promoted on LinkedIn):
   - **AshbyHQ** direct ATS boards (Linear, Ramp, Perplexity, Supabase, PostHog, ElevenLabs, LangChain, Vercel, Modal, Vanta, Deel, Raycast)
   - **Greenhouse** direct ATS boards (Figma, Stripe, Anthropic, Databricks, Scale AI, Airtable, Brex, Coinbase)
   - **Hacker News** `"Ask HN: Who is hiring?"` & remote founder posts
   - **Remotive** & **RemoteOK** remote job feeds

Higher score = stronger lead (`min_score: 3` by default).

## 3-Minute Setup (For Anyone)
1. **Fork this repo** (click **Fork** in the top-right).
2. *(Optional)* Edit [`config.json`](config.json) right on GitHub to set your own:
   - `roles` (e.g. `["product", "ai engineer", "growth", "founder's office"]`)
   - `topics` (e.g. `["ai", "fintech", "saas"]` — leave `[]` for all startups)
   - `locations` (e.g. `["worldwide", "anywhere", "global", "india"]`)
   - `sources.ashby` / `sources.greenhouse` (add or remove company board slugs)
3. Open the **Actions** tab → enable workflows if asked → click **Find prospects** → **Run workflow**.
4. Open [`prospects.csv`](prospects.csv) in your repo—GitHub renders it as a searchable table!

It runs automatically every day at **08:00 IST** (`30 2 * * *` UTC). You can also test custom `roles`, `topics`, or `locations` on demand from **Run workflow**.

## Optional: Sync to Google Sheets
1. In Google Cloud, create a service account with the **Google Sheets API** enabled and download its JSON key.
2. Share your Google Sheet with the service account email as **Editor**.
3. In your repo go to **Settings → Secrets and variables → Actions** and add:
   - `GOOGLE_SHEET_ID`: the ID from your sheet's URL
   - `GOOGLE_CREDENTIALS_JSON`: the full JSON key contents

## Notes
- Funding leads have no contact email—find the founder on LinkedIn and verify an email before reaching out.
- GitHub may pause scheduled workflows on inactive repos after 60 days; re-enable in the **Actions** tab if paused.
