# Breakout Watch, version 4.0.0

A free stock study site. Real prices only. It scans every common stock listed on a US exchange,
scores each one for breakout readiness, draws charts, explains every line, and reads several
finance sites' public headlines for stock recommendations.

## Update steps (you already host this on GitHub Pages from /docs)

1. Open your project on GitHub. Choose **Add file > Upload files**.
2. Open the unzipped folder on your computer. Select the **files inside it** (not the folder itself)
   and drag them in. Do **not** upload a `docs` folder.
   Files: `breakout_watch.py`, `bw_core.py`, `bw_sources.py`, `bw_feeds.py`, `bw_patterns.py`, `bw_trade.py` (new), `pennies.txt` (new), `bw_site.py`, `bw_app.js`,
   `bw_style.css`, `requirements.txt`, `watchlist.txt`, `feeds.txt`, `README.md`.
3. Commit the upload (it replaces the old files with the same names).
4. Go to **Actions > Update site > Run workflow**. This first run takes longer than before
   (about 50 to 110 minutes now that ETFs are scanned too, because it also looks up news and company sizes stock by stock; the 180-minute limit in update-site.yml is enough) because it loads prices for thousands of stocks.
5. When the run has a green check, reload your site. The version number (v4.0.0) is shown at the
   top of every page and in the footer.

Optional: `update-site.yml` in this folder adds a 3-hour time limit and the feeds file. Your current
workflow still works without it. If you want it, open `.github/workflows/update-site.yml` on GitHub,
click the pencil, and paste the new text in.

## Does it update by itself?
Yes. The workflow runs every weekday at 21:30 UTC (after the US market closes). You can also press **Run workflow**.
GitHub can pause scheduled runs on a repo with no activity for 60 days. If that ever happens, press Run workflow once.

## If the run fails
Open the failed run in the Actions tab, click the red step, and copy the last 20 lines of text.
Common cause: Yahoo Finance briefly limiting requests. Running it again an hour later usually works.

## Change which sites it reads
Edit `feeds.txt`. One line per site: `Name | feed address`. Put a # in front to turn one off.
This version reads 16 sites plus 6 Google News searches (each story names its own publisher), and also looks up
headlines stock by stock on Yahoo Finance. Some addresses are unverified guesses. After the first run, open
**Picks > Sources** to see which loaded and which failed, and a list of every publisher seen.

## What is on the site
- **Today**: "Buy low before the breakout / sell high after it" lists, each stock with the chart pattern it shows (from the forex.com 11 chart patterns guide), sortable by price and filterable by company size. The older week, month, year signals are in a collapsed section. Also: "Chart looks ok to buy" and "ok to sell" lists for this week, month, year or 1+ years, with a chart-based hold window for each, sortable by price and filterable by company size, then breakout watch and site mentions.
- **Today** also has index tiles (S&P 500, Dow, Russell 2000, Nasdaq Composite), compact buy-low / sell-high lists, swing-trade and day-trade lists that say which pattern or indicator chose each stock, and a penny-stock section.
- **Today** also has an ETF ideas panel (low and quiet, steady long-term uptrend, high and tired). Leveraged, inverse, volatility and covered-call ETFs are scanned but kept out of it. The Screener has a Type filter (stocks / ETFs) and a Price range filter.
- **Spread**: splits an amount of money across the buy-low stocks, limiting how many come from one sector, with whole shares and loss-if-wrong.
- **Screener**: filter and sort every scanned stock. Presets for common setups (buy low, sell high, bullish shape forming), filters by setup stage, chart pattern and sector, plus a filter by time span and buy/sell signal.
- **Stock**: interactive chart with toggles and plain-English explanations, "how high" levels, the score
  broken down.
- **Picks**: stocks named by other sites with buy / hold / sell article counts (overweight, outperform, neutral, equal-weight, underweight and underperform are all understood), the sites that named each stock, and a Bank moves view of recent upgrades and downgrades by investment banks.
- **Learn** (also: candlestick gallery, swing and day-trade rules): chart reading guide, key indicators, how the score and the targets are calculated, buy-low and sell-high rules, a gallery of chart patterns, spreading money, glossary.
- **Track record**: past top picks followed with real prices, and history checks of every score, of the week and month signals, of the buy-low / sell-high rules, and of the chart patterns.

For learning only. Not financial advice.

## AI methods (v4.0.0)
The site trains small statistical models (logistic regression plus "look-alike days") on its own real price history every run. No outside AI service, no paid data. Output: chance of closing above the 20-day high within 10 days, swing-trade chance, next-day-move chance, and an estimated 10-day price range. Find them in Screener > "AI methods", Today > "Based on AI methods", Stock page > "AI methods", and Track record > "AI vs human" (tested on the newest 40% of days the models never saw). Use `--no-ai` to skip. Not financial advice.
