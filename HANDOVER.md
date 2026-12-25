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
if offline — the baked SEED always renders. Deezer calls go through `deezerJSONP()` (a `<script>` tag):
**api.deezer.com sends no `Access-Control-Allow-Origin`, so browser `fetch()` is blocked** — JSONP
(`?output=jsonp&callback=…`) is the only way in from the page. `fetchDeezer()` is sequential with 150 ms
gaps to stay under Deezer's ~50 requests / 5 s per-IP limit.

### Playback: SoundCloud widget (full tracks) + preview chain
- **SoundCloud (full tracks)**: seed entries may carry `sc_url` + `sc_dur` (ms), resolved at build time by
  `find_soundcloud_track()` in refresh.py (search `title + artist`; strict matcher: same base title, same
  version tag, artist evidence in uploader / `Artist - ` prefix / version tag, duration within 6% of the
  Deezer duration, else exact title + duration + upload within 120 days of release). The page plays it via
  the official **Widget API** (`w.soundcloud.com/player/api.js`, hidden `#sc` iframe) — keyless. Widget
  events drive the custom player bar. A cross-origin iframe can't feed an AnalyserNode, so the cymatics /
  nebula use a simulated spectrum (`simBins()`) while SoundCloud is playing.
- **SoundCloud search credentials**: `SOUNDCLOUD_CLIENT_ID` + `SOUNDCLOUD_CLIENT_SECRET` (GitHub secrets) →
  OAuth 2.1 per the API guide: token endpoint `secure.soundcloud.com/oauth/token`, client_credentials with
  HTTP Basic only (rate-limited 50/12h per app, 30/h per IP), access tokens ~1h, refresh tokens single-use —
  `sc_oauth_token()` caches the token and renews via the `refresh_token` grant first (one client_credentials
  exchange only if that fails). API calls send `Authorization: OAuth <token>` to `api.soundcloud.com`.
  v1 search: `GET /tracks?q=…&access=playable&limit=N&linked_partitioning=true` (collection + `next_href`;
  the OpenAPI spec deprecates the bare list). 429 → exponential backoff (1/2/4 s), 401 → one forced renew;
  the matcher rejects `access` not in (None, `playable`).
  Gotchas: API-app client ids get 403 on api-v2, and v1 `/tracks?q=` relevance is poor — so `sc_search()`
  tries api-v2 with the public web client_id first (scraped from soundcloud.com, re-scraped on 401/403)
  and falls back to the OAuth v1 path.
- **iTunes previews**: `itunes_preview` (audio-ssl.itunes.apple.com) — unsigned, no expiry, CORS `*`.
  Baked by `find_itunes_preview()` (strict matcher, same style of gates). Used when there is no `sc_url`.
- **Deezer previews** are signed (`?hdnea=`) and die after ~15 min (measured: exp = now + 14.9 min);
  unsigned → 403. Never trust baked Deezer URLs — they're refreshed on click via JSONP.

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
Same formula recomputed live over SEED + live rows; sorted by `adj` = score + local vote + global vote:
- **local vote**: hat-tip / thumbs-down, stored per browser in localStorage (`algarhythm_votes`).
  `TIP_BOOST=+6`, `DOWN_PENALTY=−8`.
- **global vote**: `tips` / `shoes` baked into the seed from the GitHub Issues ballot (below).
  `VOTE_BOOST=1.5 × √count`, capped at `VOTE_CAP=8` per side.

### One-click votes: Cloudflare Worker + KV (`worker/`)
GitHub Pages has no backend, so votes that count for everyone live in a small Cloudflare Worker
(`worker/vote-worker.js`, KV namespace bound as `VOTES`; free tier).
- `POST /vote {key, kind: "tip"|"shoe", on}` → adds/removes the vote, returns `{t, s}`; `GET /votes` → all counts.
- `key` = `(title + '|' + artist).toLowerCase()` — same function in index.html (`voteKey`) and refresh.py (`vote_key`).
- One vote per visitor IP per track (`u:<ip>:<key>` in KV): a repeat tip is ignored, tip ↔ shoe moves the vote,
  `on:false` undoes it.
- index.html: set `VOTE_API` to the worker URL (blank = local only). `tipHat()` / `downVote()` save to
  localStorage for instant UI, then POST; `loadVotes()` pulls `/votes` on load so counts are live; rows show
  `N tips` / `N shoes` tags.
- refresh.py: `fetch_vote_counts()` reads `/votes` when the repo variable `VOTE_WORKER_URL` is set and bakes
  `tips` / `shoes` into tracks.json + SEED (fallback, and keeps the order stable if the worker is unreachable).
- Votes affect display order (`adj`) only, not the daily top-99 selection. KV is eventually consistent
  (~60 s); two simultaneous votes on the same track can lose one.

## Features / behaviour notes
- **Playback chain** (`playTrack` on click): `stream_url` (Audius live rows) → `sc_url` (SoundCloud widget,
  full track) → `itunes_preview` (30s, never expires) → `deezerFresh()` (JSONP `track/<deezerId>` → fresh
  signed preview, else baked `preview_url`) → `searchFallbacks()` (Deezer JSONP search → Audius search) →
  toast. `startAudio()` retries once without CORS if the load fails (guarded by `activePlayUrl` so stale
  errors can't hijack a new track). `unlockAudio()` calls `play()` synchronously on first click for iOS
  Safari's gesture rule. (A past bug: `searchFallbacks` referenced an undefined `id` — fixed.)
- **YouTube**: seed tracks carry resolved `ytId`s (resolved server-side by scraping `ytInitialData`
  from youtube.com/results — the page sends no CORS headers, so in-browser lookup only works as a
  fallback for live rows). Player uses `youtube-nocookie` embeds.
- **Custom player**: compact neon-purple bar (~470px) with play/pause button, seekable glowing progress
  track + knob, elapsed/total times; native `<audio>` is hidden. Audio routes through an AnalyserNode;
  if CORS blocks analysis, playback retries without CORS and visuals use a simulated energy pulse.
- **Cymatics visualiser**: 54px canvas next to the play button, only while the player is open. Draws a
  **horizontal bowtie** — left + right triangles, apexes meeting at the centre — slowly spinning on the Y axis
  (horizontal squeeze). Around it: a 28-tick spectrum ring, four orbiting sparks, a pulsing centre core and a
  soft halo. When audio plays, each edge segment deforms outward (bass near the centre, highs toward the outer
  edges, plus per-bin jitter) and the ring ticks rise with the spectrum. Idle = gentle breathing.
- **Nebula**: fixed full-screen canvas. Permanent dark purple/grey haze blobs (#3d2380 / #241647 /
  #55339c + slate grey #7d8296) + twinkling white stars (white only for stars). A **liquid galaxy** pours
  from the hat: a steady stream of wisps (rate scales with audio energy, capped ~540 alive) plus a surge
  every 3–7s with white star sparks. Each wisp swirls tangentially around the hat, wobbles on a flow field
  and grows/fades over 18–40s, so the cloud spreads across the whole page. A glowing core sits at the brim.
- **Hat**: gradient-filled SVG, glowing drop-shadow, gentle float, random 3D `rotateY` spin every 9–18s.
- Title renders as `the algaRHYTHM` (lowercase "the", mixed-case wordmark — h1 has no text-transform).
- `prefers-reduced-motion`: nebula draws one static frame, no spin.

## Setup (one-time)
See `SETUP.md`. Short version: create a public GitHub repo, upload `index.html`, `tracks.json`,
`scripts/`, `.github/`; Settings → Pages → Deploy from branch `main` / root. The workflow runs daily
at 06:00 UTC and pushes updates automatically. Squarespace strips `<script>` from code blocks — host on
GitHub Pages and link/embed it instead. Secrets (repo → Settings → Secrets and variables → Actions):
`SPOTIFY_CLIENT_ID`/`SPOTIFY_CLIENT_SECRET` (optional playlist boost) and
`SOUNDCLOUD_CLIENT_ID`/`SOUNDCLOUD_CLIENT_SECRET` (SoundCloud permalink search). Never commit them.

## Troubleshooting
| Symptom | Likely cause / fix |
|---|---|
| Previews dead / NotSupportedError | Root cause used to be: Deezer preview URLs are signed and die after ~15 min, and `api.deezer.com` sends no `Access-Control-Allow-Origin`, so the old `fetch()` re-fetch always failed. Now: SoundCloud widget → iTunes preview → Deezer JSONP (`deezerJSONP`) → Audius. If it still fails, check the browser console for JSONP/script errors and whether the daily workflow ran. |
| Track plays the wrong song | A SoundCloud match false-positive: delete its `sc_url`/`sc_dur` in `tracks.json` (and the SEED) or tighten `sc_match_score()` in refresh.py. iTunes/Deezer previews will be used instead. |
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
