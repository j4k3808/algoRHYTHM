# THE ALGARHYTHM — Set & Forget Daily Refresh

The chart rebuilds itself every day at **06:00 UTC** and republishes automatically.
No API keys, no server, no babysitting. You only need to do the one-time setup below.

## One-time setup (about 10 minutes)

### 1. Create a GitHub repo
1. Go to github.com → **New repository** → name it `algarhythm` (public).
2. Upload these files from this folder:
   - `index.html`
   - `tracks.json`
   - the whole `scripts/` folder
   - the whole `.github/` folder
3. Or, if you have git installed: `git init && git add . && git commit -m "initial" && git remote add origin <your repo URL> && git push -u origin main`

### 2. Turn on GitHub Pages
1. Repo → **Settings → Pages**.
2. Source: **Deploy from a branch** → Branch: `main` → Folder: `/ (root)` → Save.
3. Your site will be live at `https://<your-username>.github.io/algarhythm/` within a minute or two.

### 3. (Optional, 5 minutes) Spotify playlist boost
Spotify's editorial playlists (Sub Low, Bass Arcade, Dubstep Don, Trap Mojito…) give matching tracks a
big score boost — but they need a free developer app:
1. Go to **developer.spotify.com/dashboard** → log in with any Spotify account → **Create App**.
   Name it anything, Redirect URI can be `http://localhost:8888` (unused).
2. Copy the **Client ID** and **Client Secret**.
3. In your repo: **Settings → Secrets and variables → Actions → New repository secret** — add both as
   `SPOTIFY_CLIENT_ID` and `SPOTIFY_CLIENT_SECRET`.
4. That's it — the daily workflow picks them up automatically. Without them, the chart still builds
   normally (just no playlist boost).

### 4. That's it
The workflow in `.github/workflows/daily-refresh.yml` runs every day:

1. Harvests fresh releases from **Deezer** (all 15 genres) and **iTunes**.
2. Drops re-releases (checks for an earlier release of the same title + artist).
3. Scores with the house/techno handicap and picks exactly **99** tracks, all under **99 days** old.
4. Resolves YouTube video IDs for any new tracks.
5. Commits the updated `index.html` + `tracks.json` — Pages republishes automatically.

You can also trigger it manually any time: repo → **Actions → Daily chart refresh → Run workflow**.

## Putting it on Squarespace
Squarespace strips `<script>` tags from code blocks, so don't paste the HTML in directly.
Instead, link to (or iframe-embed) your GitHub Pages URL:

```html
<iframe src="https://<your-username>.github.io/algarhythm/" style="width:100%;height:900px;border:0"></iframe>
```

## If something goes wrong
- The script **aborts safely** if it can't find 99 fresh tracks — the previous chart stays live.
- Check run history under repo → **Actions**. Common hiccup: iTunes rate-limits (429) — the script backs off and retries, and Deezer alone is enough to fill the chart.
- To change the schedule, edit the `cron:` line in `.github/workflows/daily-refresh.yml`.
- To add/remove genres or artists, edit the `GENRE_OF` map at the top of `scripts/refresh.py`, then run it once locally: `python scripts/refresh.py`
