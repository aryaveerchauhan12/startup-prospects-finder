# Startup Prospect Finder

Free, zero-API-key **on-demand** prospecting automation & Web UI that finds **recently funded startups** and **hidden/direct startup jobs** (AshbyHQ, Greenhouse, Hacker News, Remotive, RemoteOK, Arbeitnow) with decision-maker targets, emails, LinkedIn contact links, and draft outreach pitches.

## 3 Ways Anyone Can Use This (On-Demand)

### 1. Vercel Web Dashboard (Click-to-Run)
Deploy this repo on [Vercel](https://vercel.com/new) (zero configuration needed). Any user can pick a preset or enter their own **Roles**, **Startup Focus**, and **Regions**, then click **▶ Run Automation Now** to run the pipeline live.

### 2. Local Web UI (with Agent Reach Enrichment)
```bash
python server.py
```
Opens `http://localhost:8765` in your browser. Runs on demand when you click **▶ Run Automation Now**, using [Agent Reach](https://github.com/Panniantong/agent-reach) (`--enrich`) if installed locally.

### 3. GitHub Actions or n8n (Manual Trigger Only)
- **GitHub Actions**: Open **Actions → Find prospects → Run workflow** whenever you want to update [`prospects.csv`](prospects.csv) (no automatic daily cron runs).
- **n8n**: Import [`n8n_workflow.json`](n8n_workflow.json) and click **Execute Workflow** when you want to pull and parse leads.

## Optional: Sync to Google Sheets
1. Create a Google Cloud service account with **Google Sheets API** enabled and download its JSON key.
2. Share your Google Sheet with the service account email as **Editor**.
3. Add `GOOGLE_SHEET_ID` and `GOOGLE_CREDENTIALS_JSON` under **Settings → Secrets and variables → Actions**.
