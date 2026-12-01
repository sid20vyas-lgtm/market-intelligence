# Indian Market Intelligence Dashboard — starter kit

## What this is
A static HTML dashboard plus a scheduled Python data job. The browser displays `market-data.json`; GitHub Actions refreshes that JSON on weekdays at 08:00 IST (02:30 UTC). The dashboard also includes a Top 5 Intraday Watchlist section. You can also trigger the workflow manually.

## Important scope limitation
This is a working starter, not a complete institutional-grade market terminal. The included `universe.csv` has only 10 sample NSE stocks so the pipeline can be tested. Replace it with a properly maintained NSE symbol/company universe (for example, Nifty 500 constituents) before treating the scanner as broad-market coverage. The 5%, 10%, and 15% momentum buckets require each stock to gain at least that threshold on BOTH of the latest two completed sessions. The two-day cumulative list is separate.

## Free setup using GitHub
1. Create a free GitHub account (if needed) and create a **public** repository, e.g. `market-intelligence`.
2. Upload all files and folders from this kit, preserving `.github/workflows/daily-update.yml`.
3. Open repository **Settings → Pages**. Choose **Deploy from a branch**, branch `main`, folder `/ (root)`, then Save.
4. Open **Actions** → **Daily market dashboard update** → **Run workflow**. This creates the first data file.
5. Wait for the workflow to finish, then open your Pages URL: `https://YOUR-USERNAME.github.io/market-intelligence/`.
6. Check that the dashboard shows a recent update timestamp. Scheduled GitHub jobs can be delayed; 08:00 is the target, not a guaranteed exact execution time.

## Run locally
Install Python 3.11+, then:
```bash
pip install -r requirements.txt
python market_data.py
```
Open `index.html` through a local web server (recommended):
```bash
python -m http.server 8000
```
Then visit `http://localhost:8000`.

## Expand to Nifty 500
Replace `universe.csv` with a current, verified list of NSE symbols and company names. Use official exchange constituent files where permitted. Validate symbol suffixes and delisted/suspended securities. Do not assume the sample 10-stock universe represents the entire market.

## Data sources and caveats
- Google News RSS search results: headline discovery, not a complete or authoritative news archive.
- Yahoo Finance through yfinance: convenient daily historical prices, but unofficial, may be delayed, rate-limited, incomplete, adjusted, or subject to terms/availability changes.
- NSE/BSE official disclosures should be added as a separate primary-source ingestion layer before production use. Do not scrape exchange sites in ways that violate their terms or technical controls.
- Headline keyword scoring is intentionally simple and will make errors, miss context, and may misclassify sarcasm or nuanced results. It is not an AI model and it does not estimate probability of returns.
- Global impact section currently shows headline leads and generic context prompts; it does not yet calculate a validated company-level exposure model.
- The event calendar is empty until a reliable calendar feed is integrated. The intraday watchlist is only a pre-market candidate filter (positive mapped headline + positive latest completed daily return); it cannot calculate live opening-range, VWAP or intraday volume before the market opens. Confirm those live conditions manually and skip trades without confirmation.
- Never trade solely on this dashboard. Verify announcements, price data, liquidity, corporate actions, circuits, and risk independently.

## Recommended next engineering steps
1. Replace sample universe with validated Nifty 500 constituents.
2. Add official NSE/BSE corporate filings and reliable result-calendar feeds.
3. Add a robust company/entity matcher rather than symbol keyword matching.
4. Add event taxonomy, source credibility, duplicate detection and human review.
5. Backtest sentiment and momentum filters against point-in-time data; include survivorship bias and transaction costs.
