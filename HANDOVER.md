# THE ALGARHYTHM — Handover Doc

_Last updated: 24 Dec 2026. Read this first if you're picking this project up cold._

## What it is

A single-page, set-and-forget Top 99 chart of fresh bass music. The site is one self-contained
`index.html` (all CSS/JS inline, no image assets). A Python script rebuilds the chart daily via
GitHub Actions and pushes it to GitHub Pages. The owner ("Captain") wants: fresh only (<99 days),
electronic only, house/techno held back so they can't dominate, and a dark purple nebula aesthetic
with a top hat that emits galaxy bursts.

## Files

| File | Purpose |
|---|---|
| `index.html` | The entire site. SEED (the 99 tracks) is embedded as JSON in the script. |
| `tracks.json` | Same data as the embedded SEED, kept for inspection / build use. Not fetched by the page. |
| `scripts/refresh.py` | Daily rebuild: harvest → filter → score → YouTube IDs → re-embed into index.html. Stdlib only, no API keys. |
| `.github/workflows/daily-refresh.yml` | Cron `0 6 * * *` (06:00 UTC) + manual dispatch. Commits if changed. |
| `SETUP.md` | Short one-time setup guide for the owner. |

## Sources (all keyless, probed and verified)

### Candidate pool (where tracks come from)
1. **Deezer API** (`api.deezer.com`) — primary. Artist → albums (limit 50) → tracks. Only albums released
   in the last 99 days. ~700 raw tracks/day.
2. **iTunes Search API** (`itunes.apple.com/search`) — secondary dataset, artist searches, filtered by
   `releaseDate`. Rate-limits (429) after ~40 artists; script backs off and retries. ~100/day.
3. **1001Tracklists chart-only candidates** — tracks on their Weekly / Most Heard / Trending charts that
   the harvest missed get a Deezer lookup; if fresh (<99d) + has a preview, they enter as genre `DJ Chart`.

### Hype / chart signals (enrichment, not candidate sources)
4. **1001Tracklists** (`www.1001tracklists.com/charts/{weekly,mostheard,trending}/index.html`) —
   server-rendered HTML, needs a browser User-Agent + `Referer: https://1001tracklists.com/` header
   (bare requests get 403; rapid hits get intermittent 403s — script retries with backoff).
   Weekly entries carry **"Unique DJ Support"** counts (the set-play signal). Hype points:
   weekly = support × 2, mostheard = (18 − rank) × 3, trending = (21 − rank) × 2.
   Normalised: `hype = min(100, 20 + bestPoints / 2.5)`; unlisted tracks get baseline 20.
5. **Spotify global daily chart** via Kworb mirror (`kworb.net/spotify/country/global_daily.html`) —
   static HTML table, 200 rows, rank + "Artist - Title". Spotify's own CSV endpoint now serves an
   app shell instead of data, hence the mirror. Rank → score: `(200 − rank) / 199 × 100`.
6. **Audius genre trending** (`discoveryprovider.audius.co/v1/tracks/trending?genre=…&limit=20`) —
   mapped genres (Dubstep, Drum & Bass, House, Techno, Electronic, Future Bass, Trap). Rank → score:
   `(21 − rank) / 20 × 100`. Currently yields ~0 matches (trending is mixes/uploads), kept as cheap insurance.

### Blocked / dead ends (do not retry without new info)
- **Beatport**: 403 on home, genre pages and `/api/catalog/*` even with full browser headers. Bot wall.
- **Tidal**: site 403, API 401 (session token required).
- **Spotify API**: 401 OAuth only. **Last.fm / MusicBrainz**: need a key / auth.
- **TikTok**: search returns a login wall, no embedded data. **Instagram**: no public data access.
- **Hype Machine**: JS app shell; data via internal `/inc/` endpoints, no clean JSON API.
- These five are deep-linked per track in the UI only (Beatport, Tidal, Spotify, TikTok, Instagram,
  Hype Machine links live in each row's detail panel).

### Live in-browser fetchers (site-side, on load)
`fetchAudius()` and `fetchDeezer()` in index.html pull fresh trending/search results, gate them by the
99-day rule + genre + blocklist, and merge into the list (display hard-capped at 99). They fail silently
if offline — the baked SEED always renders.

## The algorithm

### Gates (applied everywhere: harvest, live fetchers, display)
- Release date within last **99 days** (`WINDOW_DAYS=99`), calendar-day comparison via `dateOnly()`.
- Genre must be one of the 12 (house-free since Dec 2026): Dubstep, Riddim, Drum & Bass, Neurofunk,
  Future Bass, UK Garage, Hard Techno, Breakbeat, Halftime, Moombahton, Jersey Club, Future Rave.
  House genres (Bass House, Electro House, Acid House) and the `DJ Chart` bucket were removed entirely;
  a `HOUSE_ARTIST_BLOCKLIST` in refresh.py also excludes house artists (Alok, Don Diablo, R3hab,
  Martin Garrix, Fisher, Dom Dolla, Argy, MORTEN, etc.) even when tagged under another genre.
- Headliner blocklist (pop/rap): Travis Scott, Playboi Carti, 21 Savage, Drake, Migos, Lil Pump,
  Juice WRLD, Yeat, Ken Carson, Destroy Lonely, Future, Lil Uzi Vert, MNEK, Skepta, Pa Salieu,
  Craig David, Randall. (Headliner = first name before `,`, `feat.` or `&`.)
- **Re-release filter** (`is_rerelease` in refresh.py): Deezer search for title + artist; if the same
  base title by a matching artist appears on an album >14 days older than the seed date, drop it.
  Remix variants are exempt. This caught Chemical Brothers / Faithless / Fatboy Slim classics reissued
  on fresh albums. Runs only on the top 220 scored candidates (speed).

### Scoring (identical weights in refresh.py selection and index.html display)
```
score = .15*fresh + .35*heat + .20*hype + .20*chart + .05*genreDominance + .05*playable
```
- **fresh**: days left in the 99-day window, as % (newest = 100).
- **heat**: Deezer rank, sqrt-scaled and normalised across the pool (sqrt spreads the top end better than log).
- **hype**: 1001Tracklists signal (see above), baseline 20 if unlisted.
- **chart**: best of Spotify / Audius chart signals, `15 + 85 × mean(present signals)`; baseline 15.
- **genreDominance**: rank inside the track's own genre (top = 100).
- **playable**: 100 if a preview/stream URL exists, else 60.

### House handicap — REMOVED Dec 2026
House was removed from the chart entirely (see gates above), so `HOUSE_GENRES` is now an empty set
and the /1.3 heat/chart handicap no longer applies to anything. The code path remains but is inert.

### Selection (daily script)
Score → take top 5 per genre (guarantee) → fill to exactly 99 by global score with a **per-genre cap of 10**
→ re-release filter on the top 220 candidates first, then final select from survivors. Aborts safely
(keeps previous chart) if fewer than 99 fresh tracks survive.

### Display scoring (index.html)
Same formula recomputed live over SEED + live rows; sorted by `adj` (score + hat-tip boost / thumbs-down
penalty, stored in localStorage under `algarhythm_votes`). TIP_BOOST=+6, DOWN_PENALTY=−8.

## Features / behaviour notes
- **Previews**: Deezer preview URLs are signed (`?hdnea=`) and expire within days — never trust baked URLs.
  On play, the site fetches a fresh preview by `deezerId` from the Deezer API first, then falls back to the
  baked URL, then iTunes → Deezer search → Audius stream. `startAudio()` retries once without CORS if the
  load fails (guarded by `activePlayUrl` so stale errors can't hijack a new track), and any final failure
  routes into `searchFallbacks()` instead of throwing. (A past bug: `searchFallbacks` referenced an
  undefined `id` — fixed; it now uses `t.id`.)
- **YouTube**: seed tracks carry resolved `ytId`s (resolved server-side by scraping `ytInitialData`
  from youtube.com/results — the page sends no CORS headers, so in-browser lookup only works as a
  fallback for live rows). Player uses `youtube-nocookie` embeds.
- **Custom player**: compact neon-purple bar (~470px) with play/pause button, seekable glowing progress
  track + knob, elapsed/total times; native `<audio>` is hidden. Audio routes through an AnalyserNode;
  if CORS blocks analysis, playback retries without CORS and visuals use a simulated energy pulse.
- **Cymatics visualiser**: 54px canvas next to the play button, only while the player is open. Draws a
  **bowtie** — two triangles apex-to-apex at the centre — slowly spinning on the Y axis (horizontal
  squeeze illusion). Idle = perfect static bowtie. When audio plays, each edge segment deforms outward
  by its frequency bin (top triangle: bass/mids, bottom: mids/highs) and the centre node pulses with bass.
- **Nebula**: fixed full-screen canvas. Permanent dark purple/grey haze blobs (#3d2380 / #241647 /
  #55339c + slate grey #7d8296) + twinkling white stars (white only for stars). Every 6–11s the hat emits
  a burst of purple/grey wisps + white star sparks that drift and fade into the haze; bursts grow with
  audio energy. Particles live 25–40s so the scene stays filled.
- **Hat**: gradient-filled SVG, glowing drop-shadow, gentle float, random 3D `rotateY` spin every 9–18s.
- Title renders as `the algaRHYTHM` (lowercase "the", mixed-case wordmark — h1 has no text-transform).
- `prefers-reduced-motion`: nebula draws one static frame, no spin.

## Setup (one-time)
See `SETUP.md`. Short version: create a public GitHub repo, upload `index.html`, `tracks.json`,
`scripts/`, `.github/`; Settings → Pages → Deploy from branch `main` / root. The workflow runs daily
at 06:00 UTC and pushes updates automatically. Squarespace strips `<script>` from code blocks — host on
GitHub Pages and link/embed it instead.

## Troubleshooting
| Symptom | Likely cause / fix |
|---|---|
| Previews dead / NotSupportedError | Root cause: Deezer preview URLs are signed and expire. Player re-fetches fresh by `deezerId` on every play, then falls back iTunes → Deezer search → Audius. If still failing in a browser, check that the daily workflow ran (it re-bakes fresh URLs) and clear cache. |
| Daily run fails in Actions | Check the log. iTunes 429s are handled with backoff. If <99 fresh tracks survive, the script aborts and keeps the old chart — expected on quiet days. |
| Chart looks house-heavy again | Check `HOUSE_GENRES` handicap is still applied to heat + chart in both refresh.py and index.html. |
| 1001 charts return 403 | Rate-limited IP. The script retries 3× with 10s gaps and skips that source if it fails — the rest of the pipeline still runs. |
| Nebula blank / static | Check `prefers-reduced-motion` (intentional). Otherwise inspect `drawNebula` / `#nebula` z-index (canvas is z-index 0, content z-index 1). |
| YouTube button does nothing for a live row | In-browser lookup is CORS-blocked by youtube.com; it falls back to opening a YouTube search tab. Seed tracks always have baked IDs. |

## Ideas / next steps (not yet done)
- Beatport access if an account/API key ever becomes available — would be the strongest genre-chart signal.
- Audius trending currently yields ~0 matches (trending is mixes/uploads); revisit if their API adds a
  proper "top tracks" endpoint. Spotify global chart is pop/Christmas-dominated in December —
  consider country charts (e.g. UK) for a more bass-relevant signal.
- Add more chart-regular artists to `GENRE_OF` in refresh.py as 1001 charts shift.
- Consider a weekly "chart movers" view (rank changes day-over-day) using git history of tracks.json.
