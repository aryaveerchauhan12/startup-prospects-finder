# Startup Prospect Finder

Runs every day on GitHub Actions (free) and saves new leads to `prospects.csv`.
It looks for (1) startups that just announced funding and (2) remote hiring posts
for growth / partnerships / operations / community / creator roles that are open
worldwide or to India. Higher score = stronger lead (3+ is saved).

## Setup (about 5 minutes, no cost)
1. Create a new GitHub repo and upload these files, keeping the folder structure:
   `prospect_finder.py`, `requirements.txt`, `README.md`, `.github/workflows/prospects.yml`
2. Go to the repo's **Actions** tab, enable workflows if asked, choose
   **Find prospects**, and click **Run workflow** to test.
3. After it finishes, open `prospects.csv` in the repo. New rows are added daily.
   Open the CSV on GitHub or download it into Excel/Google Sheets.

It runs automatically at 08:00 IST each day. GitHub may pause scheduled runs on
a repo with no activity for a long time, so if it stops, re-enable it in Actions.

## Optional: also write to a Google Sheet
1. In Google Cloud, create a service account and download its JSON key
   (the Google Sheets API must be enabled for the project).
2. Share your Google Sheet with the service account's email, as an Editor.
3. In the repo go to Settings > Secrets and variables > Actions and add:
   - `GOOGLE_SHEET_ID`: the long ID in the sheet's URL
   - `GOOGLE_CREDENTIALS_JSON`: the full contents of the JSON key
If these are missing, the script just writes the CSV.

## Tuning
Edit the keyword lists at the top of `prospect_finder.py` (role, region, entry-level,
pay). Environment variables: `MIN_SCORE` (default 3), `LOOKBACK_DAYS` (default 30).

## Notes
- Funding leads have no contact details. Find the founder on LinkedIn and verify an
  email before you write.
- Hacker News "Who is hiring" skews technical, so growth roles are fewer there.
- If the TechCrunch feed URL changes, update `FUNDING_FEED`.
