#!/usr/bin/env python3
"""THE ALGARHYTHM daily refresh.
Harvests fresh releases (Deezer + iTunes), drops re-releases, scores,
resolves YouTube IDs and re-embeds the Top 99 into index.html.
Run by .github/workflows/daily-refresh.yml every day. Stdlib only."""
import urllib.request, urllib.error, json, re, datetime, time, sys, math, unicodedata, os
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
                                'deezerId': t['id'], 'preview': t.get('preview'), 'rank': t.get('rank') or 0,
                                'duration': t.get('duration')})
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

# ---------- 6. iTunes previews (unsigned, never expire, CORS-friendly) ----------
# Deezer preview URLs are signed and die after ~15 min, and api.deezer.com sends no
# Access-Control-Allow-Origin, so the page cannot re-fetch them in a browser. iTunes
# preview URLs (audio-ssl.itunes.apple.com) are unsigned, send ACAO * and live for
# years, so we bake one per track wherever a strict title+artist match exists.
ITUNES_BENIGN = {'radio', 'edit', 'explicit', 'clean', 'single', 'album', 'version', 'original',
                 'mix', 'remastered', 'remaster', 'deluxe', 'bonus', 'extended'}
ITUNES_BAD = ('karaoke', 'tribute', 'made famous', 'in the style of', 'lullaby', '8-bit', '8 bit', 'cover version')

def _norm(s):
    s = unicodedata.normalize('NFKD', s or '').encode('ascii', 'ignore').decode().lower()
    return ' '.join(re.sub(r'[^a-z0-9 ]', ' ', s).split())

def _title_parts(title):
    """'Money, Cash, Hoes (Radio Edit)' -> ('money cash hoes', {'radio','edit'})"""
    t = (title or '').lower()
    suffix = set()
    for m in re.finditer(r'[\(\[]([^\)\]]*)[\)\]]', t):
        inner = m.group(1).strip()
        if re.match(r'^(feat\.?|ft\.?|featuring|with)\b', inner): continue  # featured-artist tags are not a version
        suffix |= set(_norm(inner).split())
    base = re.sub(r'[\(\[]([^\)\]]*)[\)\]]', ' ', t)
    base = re.sub(r'\b(feat\.?|ft\.?|featuring)\b.*$', ' ', base)
    return _norm(base), suffix

def _artist_tokens(s):
    s = re.sub(r'\b(feat\.?|ft\.?|featuring|with)\b.*$', ' ', (s or '').lower())
    return set(_norm(s).split()) - {'the', 'and'}

def itunes_match_score(seed_title, seed_artist, seed_date, cand):
    """None = reject, higher = better. Hard gates: same base title, same artist, same version tag."""
    tn = cand.get('trackName') or ''
    if any(w in tn.lower() for w in ITUNES_BAD): return None
    sb, ss = _title_parts(seed_title)
    xb, xs = _title_parts(tn)
    if not sb or xb != sb: return None
    sa, xa = _artist_tokens(seed_artist), _artist_tokens(cand.get('artistName') or '')
    if not sa or not xa or not (sa <= xa or xa <= sa): return None
    if ss - ITUNES_BENIGN:            # seed names a specific version (remix, VIP, edit...)
        if not ss <= xs: return None
        if xs - ss - ITUNES_BENIGN: return None
    elif xs - ITUNES_BENIGN:          # seed is the plain version; don't match a remix/instrumental
        return None
    score = 0
    if xs == ss: score += 3
    if sa == xa: score += 1
    try:
        dd = abs((datetime.date.fromisoformat((cand.get('releaseDate') or '')[:10]) - seed_date).days)
        score += 4 if dd <= 99 else (1 if dd <= 400 else -2)
    except Exception:
        pass
    if base_title(cand.get('collectionName') or '') == base_title(seed_title): score += 1
    return score

def find_itunes_preview(title, artist, release_date):
    try: sd = datetime.date.fromisoformat(release_date)
    except Exception: sd = TODAY
    url = 'https://itunes.apple.com/search?term=' + urllib.parse.quote_plus(title + ' ' + artist) + '&entity=song&limit=25&country=US'
    d = None
    for attempt in range(4):
        try:
            req = urllib.request.Request(url, headers={'User-Agent': 'Mozilla/5.0', 'Accept': 'application/json'})
            d = json.load(urllib.request.urlopen(req, timeout=20)); break
        except urllib.error.HTTPError as e:
            if e.code in (403, 429) and attempt < 3:      # iTunes rate limit: 403 and 429 both mean 'slow down'
                time.sleep(20 * (attempt + 1)); continue
            return None
        except Exception:
            if attempt < 3: time.sleep(5); continue
            return None
    if not d: return None
    best = None
    for x in d.get('results', []):
        if not x.get('previewUrl'): continue
        sc = itunes_match_score(title, artist, sd, x)
        if sc is None: continue
        if best is None or sc > best[0]: best = (sc, x['previewUrl'])
    return best[1] if best else None

# ---------- 7. SoundCloud permalinks (full-track playback via the SC widget) ----------
# The page plays full tracks through SoundCloud's official Widget API (keyless, browser-side).
# Finding the permalink happens here at build time. Two ways in:
#   a) SOUNDCLOUD_CLIENT_ID + SOUNDCLOUD_CLIENT_SECRET (GitHub secrets) -> OAuth client-credentials
#      token -> api.soundcloud.com v1  (what new SoundCloud API apps use)
#   b) otherwise: the expiring public web client_id scraped from soundcloud.com -> api-v2 search
SC_BENIGN = {'original', 'mix', 'extended', 'radio', 'edit', 'explicit', 'clean', 'remastered', 'remaster', 'album', 'single'}
SC_REJECT = {'remix', 'bootleg', 'mashup', 'edit', 'flip', 'cover', 'vip', 'sped', 'slowed', 'nightcore', 'reverb',
             'unreleased', 'teaser', 'snippet', 'preview', 'instrumental', 'karaoke', 'rework', 'refix', 'remake'}
_sc_cid = {'v': None, 't': 0.0}
_sc_tok = {'v': None, 'r': None, 'exp': 0.0}

def sc_oauth_token(force=False):
    # OAuth 2.1 per the SoundCloud API guide: client_credentials via HTTP Basic only; access tokens last ~1h;
    # refresh tokens are single-use; client_credentials exchanges are rate-limited (50/12h per app, 30/h per IP),
    # so renew with the refresh_token grant first and cache the result.
    cid = os.environ.get('SOUNDCLOUD_CLIENT_ID'); csec = os.environ.get('SOUNDCLOUD_CLIENT_SECRET')
    if not (cid and csec): return None
    if not force and _sc_tok['v'] and time.time() < _sc_tok['exp'] - 120: return _sc_tok['v']
    import base64
    def exchange(form, basic):
        h = {'Content-Type': 'application/x-www-form-urlencoded', 'Accept': 'application/json; charset=utf-8'}
        if basic: h['Authorization'] = 'Basic ' + base64.b64encode((cid + ':' + csec).encode()).decode()
        req = urllib.request.Request('https://secure.soundcloud.com/oauth/token', data=form.encode(), headers=h)
        return json.load(urllib.request.urlopen(req, timeout=25))
    j = None
    if _sc_tok.get('r'):
        try:
            j = exchange(urllib.parse.urlencode({'grant_type': 'refresh_token', 'client_id': cid, 'client_secret': csec, 'refresh_token': _sc_tok['r']}), basic=False)
        except Exception:
            j = None          # single-use refresh token already spent -> fall back to one client_credentials exchange
    if not j:
        j = exchange('grant_type=client_credentials', basic=True)
    _sc_tok['v'] = j['access_token']; _sc_tok['r'] = j.get('refresh_token') or _sc_tok.get('r')
    _sc_tok['exp'] = time.time() + j.get('expires_in', 3600)
    return _sc_tok['v']

def sc_client_id(force=False):
    # NB: the public web client_id (scraped from soundcloud.com), NOT SOUNDCLOUD_CLIENT_ID - API-app client ids
    # get a 403 from api-v2. The env credentials are only used for the OAuth v1 path below.
    if not force and _sc_cid['v'] and time.time() - _sc_cid['t'] < 1800: return _sc_cid['v']
    req = urllib.request.Request('https://soundcloud.com/search?q=music', headers={'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/126 Safari/537.36'})
    h = urllib.request.urlopen(req, timeout=25).read().decode('utf-8', 'ignore')
    m = re.search(r'"hydratable"\s*:\s*"apiClient"\s*,\s*"data"\s*:\s*\{[^{}]*"id"\s*:\s*"([A-Za-z0-9]{16,64})"', h)
    if not m: raise RuntimeError('no soundcloud client_id in page')
    _sc_cid['v'] = m.group(1); _sc_cid['t'] = time.time()
    return _sc_cid['v']

def sc_search(q, limit=10):
    for attempt in range(2):                       # 1) api-v2 with the public web client_id: best relevance (what soundcloud.com itself uses)
        try:
            cid = sc_client_id(force=attempt > 0)
            url = 'https://api-v2.soundcloud.com/search/tracks?q=' + urllib.parse.quote_plus(q) + '&client_id=' + cid + '&limit=%d&app_locale=en' % limit
            req = urllib.request.Request(url, headers={'User-Agent': 'Mozilla/5.0', 'Accept': 'application/json'})
            return json.load(urllib.request.urlopen(req, timeout=25)).get('collection', [])
        except urllib.error.HTTPError as e:
            if e.code in (401, 403) and attempt == 0: continue   # expired client_id -> re-scrape once
            break
        except Exception: break
    force_tok = False
    for attempt in range(4):                       # 2) official API (OAuth) per the OpenAPI spec: /tracks?q= with access=playable + linked_partitioning, 429 backoff
        tok = None
        try: tok = sc_oauth_token(force=force_tok)
        except Exception: tok = None
        if not tok: break
        url = ('https://api.soundcloud.com/tracks?q=' + urllib.parse.quote_plus(q)
               + '&access=playable&limit=%d&linked_partitioning=true' % limit)
        try:
            req = urllib.request.Request(url, headers={'Authorization': 'OAuth ' + tok, 'Accept': 'application/json; charset=utf-8', 'User-Agent': 'Mozilla/5.0'})
            d = json.load(urllib.request.urlopen(req, timeout=25))
            return d.get('collection', []) if isinstance(d, dict) else d
        except urllib.error.HTTPError as e:
            if e.code == 401 and attempt == 0: force_tok = True; continue        # token rejected -> renew once
            if e.code == 429 and attempt < 3: time.sleep(2 ** attempt); continue  # rate limited -> exponential backoff
            break
        except Exception: break
    return []

def _sc_date(s):
    s = (s or '').strip()
    if not s: return None
    try: return datetime.date.fromisoformat(s[:10])           # 2026-12-04T...
    except Exception: pass
    try: return datetime.datetime.strptime(s[:10], '%Y/%m/%d').date()   # 2026/12/04 15:00:33 +0000 (v1 API)
    except Exception: return None

def sc_match_score(seed_title, seed_artist, seed_dur, cand, seed_date=None):
    """None = reject, higher = better. Gates: streamable, full length, same title + version, same artist."""
    if not cand.get('streamable'): return None
    if (cand.get('embeddable_by') or 'all') == 'none': return None
    if cand.get('access') not in (None, 'playable'): return None   # spec: playable | preview | blocked
    dur = (cand.get('duration') or 0) / 1000.0          # playable length (SNIP tracks report 30s here)
    if dur < 60: return None
    tn = cand.get('title') or ''
    sb, ss = _title_parts(seed_title)
    xb, xs = _title_parts(tn)
    sb_t, xb_t = sb.split(), xb.split()
    if not sb_t or not xb_t: return None
    exact = (xb == sb)
    if not exact and xb_t[-len(sb_t):] != sb_t: return None   # 'Artist - Title' prefix allowed, nothing else
    ctoks = set(_norm(tn).split())
    if (ctoks & SC_REJECT) - set(_norm(seed_title).split()): return None
    if ss - SC_BENIGN:
        if not ss <= xs or (xs - ss - SC_BENIGN): return None
    elif xs - SC_BENIGN: return None
    dur_ok = bool(seed_dur) and abs(dur - seed_dur) <= max(6, seed_dur * 0.06)
    # artist evidence: uploader name, the 'Artist - ' prefix, or the version tag (e.g. '(Brennan Heart Remix)')
    # -- plain title words do NOT count (else 'Sophie' by anyone matches SOPHIE)
    user = set(_norm(((cand.get('user') or {}).get('username')) or '').split())
    prefix = set(_norm(re.split(r'\s+[-–—]\s+', tn, 1)[0]).split()) if re.search(r'\s+[-–—]\s+', tn) else set()
    artist = _artist_tokens(seed_artist)
    artist_ok = bool(artist) and artist <= (user | prefix | xs)
    if not artist_ok:
        # no artist evidence: only accept an exact title with matching length uploaded around the release date
        cd = _sc_date(cand.get('release_date')) or _sc_date(cand.get('display_date')) or _sc_date(cand.get('release')) or _sc_date(cand.get('created_at'))
        date_ok = bool(seed_date and cd) and abs((cd - seed_date).days) <= 120
        if not (exact and dur_ok and date_ok): return None
    # a length mismatch is fine for extended mixes, otherwise it is usually a different recording
    if seed_dur and not dur_ok and 'extended' not in xs: return None
    score = 0
    if exact: score += 3
    if artist_ok: score += 3
    if artist <= user: score += 2
    if dur_ok: score += 3
    if (cand.get('user') or {}).get('verified'): score += 1
    score += min(4, math.log10((cand.get('playback_count') or 0) + 1))
    return score

def find_soundcloud_track(title, artist, duration=None, release_date=None):
    try: res = sc_search(title + ' ' + artist, limit=10)
    except Exception: return None
    sd = _sc_date(release_date)
    best = None
    for x in res:
        sc = sc_match_score(title, artist, duration, x, sd)
        if sc is None: continue
        if best is None or sc > best[0]: best = (sc, x)
    if not best: return None
    x = best[1]
    return {'url': (x.get('permalink_url') or '').split('?')[0], 'dur': int(x.get('duration') or 0), 'id': x.get('id'),
            'score': round(best[0], 2), 'title': x.get('title'), 'user': (x.get('user') or {}).get('username')}

# ---------- 8. Vote counts from the Cloudflare Worker ----------
# The page posts one-click hat tips / shoes to worker/vote-worker.js (KV), which also serves
# GET /votes -> { "<title>|<artist>": {t, s} }. Set the repo variable VOTE_WORKER_URL to bake them into
# the seed; the page also fetches them live, so this is a fallback / keeps order stable offline.
def vote_key(title, artist): return (title + '|' + artist).lower()

def fetch_vote_counts():
    url = (os.environ.get('VOTE_WORKER_URL') or '').rstrip('/')
    if not url: return {}
    try:
        req = urllib.request.Request(url + '/votes', headers={'User-Agent': 'algarhythm', 'Accept': 'application/json'})
        data = json.load(urllib.request.urlopen(req, timeout=25))
    except Exception:
        return {}
    return {str(k).lower(): {'tips': int((v or {}).get('t', 0)), 'shoes': int((v or {}).get('s', 0))} for k, v in (data or {}).items()}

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
    old_itunes = {}
    old_sc = {}
    try:
        for x in json.load(open(f'{ROOT}/tracks.json')):
            if x.get('ytId'): old_yt[(base_title(x['title']), x['artist'].lower())] = x['ytId']
            if x.get('itunes_preview'): old_itunes[(base_title(x['title']), x['artist'].lower())] = x['itunes_preview']
            if x.get('sc_url'): old_sc[(base_title(x['title']), x['artist'].lower())] = (x['sc_url'], x.get('sc_dur') or 0)
    except Exception: pass
    out = []
    for i, x in enumerate(selected, 1):
        entry = {'id': i, 'title': x['title'], 'artist': x['artist'], 'genre': x['genre'],
                 'releaseDate': x['releaseDate'], 'album': x['album'], 'deezerId': x.get('deezerId'),
                 'preview_url': x.get('preview') or '', 'deezerRank': x.get('rank') or 0, 'hype': round(x.get('hype', 20)), 'chart': round(x.get('chartScore', 15)), 'playlist': round(x.get('playlist', 15))}
        yt = old_yt.get((base_title(x['title']), x['artist'].lower()))
        if yt: entry['ytId'] = yt
        if (x.get('preview') or '').startswith('https://audio-ssl.itunes.apple.com/'):
            entry['itunes_preview'] = x['preview']   # straight from the iTunes harvest, no extra lookup
        out.append(entry)
    for t in out:
        if t.get('ytId'): continue
        try:
            vid = first_video(t['title'] + ' ' + t['artist'])
            if vid: t['ytId'] = vid
        except Exception: pass
        time.sleep(0.4)
    for t in out:
        if t.get('itunes_preview'): continue
        prev = old_itunes.get((base_title(t['title']), t['artist'].lower()))
        if prev: t['itunes_preview'] = prev; continue
        try:
            u = find_itunes_preview(t['title'], t['artist'], t['releaseDate'])
            if u: t['itunes_preview'] = u
        except Exception: pass
        time.sleep(1.2)   # iTunes rate-limits hard above ~1 request/sec
    for t, x in zip(out, selected):
        if t.get('sc_url'): continue
        prev = old_sc.get((base_title(t['title']), t['artist'].lower()))
        if prev: t['sc_url'], t['sc_dur'] = prev; continue
        try:
            m = find_soundcloud_track(t['title'], t['artist'], x.get('duration'), t['releaseDate'])
            if m and m.get('url'): t['sc_url'] = m['url']; t['sc_dur'] = m['dur']
        except Exception: pass
        time.sleep(0.25)
    votes = fetch_vote_counts()
    for t in out:
        v = votes.get(vote_key(t['title'], t['artist']))
        if v:
            if v['tips']: t['tips'] = v['tips']
            if v['shoes']: t['shoes'] = v['shoes']
    print(f'worker votes: {sum(1 for t in out if t.get("tips"))} tipped, {sum(1 for t in out if t.get("shoes"))} shoed', flush=True)
    json.dump(out, open(f'{ROOT}/tracks.json', 'w'), indent=1)
    h = open(f'{ROOT}/index.html', encoding='utf-8').read()
    m = re.search(r'const SEED=(\[.*?\]);', h, re.S)
    if not m: print('ABORT: SEED not found in index.html', file=sys.stderr); sys.exit(1)
    open(f'{ROOT}/index.html', 'w', encoding='utf-8').write(h[:m.start(1)] + json.dumps(out) + h[m.end(1):])
    print(f'DONE: {len(out)} tracks, cutoff {CUTOFF}, with ytId: {sum(1 for x in out if x.get("ytId"))}, with itunes_preview: {sum(1 for x in out if x.get("itunes_preview"))}, with sc_url: {sum(1 for x in out if x.get("sc_url"))}')

if __name__ == '__main__':
    main()
