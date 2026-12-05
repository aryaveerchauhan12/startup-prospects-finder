# Contributing to Startup Prospect Finder

Contributions are welcome! This project is built to help job seekers, freelancers, agencies, and GTM teams discover high-signal startup opportunities for free.

## Easy Ways to Contribute
1. **Add More Funded Startups** in `config.json`:
   - Add verified **AshbyHQ** board slugs under `sources.ashby` (test `https://api.ashbyhq.com/posting-api/job-board/<slug>`).
   - Add verified **Greenhouse** board slugs under `sources.greenhouse` (test `https://boards-api.greenhouse.io/v1/boards/<slug>/jobs`).
2. **Add More Startup Funding RSS Feeds** under `sources.funding_feeds` in `config.json`.
3. **Improve Contact / Founder Extraction** in `api/run.js` and `prospect_finder.py`.

## Submitting a Pull Request
1. Fork the repository and create a new branch (`git checkout -b add-more-startups`).
2. Make your changes and test locally (`python server.py` or `python prospect_finder.py`).
3. Open a Pull Request describing what you added.
