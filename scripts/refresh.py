#!/usr/bin/env python3
"""THE ALGARHYTHM daily refresh.
Harvests fresh releases (Deezer + iTunes), drops re-releases, scores,
resolves YouTube IDs and re-embeds the Top 99 into index.html.
Run by .github/workflows/daily-refresh.yml every day. Stdlib only."""
import urllib.request, urllib.error, json, re, datetime, time, sys, math
from collections import defaultdict, Counter

WINDOW = 99
TODAY = datetime.date.today()
CUTOFF = TODAY - datetime.timedelta(days=WINDOW)
ROOT = '.'

def get(url, retries=2):
    for attempt in range(retries + 1):
        try:
            req = urllib.request.Request(url, headers={'User-Agent': 'Mozilla/5.0', 'Accept': 'application/json'})
            return json.load(urllib.request.urlopen(req, timeout=20))
        except urllib.error.HTTPError as e:
            if e.code == 429 and attempt < retries:
                print('rate limited, backing off 25s...', flush=True); time.sleep(25); continue
            raise
        except Exception:
            if attempt < retries: time.sleep(5); continue
            raise

GENRE_OF = {}
for names, g in [
 (['Skrillex','Excision','Zeds Dead','Flux Pavilion','Borgore','Datsik','Downlink','Knife Party','Sullivan King','Getter','NGHTMRE','SLANDER','Blanke','Jauz','Barely Alive','Zomboy','Noisia'],'Dubstep'),
 (['Subtronics','Riot Ten','Space Laces','Ray Volpe','Levity','Infekt','Crankdat','Rezz','Svdden Death','Wooli','Trivecta','Kompany','Bad Touches','Jantsen','Muzzy Landrum'],'Riddim'),
 (['Pendulum','Chase & Status','Sigma','Netsky','Wilkinson','Sub Focus','High Contrast','Dimension','Culture Shock','Danny Byrd','Maduk','Calyx & Teebee','Etherwood','Logistics','Brookes Brothers','Camo & Krooked'],'Drum & Bass'),
 (['The Panacea','Current Value','Forbidden Society','Insideinfo','Misanthrop','Prolix','State of Mind','Agressor Bunx','Audio','Cern'],'Neurofunk'),
 (['Flume','Illenium','ODESZA','Gryffin','Louis The Child','Seven Lions','Dabin','Marshmello','Slushii','1788-L','Deadmau5','Kygo','Zedd','Alan Walker','Lost Frequencies','R3hab','The Chainsmokers','Cashmere Cat'],'Future Bass'),
 (['Skepsis','Benga','Kettama','Sammy Virji','Flowdan','D Double E','Groove Armada','Rudimental','DJ Zinc','Shy FX','My Nu Leng','DJ Q','Preditah','Champion','Artful Dodger'],'UK Garage'),
 (['Charlotte de Witte','Amelie Lens','Speed Gang','Maddix','Reinier Zonneveld','Sara Landry','999999999','Farrago','Alignment','I Hate Models','ANNA','Rebekah','Valesh','Enrico Sangiuliano','Henri Bergmann'],'Hard Techno'),
 (['Faithless','Fatboy Slim','Plump DJs','Stanton Warriors','Basement Jaxx','The Prodigy','Underworld','Roni Size','DJ Fresh','Krafty Kuts','Aquasky'],'Breakbeat'),
 (['Snails','Mr. Carmack','Lunice','DJemba DJemba','Baauer','HudMo','A-Trak','Cashmere Cat','Destructo','SOPHIE','Tainy','Rustie','Flume'],'Halftime'),
 (['Gabry Ponte','Timmy Trumpet','Brennan Heart','Vini Vici'],'Future Rave'),
]:
    for n in names: GENRE_OF.setdefault(n, g)
GENRES = list(dict.fromkeys(GENRE_OF.values()))
BLOCKLIST_ARTISTS = {'MNEK', 'Skepta', 'Pa Salieu', 'Craig David', 'Randall'}
# House / off-brief artists: excluded entirely, even when tagged under another genre.
# (Includes house artists plus Chainsmokers, Volkoder, KSHMR, Alan Walker, Chemical Brothers,
#  Gryffin and Kygo - primary genre is house/tropical house, not what the audience wants.)
HOUSE_ARTIST_BLOCKLIST = {'The Chainsmokers', 'Volkoder', 'KSHMR', 'Alan Walker', 'Chemical Brothers',
    'Gryffin', 'Kygo', 'Fisher', 'Dom Dolla', 'Gorgon City', 'Jax Jones', 'MK', 'Joel Corry', 'CamelPhat',
    'Sigala', 'Disciples', 'Route 94', 'Chris Lake', 'ACRAZE', 'Alok', 'Don Diablo', 'Argy', 'MORTEN', 'IDEMI',
    'G-Pol', 'JOA', 'Weska', 'Cassian', 'Matt Sassari', 'BRANDON', 'Larry Latenight', 'Goom Gum', 'Prospa',
    'Cloonee', 'Tiesto', 'Hardwell', 'Afrojack', 'DVBBS', 'Alesso', 'Axwell', 'Steve Angello',
    'Sebastian Ingrosso', 'Swedish House Mafia', 'Martin Garrix', 'Dimitri Vegas & Like Mike', 'W&W',
    'Steve Aoki', 'Nicky Romero', 'David Guetta', 'Seth Hills', 'Green Velvet', 'Josh Wink', 'DJ Pierre',
    'Honey Dijon', 'Kerri Chandler', 'Maurice Fulton', 'R3hab', 'Maddix', 'Lost Frequencies',
    'Tropkillaz', 'Aquasky'}
BAD_TITLE_WORDS = ['christmas', 'holiday', 'silver bells', 'home for christmas']
HOUSE_GENRES = set()  # house removed from the chart entirely; handicap no longer needed

def base_title(t): return re.sub(r'\s*\(.*\)\s*$', '', t).strip().lower()
def artist_match(a, b): a, b = a.lower(), b.lower(); return a == b or a in b or b in a

# ---------- 1. Deezer harvest (artist albums -> tracks) ----------
def harvest_deezer():
    out, seen = [], set()
    for artist, genre in GENRE_OF.items():
        if artist in HOUSE_ARTIST_BLOCKLIST: continue
        try:
            d = get('https://api.deezer.com/search/artist?q=' + urllib.request.quote(artist) + '&limit=1')
            if not d.get('data'): continue
            aid = d['data'][0]['id']
            albums = get(f'https://api.deezer.com/artist/{aid}/albums?limit=50').get('data', [])
            for al in albums:
                if (al.get('release_date') or '')[:10] < CUTOFF.isoformat(): continue
                try: tracks = get(f"https://api.deezer.com/album/{al['id']}/tracks?limit=50").get('data', [])
                except Exception: continue
                for t in tracks:
                    key = (t['title'].lower(), artist.lower())
                    if key in seen or t.get('explicit_lyrics'): continue
                    seen.add(key)
                    out.append({'title': t['title'], 'artist': artist, 'genre': genre,
                                'releaseDate': al['release_date'][:10], 'album': al['title'],
                                'deezerId': t['id'], 'preview': t.get('preview'), 'rank': t.get('rank') or 0})
        except Exception as e:
            print('deezer skip', artist, type(e).__name__, flush=True)
        time.sleep(0.15)
    print(f'deezer harvest: {len(out)} tracks', flush=True)
    return out

# ---------- 2. iTunes pass (second dataset) ----------
def harvest_itunes():
    out, seen = [], set()
    for artist, genre in GENRE_OF.items():
        if artist in HOUSE_ARTIST_BLOCKLIST: continue
        try:
            d = get('https://itunes.apple.com/search?term=' + urllib.request.quote(artist) + '&entity=song&limit=25')
            for idx, t in enumerate(d.get('results', [])):
                rd = (t.get('releaseDate') or '')[:10]
                if not (CUTOFF.isoformat() <= rd <= TODAY.isoformat()): continue
                if t['trackName'].lower() in seen: continue
                seen.add(t['trackName'].lower())
                out.append({'title': t['trackName'], 'artist': artist, 'genre': genre, 'releaseDate': rd,
                            'album': t.get('collectionName', ''), 'deezerId': None,
                            'preview': t.get('previewUrl'), 'rank': max(20000, (25 - idx) * 8000)})
        except Exception:
            pass
        time.sleep(0.3)
    print(f'itunes harvest: {len(out)} tracks', flush=True)
    return out

# ---------- 3. Re-release filter ----------
def is_rerelease(t, album_cache):
    if 'remix' in t['title'].lower(): return False
    try:
        d = get('https://api.deezer.com/search?q=' + urllib.request.quote(t['title'] + ' ' + t['artist']) + '&limit=10')
    except Exception:
        return False  # keep on error - never drop blindly
    seed_date = datetime.date.fromisoformat(t['releaseDate'])
    seen_albums = set()
    for r in d.get('data', []):
        if base_title(r['title']) != base_title(t['title']) or not artist_match(r['artist']['name'], t['artist']): continue
        alid = r['album']['id']
        if alid in seen_albums: continue
        seen_albums.add(alid)
        if alid not in album_cache:
            try: album_cache[alid] = (get(f'https://api.deezer.com/album/{alid}').get('release_date') or '')[:10]
            except Exception: album_cache[alid] = ''
        if album_cache[alid]:
            try:
                if datetime.date.fromisoformat(album_cache[alid]) < seed_date - datetime.timedelta(days=14): return True
            except ValueError: pass
    return False

# ---------- 3b. 1001Tracklists charts: set-play hype ----------
def fetch_html(url):
    headers = {'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/120 Safari/537.36', 'Accept': 'text/html,application/xhtml+xml,*/*', 'Referer': 'https://1001tracklists.com/'}
    for attempt in range(3):
        try:
            return urllib.request.urlopen(urllib.request.Request(url, headers=headers), timeout=20).read().decode('utf-8', 'ignore')
        except Exception:
            if attempt < 2: time.sleep(10); continue
            raise
def fetch_1001_charts():
    charts = []
    for name, url in [('weekly', 'https://www.1001tracklists.com/charts/weekly/index.html'),
                      ('mostheard', 'https://www.1001tracklists.com/charts/mostheard/index.html'),
                      ('trending', 'https://www.1001tracklists.com/charts/trending/index.html')]:
        try:
            h = fetch_html(url)
        except Exception as e:
            print('1001 chart skip', name, type(e).__name__, flush=True); continue
        blocks = re.findall(r'<div class="bItm oItm".*?(?=<div class="bItm oItm"|</body>)', h, re.S)
        for idx, b in enumerate(blocks):
            link = re.search(r'href="/track/[^"]*"[^>]*>([^<]+)<', b)
            if not link: continue
            support = re.search(r'Unique DJ Support:.*?>(\d+)<', b, re.S)
            charts.append({'source': name, 'rank': idx + 1, 'raw': html_unescape(link.group(1)).strip(),
                           'support': int(support.group(1)) if support else None})
        print(f'1001 {name}: {len(blocks)} entries', flush=True)
        time.sleep(3)
    return charts
def html_unescape(s):
    import html as _html; return _html.unescape(s)
def split_raw(raw):
    if ' - ' not in raw: return raw, ''
    a, t = raw.rsplit(' - ', 1); return a.strip(), t.strip()
def build_hype_map(charts):
    m = {}
    for c in charts:
        artist, title = split_raw(c['raw'])
        if c['source'] == 'weekly': pts = (c['support'] or 40) * 2
        elif c['source'] == 'mostheard': pts = (18 - c['rank']) * 3
        else: pts = (21 - c['rank']) * 2
        key = (base_title(title), artist.lower())
        m[key] = m.get(key, 0) + pts
    return m
def hype_for(t, hype_map):
    best = 0
    for (bt, art), pts in hype_map.items():
        if bt == base_title(t['title']) and (art in t['artist'].lower() or t['artist'].lower() in art):
            best = max(best, pts)
    return min(100, 20 + best / 2.5) if best else 20
def chart_only_candidates(charts, pool):
    def in_pool(artist, title):
        return any(base_title(x['title']) == base_title(title) and (artist.lower() in x['artist'].lower() or x['artist'].lower() in artist.lower()) for x in pool)
    out = []
    for c in charts:
        artist, title = split_raw(c['raw'])
        if in_pool(artist, title): continue
        try:
            d = get('https://api.deezer.com/search?q=' + urllib.request.quote(title + ' ' + artist) + '&limit=3')
            hit = next((r for r in d.get('data', []) if base_title(r['title']) == base_title(title)), None)
            if not hit or not hit.get('preview'): continue
            al = get(f"https://api.deezer.com/album/{hit['album']['id']}")
            rd = (al.get('release_date') or '')[:10]
            if not (CUTOFF.isoformat() <= rd <= TODAY.isoformat()): continue
            out.append({'title': hit['title'], 'artist': hit['artist']['name'], 'genre': 'DJ Chart',
                        'releaseDate': rd, 'album': al.get('title', ''), 'deezerId': hit['id'],
                        'preview': hit['preview'], 'rank': hit.get('rank') or 0})
        except Exception:
            continue
        time.sleep(0.2)
    print(f'1001 chart-only candidates: {len(out)}', flush=True)
    return out

# ---------- 3c. External chart signals (Spotify via Kworb, Audius trending) ----------
AUDIUS_GENRE_MAP = {'Dubstep': 'Dubstep', 'Riddim': 'Dubstep', 'Drum & Bass': 'Drum & Bass',
                    'Neurofunk': 'Drum & Bass', 'Future Bass': 'Future Bass',
                    'Hard Techno': 'Techno', 'Halftime': 'Trap',
                    'UK Garage': 'Electronic', 'Breakbeat': 'Electronic',
                    'Future Rave': 'Electronic'}
def fetch_spotify_chart():
    try:
        req = urllib.request.Request('https://kworb.net/spotify/country/global_daily.html',
                                     headers={'User-Agent': 'Mozilla/5.0', 'Accept': 'text/html,*/*'})
        h = urllib.request.urlopen(req, timeout=20).read().decode('utf-8', 'ignore')
    except Exception as e:
        print('spotify chart skip', type(e).__name__, flush=True); return []
    out = []
    for r in re.findall(r'<tr[^>]*>(.*?)</tr>', h, re.S):
        cells = [re.sub(r'<[^>]+>', '', c).strip() for c in re.findall(r'<t[dh][^>]*>(.*?)</t[dh]>', r, re.S)]
        if len(cells) < 3 or not cells[0].isdigit(): continue
        if ' - ' not in cells[2]: continue
        a, t = cells[2].rsplit(' - ', 1)
        out.append({'rank': int(cells[0]), 'artist': a.strip(), 'title': t.strip()})
    print(f'spotify chart: {len(out)} entries', flush=True)
    return out
def fetch_audius_trending():
    out = []
    for genre in sorted(set(AUDIUS_GENRE_MAP.values())):
        try:
            d = get(f'https://discoveryprovider.audius.co/v1/tracks/trending?app_name=Algarhythm&genre={urllib.request.quote(genre)}&limit=20')
            for i, t in enumerate(d.get('data', [])):
                out.append({'rank': i + 1, 'artist': (t.get('user') or {}).get('name', ''), 'title': t.get('title', '')})
        except Exception:
            continue
        time.sleep(0.3)
    print(f'audius trending: {len(out)} entries', flush=True)
    return out
def chart_score_for(t, spotify):
    for c in spotify:
        if base_title(c['title']) == base_title(t['title']) and (c['artist'].lower() in t['artist'].lower() or t['artist'].lower() in c['artist'].lower()):
            return round(15 + 85 * ((200 - min(c['rank'], 200)) / 199))
    return 15
def fetch_soundcloud_chart():
    # Unofficial client_id extracted from SoundCloud's web bundle; may rotate.
    # Backs off on 429 and skips silently if unavailable.
    cid = 'wWpjnJprPZHR7iMxKjkXiVEcOEGPrC6t'
    for attempt in range(3):
        try:
            d = get(f'https://api.soundcloud.com/charts?client_id={cid}&limit=50')
            out = []
            for i, item in enumerate(d.get('collection') or []):
                tr = item.get('track') or item
                out.append({'rank': i + 1, 'artist': (tr.get('user') or {}).get('username', ''), 'title': tr.get('title', '')})
            print(f'soundcloud chart: {len(out)} entries', flush=True)
            return out
        except Exception as e:
            if attempt < 2: time.sleep(20); continue
            print('soundcloud chart skip', type(e).__name__, flush=True); return []
def social_score_for(t, soundcloud, audius):
    for c in soundcloud:
        if base_title(c['title']) == base_title(t['title']) and (c['artist'].lower() in t['artist'].lower() or t['artist'].lower() in c['artist'].lower()):
            return round(45 + 55 * ((101 - min(c['rank'], 100)) / 100))
    for c in audius:
        if base_title(c['title']) == base_title(t['title']) and (c['artist'].lower() in t['artist'].lower() or t['artist'].lower() in c['artist'].lower()):
            return round(45 + 55 * ((21 - min(c['rank'], 20)) / 20))
    return None

# ---------- 3d. Spotify editorial playlists (needs SPOTIFY_CLIENT_ID / SECRET) ----------
SPOTIFY_PLAYLISTS = ['Sub Low', 'Bass Arcade', 'Dubstep Don', 'Trap Mojito', 'Bass Boosted', 'Drum & Bass']
def spotify_token():
    import os, base64
    cid, secret = os.environ.get('SPOTIFY_CLIENT_ID'), os.environ.get('SPOTIFY_CLIENT_SECRET')
    if not cid or not secret: return None
    req = urllib.request.Request('https://accounts.spotify.com/api/token', data=b'grant_type=client_credentials',
                                 headers={'Authorization': 'Basic ' + base64.b64encode(f'{cid}:{secret}'.encode()).decode()})
    try:
        return json.load(urllib.request.urlopen(req, timeout=20))['access_token']
    except Exception as e:
        print('spotify token skip', type(e).__name__, flush=True); return None
def fetch_spotify_playlists():
    tok = spotify_token()
    if not tok: return []
    out = []
    for name in SPOTIFY_PLAYLISTS:
        try:
            req = urllib.request.Request('https://api.spotify.com/v1/search?q=' + urllib.request.quote(name) + '&type=playlist&limit=5',
                                         headers={'Authorization': 'Bearer ' + tok})
            r = json.load(urllib.request.urlopen(req, timeout=20))
            pid = next((p['id'] for p in r.get('playlists', {}).get('items', []) if p and p['name'].lower() == name.lower()), None)
            if not pid: continue
            url = f'https://api.spotify.com/v1/playlists/{pid}/tracks?limit=100'
            while url:
                req = urllib.request.Request(url, headers={'Authorization': 'Bearer ' + tok})
                page = json.load(urllib.request.urlopen(req, timeout=20))
                for item in page.get('items', []):
                    tr = item.get('track') or {}
                    if tr.get('name') and tr.get('artists'):
                        out.append({'rank': len(out) + 1, 'artist': tr['artists'][0]['name'], 'title': tr['name']})
                url = page.get('next')
        except Exception as e:
            print('spotify playlist skip', name, type(e).__name__, flush=True)
    print(f'spotify playlists: {len(out)} tracks across {len(SPOTIFY_PLAYLISTS)} lists', flush=True)
    return out
def playlist_score_for(t, spotify_playlists):
    hits = 0
    for c in spotify_playlists:
        if base_title(c['title']) == base_title(t['title']) and (c['artist'].lower() in t['artist'].lower() or t['artist'].lower() in c['artist'].lower()):
            hits += 1
    if hits >= 2: return 100
    if hits == 1: return 90
    return 15

# ---------- 4. Score + select top N ----------
def score_and_select(pool, n=99, cap=10):
    for x in pool:
        rd = datetime.date.fromisoformat(x['releaseDate'])
        x['dl'] = (rd + datetime.timedelta(days=WINDOW) - TODAY).days
        x['heatRaw'] = x.get('rank') or 0
        x['fresh'] = max(0, min(100, x['dl'] / WINDOW * 100))
        x['playable'] = 100 if x.get('preview') else 60
        x['hype'] = x.get('hype', 20)
    sq = [math.sqrt(x['heatRaw']) for x in pool]; slo, shi = min(sq), max(sq)
    for x in pool: x['heat'] = (math.sqrt(x['heatRaw']) - slo) / (shi - slo) * 100 if shi > slo else 50
    g = defaultdict(list)
    for x in pool: g[x['genre']].append(x)
    for grp in g.values():
        for i, t in enumerate(sorted(grp, key=lambda t: -t['heatRaw'])):
            t['dom'] = (len(grp) - i) / len(grp) * 100
    for x in pool:
        house = x['genre'] in HOUSE_GENRES
        heat = x['heat'] / 1.3 if house else x['heat']
        chart = x.get('chartScore', 15) / 1.3 if house else x.get('chartScore', 15)
        x['score'] = .15 * x['fresh'] + .20 * heat + .25 * x.get('hype', 20) + .10 * chart + .20 * x.get('playlist', 15) + .05 * (x.get('dom') or 50) + .05 * x['playable']
    selected = []
    counts = Counter()
    for grp in g.values():
        for x in sorted(grp, key=lambda t: -t['score'])[:5]:
            selected.append(x); counts[x['genre']] += 1
    for x in sorted([x for x in pool if x not in selected], key=lambda t: -t['score']):
        if len(selected) >= n or counts[x['genre']] >= cap: continue
        selected.append(x); counts[x['genre']] += 1
    if len(selected) < n:  # skewed pool: relax the cap rather than ship a short chart
        for x in sorted([x for x in pool if x not in selected], key=lambda t: -t['score']):
            if len(selected) >= n or counts[x['genre']] >= cap + 4: continue
            selected.append(x); counts[x['genre']] += 1
    return sorted(selected, key=lambda t: -t['score'])[:n]

# ---------- 5. YouTube IDs (carry over, resolve missing) ----------
def first_video(q):
    req = urllib.request.Request('https://www.youtube.com/results?search_query=' + urllib.parse.quote_plus(q), headers={'User-Agent': 'Mozilla/5.0'})
    h = urllib.request.urlopen(req, timeout=20).read().decode('utf-8', 'ignore')
    m = re.search(r'var ytInitialData = (\{.*?\});</script>', h, re.S)
    if not m: return None
    d = json.loads(m.group(1))
    secs = d['contents']['twoColumnSearchResultsRenderer']['primaryContents']['sectionListRenderer']['contents']
    for c in secs:
        for it in c.get('itemSectionRenderer', {}).get('contents', []):
            v = it.get('videoRenderer')
            if v and v.get('videoId'): return v['videoId']
    return None

def main():
    pool = harvest_deezer() + harvest_itunes()
    charts = fetch_1001_charts()
    hype_map = build_hype_map(charts)
    for x in pool: x['hype'] = hype_for(x, hype_map)
    # Chart-only candidates disabled: house-free chart, so 1001 entries only feed hype.
    spotify_chart = fetch_spotify_chart()
    audius_trending = fetch_audius_trending()
    soundcloud_chart = fetch_soundcloud_chart()
    spotify_playlists = fetch_spotify_playlists()
    for x in pool:
        x['playlist'] = playlist_score_for(x, spotify_playlists)
        x['chartScore'] = chart_score_for(x, spotify_chart)
        social = social_score_for(x, soundcloud_chart, audius_trending)
        if social is not None: x['hype'] = max(x.get('hype', 20), social)
    clean, seen = [], set()
    for x in pool:
        if x['genre'] not in GENRES or x['artist'] in BLOCKLIST_ARTISTS: continue
        if any(w in x['title'].lower() for w in BAD_TITLE_WORDS): continue
        try: dt = datetime.date.fromisoformat(x['releaseDate'])
        except ValueError: continue
        if not (CUTOFF <= dt <= TODAY): continue
        if base_title(x['title']) in seen: continue
        seen.add(base_title(x['title']))
        clean.append(x)
    print(f'clean pool: {len(clean)}', flush=True)
    # Score first, then only re-release-check the top candidates (much faster).
    candidates = score_and_select(clean, n=220, cap=20)
    cache = {}
    fresh = []
    for x in candidates:
        if not is_rerelease(x, cache): fresh.append(x)
        time.sleep(0.15)
    print(f'after re-release filter: {len(fresh)} of {len(candidates)} candidates', flush=True)
    if len(fresh) < 99:
        print('ABORT: fewer than 99 fresh tracks - keeping previous chart', file=sys.stderr); sys.exit(1)
    selected = score_and_select(fresh, n=99)
    old_yt = {}
    try:
        for x in json.load(open(f'{ROOT}/tracks.json')):
            if x.get('ytId'): old_yt[(base_title(x['title']), x['artist'].lower())] = x['ytId']
    except Exception: pass
    out = []
    for i, x in enumerate(selected, 1):
        entry = {'id': i, 'title': x['title'], 'artist': x['artist'], 'genre': x['genre'],
                 'releaseDate': x['releaseDate'], 'album': x['album'], 'deezerId': x.get('deezerId'),
                 'preview_url': x.get('preview') or '', 'deezerRank': x.get('rank') or 0, 'hype': round(x.get('hype', 20)), 'chart': round(x.get('chartScore', 15)), 'playlist': round(x.get('playlist', 15))}
        yt = old_yt.get((base_title(x['title']), x['artist'].lower()))
        if yt: entry['ytId'] = yt
        out.append(entry)
    for t in out:
        if t.get('ytId'): continue
        try:
            vid = first_video(t['title'] + ' ' + t['artist'])
            if vid: t['ytId'] = vid
        except Exception: pass
        time.sleep(0.4)
    json.dump(out, open(f'{ROOT}/tracks.json', 'w'), indent=1)
    h = open(f'{ROOT}/index.html', encoding='utf-8').read()
    m = re.search(r'const SEED=(\[.*?\]);', h, re.S)
    if not m: print('ABORT: SEED not found in index.html', file=sys.stderr); sys.exit(1)
    open(f'{ROOT}/index.html', 'w', encoding='utf-8').write(h[:m.start(1)] + json.dumps(out) + h[m.end(1):])
    print(f'DONE: {len(out)} tracks, cutoff {CUTOFF}, with ytId: {sum(1 for x in out if x.get("ytId"))}')

if __name__ == '__main__':
    main()
