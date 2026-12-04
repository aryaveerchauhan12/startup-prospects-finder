# Startup Prospect Finder

Free, zero-API-key automation & Web UI that finds **recently funded startups** and **hidden/direct startup jobs** (AshbyHQ, Greenhouse, Hacker News, Remotive, RemoteOK) and presents them with clear startup names, who to contact, emails, and 1-click LinkedIn founder search links.

## 3 Ways Anyone Can Use This

### 1. Click-to-Start Local Web UI (Recommended for Custom Searches)
Run locally with zero extra setup:
```bash
python server.py
```
Opens `http://localhost:8765` in your browser. Type your own **Roles**, **Industry Topics**, and **Locations**, then click **▶ Start Finding Leads** to search live and view presentable startup cards with contacts, LinkedIn founder search buttons, and 1-click cold outreach templates.

### 2. Free Daily GitHub Automation + Web Dashboard
1. **Fork this repo**.
2. *(Optional)* Edit [`config.json`](config.json) right on GitHub to set your `roles`, `topics`, `locations`, and `sources.ashby` / `sources.greenhouse` company slugs.
3. Open **Actions** → enable workflows → click **Find prospects** → **Run workflow**.
4. View results in [`prospects.csv`](prospects.csv) or enable **GitHub Pages** (`Settings → Pages → Deploy from branch main /docs`) to get a live searchable web dashboard!

### 3. n8n Automation
Import [`n8n_workflow.json`](n8n_workflow.json) into n8n to automatically pull and parse the daily updated `prospects.csv` into Slack, Notion, Airtable, or Gmail.

## Optional: Agent Reach Enrichment
If you have [Agent Reach](https://github.com/Panniantong/agent-reach) installed locally (`agent-reach`), `server.py` automatically runs `prospect_finder.py --enrich` to look up missing startup websites and contact emails.

## Optional: Sync to Google Sheets
1. Create a Google Cloud service account with **Google Sheets API** enabled and download its JSON key.
2. Share your Google Sheet with the service account email as **Editor**.
3. Add `GOOGLE_SHEET_ID` and `GOOGLE_CREDENTIALS_JSON` under **Settings → Secrets and variables → Actions**.
