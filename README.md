# Breakout Watch, version 3.2.0

A free stock study site. Real prices only. It scans every common stock listed on a US exchange,
scores each one for breakout readiness, draws charts, explains every line, and reads several
finance sites' public headlines for stock recommendations.

## Update steps (you already host this on GitHub Pages from /docs)

1. Open your project on GitHub. Choose **Add file > Upload files**.
2. Open the unzipped folder on your computer. Select the **files inside it** (not the folder itself)
   and drag them in. Do **not** upload a `docs` folder.
   Files: `breakout_watch.py`, `bw_core.py`, `bw_sources.py`, `bw_feeds.py`, `bw_site.py`, `bw_app.js`,
   `bw_style.css`, `requirements.txt`, `watchlist.txt`, `feeds.txt`, `README.md`.
3. Commit the upload (it replaces the old files with the same names).
4. Go to **Actions > Update site > Run workflow**. This first run takes longer than before
   (about 25 to 55 minutes) because it loads prices for thousands of stocks.
5. When the run has a green check, reload your site. The version number (v3.2.0) is shown at the
   top of every page and in the footer.

Optional: `update-site.yml` in this folder adds a 3-hour time limit and the feeds file. Your current
workflow still works without it. If you want it, open `.github/workflows/update-site.yml` on GitHub,
click the pencil, and paste the new text in.

## If the run fails
Open the failed run in the Actions tab, click the red step, and copy the last 20 lines of text.
Common cause: Yahoo Finance briefly limiting requests. Running it again an hour later usually works.

## Change which sites it reads
Edit `feeds.txt`. One line per site: `Name | feed address`. Put a # in front to turn one off.

## What is on the site
- **Today**: "Chart looks ok to buy" and "ok to sell" lists for this week, month, year or 1+ years, with a chart-based hold window for each, sortable by price and filterable by company size, then breakout watch and site mentions.
- **Screener**: filter and sort every scanned stock. Presets for common setups, plus a filter by time span and buy/sell signal.
- **Stock**: interactive chart with toggles and plain-English explanations, "how high" levels, the score
  broken down.
- **Picks**: stocks named by other sites with buy / hold / sell article counts (overweight, outperform, neutral, equal-weight, underweight and underperform are all understood), the sites that named each stock, and a Bank moves view of recent upgrades and downgrades by investment banks.
- **Learn**: chart reading guide, key indicators, how the score and the targets are calculated, glossary.
- **Track record**: past top picks followed with real prices, and a history check of every score and of the week and month signals.

For learning only. Not financial advice.
