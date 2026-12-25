# THE ALGARHYTHM — Set & Forget Daily Refresh

The chart rebuilds itself every day at **06:00 UTC** and republishes automatically.
No server, no babysitting. The two optional key pairs below just make the chart better — you only need
to do the one-time setup once.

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

### 4. (Optional, 5 minutes) SoundCloud full-track playback
Playback uses SoundCloud's Widget API, which needs no key in the browser. But the daily build needs to
*search* SoundCloud to find each track's permalink:
1. Go to **soundcloud.com/you/apps** → **Register a new application** → copy the **Client ID** and **Client Secret**.
2. In your repo: **Settings → Secrets and variables → Actions** → add `SOUNDCLOUD_CLIENT_ID` and
   `SOUNDCLOUD_CLIENT_SECRET`.
3. Without them the build falls back to SoundCloud's public web client id (works today, can expire);
   with them it uses the official OAuth API. Never commit these values — they live in GitHub Secrets only.

### 5. (Optional, 10 minutes) One-click votes — Cloudflare Worker
Hat tips / shoes save per browser by default. For votes that count for everyone (no login), deploy the
little worker in `worker/` (free tier — full steps in `worker/README.md`):
1. dash.cloudflare.com → Workers & Pages → Create Worker → paste `worker/vote-worker.js` → Deploy.
2. Create a KV namespace and bind it to the Worker as `VOTES`.
3. Paste the Worker URL into `VOTE_API` at the top of `index.html`.
4. Optional: add a repo **variable** `VOTE_WORKER_URL` (same URL) so the daily build bakes the counts in.
Without this step, votes stay per-browser (localStorage) and nothing breaks.

### 6. That's it
The workflow in `.github/workflows/daily-refresh.yml` runs every day:

1. Harvests fresh releases from **Deezer** and **iTunes**.
2. Drops re-releases (checks for an earlier release of the same title + artist).
3. Scores and picks exactly **99** tracks, all under **99 days** old.
4. Resolves YouTube video IDs, SoundCloud permalinks (`sc_url`) and iTunes preview URLs for new tracks.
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
