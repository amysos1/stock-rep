# Breakout Watch, version 2

**What changed**
- **No more typing tickers.** Every day it finds stocks on its own: the whole S&P 500 (about 500 companies), plus any stock The Motley Fool's latest headlines mention.
- **The Motley Fool section.** Shows which stocks their latest headlines are about, whether each article leans buy or caution, a short summary, and a link to the article, next to our own calculation for the same stock.
- **A breakout calculator.** Every stock gets a 0 to 100 "breakout readiness" score with the math shown. You can type any scanned ticker into the calculator on the page to see exactly how its score was built.
- **A history check.** The same calculator is replayed on every past day of those stocks, so you can see what really followed each score.

Everything is real data. If something can't be loaded, the page says so and shows nothing for it.

## Update your existing GitHub project (about 5 minutes)

1. Open your project on GitHub. Click **Add file**, then **Upload files**.
2. Drag in these files from this folder. They replace the old ones with the same names:
   - `breakout_watch.py`
   - `bw_core.py`
   - `bw_sources.py`
   - `bw_site.py`
   - `requirements.txt`
   - `watchlist.txt`
3. Click **Commit changes**.
4. Click the **Actions** tab, then **Update site** on the left, then **Run workflow**, then the green **Run workflow** button.
5. Wait a few minutes. A green check mark means it worked. Open your site address and refresh.

You do **not** need to change the schedule file or any website settings. The daily update keeps working as before.

## If the run shows a red X
Click the failed run, click the step with the red X, and copy the last few lines of text. Send them to me and I'll fix it. Two things that can happen:
- **Yahoo Finance blocks the update.** It is an unofficial source and sometimes refuses automated visitors. Wait an hour and run it again. Your site keeps showing the last good update meanwhile.
- **The Motley Fool feed is down.** The page still builds and shows a note in that section.

## Good to know
- **The Motley Fool:** the page uses their public headlines feed and links to each article. It never copies full articles. Paid picks (like Stock Advisor) are members-only, so they can't appear.
- **Free GitHub sites are public,** so anyone with your address can see the page.
- **Prices are end-of-day,** so this is for calm daily decisions, not fast trading.
- **Extra stocks:** if you want a specific stock scanned every day that isn't in the S&P 500, add its ticker to `watchlist.txt` (optional).
- **Try it on your own computer:** install Python, run `pip install -r requirements.txt`, then `python breakout_watch.py`. Add `--demo` to preview the design with practice data. The practice data is never used by the real daily update.
- This is for learning. The indicators describe what price already did and don't predict anything. It is not financial advice.
