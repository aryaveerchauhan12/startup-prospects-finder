# Startup Prospect Finder

An open-source, zero-API-key tool that helps **job seekers**, **freelancers & agencies**, and **GTM teams** discover recently funded startups and hidden startup roles (often not promoted on LinkedIn)—complete with decision-maker targets, LinkedIn contact links, and ready-to-send outreach pitches.

[![Deploy with Vercel](https://vercel.com/button)](https://vercel.com/new/clone?repository-url=https://github.com/aryaveerchauhan12/startup-prospects-finder)

**Live Demo:** https://startup-prospects-finder.vercel.app

## Who This Is For
- **Job Seekers & Students**: Find hidden roles & internships directly on startup career portals (AshbyHQ, Greenhouse) and founder posts (Hacker News) before they get flooded on LinkedIn.
- **Freelancers & Agencies**: Spot startups that **just raised funding** this week (fresh budget) and reach out directly to the Founder / CEO / Head of Growth.
- **Founders & GTM Teams**: Run on-demand B2B prospecting and export clean CSVs or sync to n8n / Google Sheets.

## Use It Without Coding
1. Open the **[Live Web App](https://startup-prospects-finder.vercel.app)** (or deploy your own free copy with the **Deploy with Vercel** button above).
2. Choose your goal (**Find Hidden Jobs**, **Pitch Funded Startups**, or **All Signals**).
3. Pick your focus/region and click **Find Leads Now**.
4. Use **LinkedIn Contact**, **Email Now**, or **Copy Pitch** directly from each card, or **Export CSV**.

## Self-Host or Run Locally
```bash
git clone https://github.com/aryaveerchauhan12/startup-prospects-finder.git
cd startup-prospects-finder
python server.py
```
Opens `http://localhost:8765` in your browser. If you have [Agent Reach](https://github.com/Panniantong/agent-reach) installed locally, `server.py` automatically uses it to enrich missing websites and contact emails.

## Optional: GitHub Actions & n8n
- **GitHub Actions**: Run manually anytime under **Actions → Find prospects → Run workflow** to update [`prospects.csv`](prospects.csv) (or add `GOOGLE_SHEET_ID` and `GOOGLE_CREDENTIALS_JSON` secrets to sync to Google Sheets).
- **n8n**: Import [`n8n_workflow.json`](n8n_workflow.json) and click **Execute Workflow**.

## License
MIT — see [LICENSE](LICENSE). Contributions welcome via [CONTRIBUTING.md](CONTRIBUTING.md).
