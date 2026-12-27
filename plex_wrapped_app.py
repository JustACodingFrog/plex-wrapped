import base64
import ctypes
import html
import json
import sys
import tempfile
import threading
import time
import tkinter as tk
import urllib.parse
import urllib.request
import uuid
import webbrowser
from collections import Counter
from datetime import datetime
from pathlib import Path
from tkinter import messagebox, ttk

try:
    import webview
    HAS_WEBVIEW = True
except ImportError:
    HAS_WEBVIEW = False

APP_TITLE = "Plex Wrapped"
PLEX_YELLOW = "#e5a00d"
PLEX_YELLOW_HOVER = "#f5b82e"
PLEX_CLIENT_ID = str(uuid.uuid4())
PLEX_HEADERS = {
    "Accept": "application/json",
    "X-Plex-Product": APP_TITLE,
    "X-Plex-Client-Identifier": PLEX_CLIENT_ID,
}


class WrappedAPI:
    def __init__(self, get_window, get_html, get_filename):
        self._get_window = get_window
        self._get_html = get_html
        self._get_filename = get_filename

    def save_html(self):
        win = self._get_window()
        html_doc = self._get_html()
        if not win or not html_doc:
            return {"ok": False}
        result = win.create_file_dialog(
            webview.SAVE_DIALOG,
            save_filename=self._get_filename(),
            file_types=("HTML Files (*.html)", "All files (*.*)"),
        )
        if not result:
            return {"ok": False}
        path = result if isinstance(result, str) else result[0]
        Path(path).write_text(html_doc, encoding="utf-8")
        return {"ok": True, "path": path}


def write_temp_html(html_doc):
    """Write HTML to a temp file and return its file:// URI to avoid WinForms load_html COM errors."""
    tmp = tempfile.NamedTemporaryFile(
        mode="w", suffix=".html", encoding="utf-8", delete=False
    )
    tmp.write(html_doc)
    tmp.close()
    return Path(tmp.name).resolve().as_uri()


def apply_windows_titlebar(window_title, icon_path):
    """Turn the Windows 10/11 title bar dark and apply plex_wrapped.ico to the pywebview window."""
    if sys.platform != "win32":
        return
    try:
        hwnd = 0
        for _ in range(40):
            hwnd = ctypes.windll.user32.FindWindowW(None, window_title)
            if hwnd:
                break
            time.sleep(0.05)
        if not hwnd:
            return

        dark = ctypes.c_int(1)
        ctypes.windll.dwmapi.DwmSetWindowAttribute(
            hwnd, 20, ctypes.byref(dark), ctypes.sizeof(dark)
        )

        if icon_path and Path(icon_path).exists():
            hicon = ctypes.windll.user32.LoadImageW(
                None, str(icon_path), 1, 0, 0, 0x0010 | 0x0040
            )
            if hicon:
                ctypes.windll.user32.SendMessageW(hwnd, 0x0080, 0, hicon)
                ctypes.windll.user32.SendMessageW(hwnd, 0x0080, 1, hicon)
    except Exception:
        pass


def fetch_image_data_uri(url, headers=None, timeout=8):
    """Download an image and return a base64 data URI so the HTML stays self-contained."""
    if not url:
        return None
    try:
        req = urllib.request.Request(url, headers=headers or {})
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            ctype = resp.headers.get("Content-Type", "image/jpeg").split(";")[0]
            data = resp.read()
        if not data:
            return None
        b64 = base64.b64encode(data).decode("ascii")
        return f"data:{ctype};base64,{b64}"
    except Exception:
        return None


def render_list(items, is_pair=False):
    if not items:
        return "<div class='row'><div class='info'><div class='main'>No data</div></div></div>"
    rows = []
    for i, (label, count) in enumerate(items, 1):
        if is_pair:
            t, s = html.escape(str(label[0])), html.escape(str(label[1]))
            body = f"<div class='main'>{t}</div><div class='sub'>{s}</div>"
        else:
            body = f"<div class='main'>{html.escape(str(label))}</div>"
        rows.append(
            f"<div class='row'><span class='rank'>{i}</span>"
            f"<div class='info'>{body}</div>"
            f"<span class='count'>{count}</span></div>"
        )
    return "\n".join(rows)


def build_html_doc(username, year, slides):
    plex_logo_svg = (
        f"<div class='logo'>"
        f"<span class='logo-plex'>Plex</span>"
        f"<svg width='18' height='22' viewBox='0 0 18 22' fill='none'>"
        f"<path d='M2 1L10.5 11L2 21H7.5L16 11L7.5 1H2Z' fill='{PLEX_YELLOW}'/>"
        f"</svg>"
        f"<span class='logo-wrapped'>Wrapped</span>"
        f"</div>"
    )
    slides[0] = (slides[0][0], plex_logo_svg + slides[0][1])

    slide_html = "\n".join(
        f"<div class='slide{' active' if i == 0 else ''}' data-bg='{bg}'>{content}</div>"
        for i, (bg, content) in enumerate(slides)
    )

    return f"""<!DOCTYPE html>
<html lang="en"><head><meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>{APP_TITLE} · {html.escape(username)}</title>
<style>
  * {{ box-sizing: border-box; margin: 0; padding: 0; }}
  body {{ font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif;
    background: #0d0d12; color: #fff; height: 100vh; display: flex; align-items: center; justify-content: center; overflow: hidden; }}
  .card {{ width: min(96vw, 430px); height: min(94vh, 720px); border-radius: 24px; padding: 24px 22px;
    display: flex; flex-direction: column; justify-content: space-between; box-shadow: 0 24px 60px rgba(0,0,0,0.6); transition: background 0.4s ease; }}
  .bars {{ display: flex; gap: 5px; margin-bottom: 14px; }}
  .bar {{ flex: 1; height: 4px; border-radius: 99px; background: rgba(255,255,255,0.28); }}
  .bar.active {{ background: {PLEX_YELLOW}; }}
  .slide {{ display: none; flex: 1; flex-direction: column; justify-content: center; gap: 14px; overflow: hidden; }}
  .slide.active {{ display: flex; }}
  .logo {{ display: flex; align-items: center; gap: 5px; margin-bottom: 4px; }}
  .logo-plex {{ font-size: 28px; font-weight: 800; letter-spacing: -0.03em; color: #fff; }}
  .logo-wrapped {{ font-size: 26px; font-weight: 300; letter-spacing: -0.02em; color: {PLEX_YELLOW}; }}
  .eyebrow {{ text-transform: uppercase; letter-spacing: 0.14em; font-size: 11px; opacity: 0.9; font-weight: 700; }}
  h1 {{ font-size: 36px; line-height: 1.06; font-weight: 900; }}
  h2 {{ font-size: 26px; line-height: 1.12; font-weight: 800; }}
  .hero-art {{ width: 170px; height: 170px; object-fit: cover; border-radius: 16px;
    box-shadow: 0 14px 34px rgba(0,0,0,0.55); border: 2px solid rgba(255,255,255,0.16); align-self: center; margin: 6px 0; }}
  .hero-poster {{ width: 155px; height: 225px; object-fit: cover; border-radius: 14px;
    box-shadow: 0 14px 34px rgba(0,0,0,0.55); border: 2px solid rgba(255,255,255,0.16); align-self: center; margin: 4px 0; }}
  .center {{ text-align: center; }}
  .desc {{ font-size: 14px; opacity: 0.92; line-height: 1.45; }}
  .list {{ display: flex; flex-direction: column; gap: 8px; }}
  .row {{ display: flex; align-items: center; gap: 12px; background: rgba(0,0,0,0.28); padding: 9px 12px; border-radius: 12px; }}
  .rank {{ font-size: 17px; font-weight: 900; width: 20px; color: {PLEX_YELLOW}; }}
  .info {{ flex: 1; min-width: 0; }}
  .main {{ font-size: 14px; font-weight: 700; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }}
  .sub {{ font-size: 12px; opacity: 0.8; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }}
  .count {{ font-size: 13px; font-weight: 700; opacity: 0.88; }}
  .nav {{ display: flex; justify-content: space-between; align-items: center; gap: 8px; margin-top: 14px; }}
  button {{ background: rgba(255,255,255,0.18); border: none; color: #fff; padding: 9px 16px; border-radius: 99px; font-weight: 700; cursor: pointer; font-size: 13px; }}
  button:hover {{ background: rgba(255,255,255,0.32); }}
  .save-btn {{ background: rgba(229,160,13,0.22); color: {PLEX_YELLOW}; }}
  .save-btn:hover {{ background: rgba(229,160,13,0.36); }}
</style></head>
<body><div class="card" id="card"><div class="bars" id="bars"></div>{slide_html}
<div class="nav">
  <button onclick="move(-1)">Prev</button>
  <span id="counter" style="font-size:13px;font-weight:700;"></span>
  <button class="save-btn" id="saveBtn" onclick="saveHtml()">Save</button>
  <button onclick="move(1)">Next</button>
</div>
</div><script>
  const slides = [...document.querySelectorAll('.slide')], card = document.getElementById('card'),
    bars = document.getElementById('bars'), counter = document.getElementById('counter');
  let idx = 0;
  slides.forEach(() => {{ const b = document.createElement('div'); b.className = 'bar'; bars.appendChild(b); }});
  function show(n) {{
    idx = (n + slides.length) % slides.length;
    slides.forEach((s, i) => s.classList.toggle('active', i === idx));
    [...bars.children].forEach((b, i) => b.classList.toggle('active', i <= idx));
    card.style.background = slides[idx].dataset.bg;
    counter.textContent = `${{idx + 1}} / ${{slides.length}}`;
  }}
  function move(step) {{ show(idx + step); }}
  async function saveHtml() {{
    if (window.pywebview && window.pywebview.api) {{
      await window.pywebview.api.save_html();
    }}
  }}
  document.addEventListener('keydown', e => {{ if (e.key === 'ArrowRight') move(1); if (e.key === 'ArrowLeft') move(-1); }});
  window.addEventListener('pywebviewready', () => {{
    const sb = document.getElementById('saveBtn');
    if (sb) sb.style.display = 'inline-block';
  }});
  show(0);
</script></body></html>"""


def build_wrapped_tautulli(base_url, api_key, username, year, min_seconds, include_types):
    base_url = base_url.strip().rstrip("/")
    if base_url.endswith("/home"):
        base_url = base_url[:-5]
    api_key = api_key.strip()

    media_param = ",".join(include_types)
    url = (
        f"{base_url}/api/v2?apikey={api_key}"
        f"&cmd=get_history&media_type={media_param}&user={username.strip()}&length=25000"
    )
    with urllib.request.urlopen(url, timeout=30) as resp:
        raw = json.loads(resp.read().decode())

    if raw.get("response", {}).get("result") != "success":
        raise ValueError(raw.get("response", {}).get("message", "Tautulli API error"))

    data = raw["response"]["data"].get("data", [])
    music_plays, tv_plays, movie_plays = [], [], []
    for item in data:
        started = item.get("started")
        if not started:
            continue
        dt = datetime.fromtimestamp(started)
        dur = item.get("play_duration", 0)
        if dt.year != year or dur < min_seconds:
            continue
        item["_dt"] = dt
        mtype = item.get("media_type")
        if mtype == "track":
            music_plays.append(item)
        elif mtype == "episode":
            tv_plays.append(item)
        elif mtype == "movie":
            movie_plays.append(item)

    all_plays = music_plays + tv_plays + movie_plays
    if not all_plays:
        raise ValueError(f"No matching history found for '{username}' in {year}.")

    def tautulli_img(thumb_path, w=320, h=320):
        if not thumb_path:
            return None
        q = urllib.parse.quote(thumb_path, safe="")
        return fetch_image_data_uri(
            f"{base_url}/pms_image_proxy?apikey={api_key}&img={q}&width={w}&height={h}"
        )

    total_hours = round(sum(p.get("play_duration", 0) for p in all_plays) / 3600, 1)
    hour_counts = Counter(p["_dt"].hour for p in all_plays)
    day_counts = Counter(p["_dt"].strftime("%B %d, %Y") for p in all_plays)
    device_counts = Counter(p.get("player") or p.get("platform") or "Unknown" for p in all_plays)

    peak_hr, peak_hr_cnt = hour_counts.most_common(1)[0]
    peak_hr_label = datetime.strptime(str(peak_hr), "%H").strftime("%I %p").lstrip("0")
    binge_day, binge_day_cnt = day_counts.most_common(1)[0]

    slides = [(
        "linear-gradient(145deg, #2b220d, #121218)",
        f"<div class='eyebrow' style='color:{PLEX_YELLOW}'>Tautulli Detailed Recap · {year}</div>"
        f"<h1>{html.escape(username)}'s<br>Year in Media</h1>"
        f"<p class='desc'><strong>{total_hours:,} total hours</strong> across "
        f"<strong>{len(all_plays):,} plays</strong> logged in Tautulli.</p>"
    )]

    if music_plays:
        m_min = round(sum(p.get("play_duration", 0) for p in music_plays) / 60)
        artist_c = Counter(p.get("grandparent_title") or "Unknown" for p in music_plays)
        track_c = Counter((p.get("title") or "Unknown", p.get("grandparent_title") or "Unknown") for p in music_plays)
        album_c = Counter((p.get("parent_title") or "Unknown", p.get("grandparent_title") or "Unknown") for p in music_plays)
        top_track_key, top_track_cnt = track_c.most_common(1)[0]
        top_track_item = next(p for p in music_plays if p.get("title") == top_track_key[0] and p.get("grandparent_title") == top_track_key[1])
        art_uri = tautulli_img(top_track_item.get("thumb"), 320, 320)
        img_tag = f"<img class='hero-art' src='{art_uri}'>" if art_uri else ""

        slides.append((
            "linear-gradient(145deg, #4c1d95, #1e1b4b)",
            f"<div class='eyebrow center'>Your #1 Track · {m_min:,} Music Mins</div>"
            f"{img_tag}"
            f"<h2 class='center'>{html.escape(top_track_key[0])}</h2>"
            f"<p class='desc center'>by <strong>{html.escape(top_track_key[1])}</strong><br>{top_track_cnt:,} plays</p>"
        ))
        slides.append((
            "linear-gradient(145deg, #6c2bd9, #1f1147)",
            f"<div class='eyebrow'>Music · Top Artists</div>"
            f"<h2>Who Ran Your Speakers</h2><div class='list'>{render_list(artist_c.most_common(5))}</div>"
        ))
        slides.append((
            "linear-gradient(145deg, #ea580c, #431407)",
            f"<div class='eyebrow'>Music · Top Albums</div>"
            f"<h2>Front to Back</h2><div class='list'>{render_list(album_c.most_common(5), True)}</div>"
        ))

    if tv_plays:
        tv_hrs = round(sum(p.get("play_duration", 0) for p in tv_plays) / 3600, 1)
        show_c = Counter(p.get("grandparent_title") or "Unknown" for p in tv_plays)
        top_show, top_show_cnt = show_c.most_common(1)[0]
        show_item = next(p for p in tv_plays if p.get("grandparent_title") == top_show)
        poster_uri = tautulli_img(show_item.get("grandparent_thumb") or show_item.get("thumb"), 260, 390)
        img_tag = f"<img class='hero-poster' src='{poster_uri}'>" if poster_uri else ""

        slides.append((
            "linear-gradient(145deg, #0369a1, #082f49)",
            f"<div class='eyebrow center'>Your #1 Show · {tv_hrs:,} TV Hours</div>"
            f"{img_tag}"
            f"<h2 class='center'>{html.escape(top_show)}</h2>"
            f"<p class='desc center'>{top_show_cnt:,} episodes watched</p>"
        ))
        slides.append((
            "linear-gradient(145deg, #0284c7, #082f49)",
            f"<div class='eyebrow'>TV Shows</div>"
            f"<h2>Most Binged</h2><div class='list'>{render_list(show_c.most_common(5))}</div>"
        ))

    if movie_plays:
        mv_hrs = round(sum(p.get("play_duration", 0) for p in movie_plays) / 3600, 1)
        movie_c = Counter(p.get("title") or "Unknown" for p in movie_plays)
        top_mv, top_mv_cnt = movie_c.most_common(1)[0]
        mv_item = next(p for p in movie_plays if p.get("title") == top_mv)
        poster_uri = tautulli_img(mv_item.get("thumb"), 260, 390)
        img_tag = f"<img class='hero-poster' src='{poster_uri}'>" if poster_uri else ""

        slides.append((
            "linear-gradient(145deg, #be123c, #4c0519)",
            f"<div class='eyebrow center'>Movies · {mv_hrs:,} Hours</div>"
            f"{img_tag}"
            f"<h2 class='center'>{html.escape(top_mv)}</h2>"
            f"<p class='desc center'>Top film ({top_mv_cnt} watch{'es' if top_mv_cnt != 1 else ''})</p>"
        ))
        slides.append((
            "linear-gradient(145deg, #e11d48, #4c0519)",
            f"<div class='eyebrow'>Movies ({len(movie_plays)} watches)</div>"
            f"<h2>Top Films</h2><div class='list'>{render_list(movie_c.most_common(5))}</div>"
        ))

    slides.append((
        "linear-gradient(145deg, #be185d, #312e81)",
        f"<div class='eyebrow'>Habits & Devices</div>"
        f"<h2>Peak Hour: {peak_hr_label}</h2>"
        f"<p class='desc'><strong>{peak_hr_cnt:,} plays</strong> in that hour.<br>"
        f"Biggest day: <strong>{binge_day}</strong> ({binge_day_cnt:,} plays).</p>"
        f"<div class='list'>{render_list(device_counts.most_common(3))}</div>"
    ))

    return build_html_doc(username, year, slides)


def build_wrapped_plex_direct(username, token, year, include_types):
    res_req = urllib.request.Request(
        "https://plex.tv/api/v2/resources?includeHttps=1",
        headers={**PLEX_HEADERS, "X-Plex-Token": token},
    )
    with urllib.request.urlopen(res_req, timeout=15) as resp:
        resources = json.loads(resp.read().decode())

    servers = [r for r in resources if r.get("provides") == "server" and r.get("owned")]
    if not servers:
        raise ValueError("No owned Plex server found on this account.")

    server = servers[0]
    conns = sorted(server.get("connections", []), key=lambda c: not c.get("local", False))
    if not conns:
        raise ValueError("No reachable connections found for your Plex server.")
    base_url = conns[0]["uri"].rstrip("/")
    srv_token = server.get("accessToken") or token
    plex_hdrs = {**PLEX_HEADERS, "X-Plex-Token": srv_token}

    def plex_img(thumb):
        if not thumb:
            return None
        return fetch_image_data_uri(f"{base_url}{thumb}?X-Plex-Token={srv_token}")

    sec_req = urllib.request.Request(f"{base_url}/library/sections", headers=plex_hdrs)
    with urllib.request.urlopen(sec_req, timeout=15) as resp:
        sections = json.loads(resp.read().decode()).get("MediaContainer", {}).get("Directory", [])

    tracks, artist_c, shows, movies = [], Counter(), [], []
    total_plays = 0

    for sec in sections:
        stype, key = sec.get("type"), sec.get("key")
        if stype == "artist" and "track" in include_types:
            u = f"{base_url}/library/sections/{key}/all?type=10"
            with urllib.request.urlopen(urllib.request.Request(u, headers=plex_hdrs), timeout=30) as r:
                items = json.loads(r.read().decode()).get("MediaContainer", {}).get("Metadata", [])
            for it in items:
                vc = it.get("viewCount", 0)
                if vc > 0:
                    total_plays += vc
                    artist = it.get("grandparentTitle") or "Unknown"
                    tracks.append(((it.get("title") or "Unknown", artist), vc, it.get("thumb") or it.get("parentThumb")))
                    artist_c[artist] += vc
        elif stype == "show" and "episode" in include_types:
            u = f"{base_url}/library/sections/{key}/all"
            with urllib.request.urlopen(urllib.request.Request(u, headers=plex_hdrs), timeout=30) as r:
                items = json.loads(r.read().decode()).get("MediaContainer", {}).get("Metadata", [])
            for it in items:
                vc = it.get("viewedLeafCount", 0)
                if vc > 0:
                    total_plays += vc
                    shows.append((it.get("title") or "Unknown", vc, it.get("thumb")))
        elif stype == "movie" and "movie" in include_types:
            u = f"{base_url}/library/sections/{key}/all"
            with urllib.request.urlopen(urllib.request.Request(u, headers=plex_hdrs), timeout=30) as r:
                items = json.loads(r.read().decode()).get("MediaContainer", {}).get("Metadata", [])
            for it in items:
                vc = it.get("viewCount", 0)
                if vc > 0:
                    total_plays += vc
                    movies.append((it.get("title") or "Unknown", vc, it.get("thumb")))

    if total_plays == 0:
        raise ValueError("No play counts found on your Plex server.")

    tracks.sort(key=lambda x: x[1], reverse=True)
    shows.sort(key=lambda x: x[1], reverse=True)
    movies.sort(key=lambda x: x[1], reverse=True)

    slides = [(
        "linear-gradient(145deg, #2b220d, #121218)",
        f"<div class='eyebrow' style='color:{PLEX_YELLOW}'>Plex Direct Recap</div>"
        f"<h1>{html.escape(username)}'s<br>Top Hits</h1>"
        f"<p class='desc'><strong>{total_plays:,} total plays</strong> pulled directly from Plex.<br><br>"
        f"Connect Tautulli anytime for {year} durations, peak hour, binge day & devices.</p>"
    )]

    if tracks:
        (t_title, t_artist), t_vc, t_thumb = tracks[0]
        art_uri = plex_img(t_thumb)
        img_tag = f"<img class='hero-art' src='{art_uri}'>" if art_uri else ""
        slides.append((
            "linear-gradient(145deg, #4c1d95, #1e1b4b)",
            f"<div class='eyebrow center'>#1 Track</div>{img_tag}"
            f"<h2 class='center'>{html.escape(t_title)}</h2>"
            f"<p class='desc center'>by <strong>{html.escape(t_artist)}</strong> · {t_vc:,} plays</p>"
        ))
        slides.append((
            "linear-gradient(145deg, #6c2bd9, #1f1147)",
            f"<div class='eyebrow'>Music · Top Artists</div>"
            f"<h2>Most Played</h2><div class='list'>{render_list(artist_c.most_common(5))}</div>"
        ))
        slides.append((
            "linear-gradient(145deg, #ea580c, #431407)",
            f"<div class='eyebrow'>Music · Top Tracks</div>"
            f"<h2>On Repeat</h2><div class='list'>{render_list([(t[0], t[1]) for t in tracks[:5]], True)}</div>"
        ))

    if shows:
        s_title, s_vc, s_thumb = shows[0]
        poster_uri = plex_img(s_thumb)
        img_tag = f"<img class='hero-poster' src='{poster_uri}'>" if poster_uri else ""
        slides.append((
            "linear-gradient(145deg, #0369a1, #082f49)",
            f"<div class='eyebrow center'>#1 TV Show</div>{img_tag}"
            f"<h2 class='center'>{html.escape(s_title)}</h2>"
            f"<p class='desc center'>{s_vc:,} episodes watched</p>"
        ))
        slides.append((
            "linear-gradient(145deg, #0284c7, #082f49)",
            f"<div class='eyebrow'>TV Shows</div>"
            f"<h2>Most Watched</h2><div class='list'>{render_list([(s[0], s[1]) for s in shows[:5]])}</div>"
        ))

    if movies:
        m_title, m_vc, m_thumb = movies[0]
        poster_uri = plex_img(m_thumb)
        img_tag = f"<img class='hero-poster' src='{poster_uri}'>" if poster_uri else ""
        slides.append((
            "linear-gradient(145deg, #be123c, #4c0519)",
            f"<div class='eyebrow center'>#1 Movie</div>{img_tag}"
            f"<h2 class='center'>{html.escape(m_title)}</h2>"
            f"<p class='desc center'>{m_vc:,} play{'s' if m_vc != 1 else ''}</p>"
        ))
        slides.append((
            "linear-gradient(145deg, #e11d48, #4c0519)",
            f"<div class='eyebrow'>Movies</div>"
            f"<h2>Top Films</h2><div class='list'>{render_list([(m[0], m[1]) for m in movies[:5]])}</div>"
        ))

    return build_html_doc(username, year, slides)


def run_embedded_plex_flow(year, include_types, icon_file):
    """Open Plex login INSIDE pywebview (never launches Chrome/Edge) and swap straight to Wrapped."""
    req = urllib.request.Request(
        "https://plex.tv/api/v2/pins?strong=true", headers=PLEX_HEADERS, method="POST"
    )
    with urllib.request.urlopen(req, timeout=15) as resp:
        pin = json.loads(resp.read().decode())

    pin_id, pin_code = pin["id"], pin["code"]
    params = urllib.parse.urlencode({
        "clientID": PLEX_CLIENT_ID,
        "code": pin_code,
        "context[device][product]": APP_TITLE,
    })
    auth_url = f"https://app.plex.tv/auth#?{params}"

    state = {"win": None, "html": None, "filename": f"plex_wrapped_{year}.html"}
    api = WrappedAPI(
        lambda: state["win"],
        lambda: state["html"],
        lambda: state["filename"],
    )

    win = webview.create_window(
        title=APP_TITLE,
        url=auth_url,
        js_api=api,
        width=470,
        height=780,
        resizable=False,
    )
    state["win"] = win

    def poll_and_load():
        apply_windows_titlebar(APP_TITLE, icon_file)
        deadline = time.time() + 180
        token = None
        while time.time() < deadline:
            time.sleep(1.5)
            try:
                poll_req = urllib.request.Request(
                    f"https://plex.tv/api/v2/pins/{pin_id}", headers=PLEX_HEADERS
                )
                with urllib.request.urlopen(poll_req, timeout=15) as resp:
                    token = json.loads(resp.read().decode()).get("authToken")
                if token:
                    break
            except Exception:
                pass

        if not token:
            win.load_url(write_temp_html(
                "<body style='background:#0f0f14;color:#fff;font-family:Segoe UI,sans-serif;"
                "display:flex;align-items:center;justify-content:center;height:100vh;text-align:center;'>"
                "<div><h2 style='color:#e5a00d'>Sign-in timed out</h2>"
                "<p>Close this window and try again.</p></div></body>"
            ))
            return

        win.load_url(write_temp_html(
            "<body style='background:#0f0f14;color:#fff;font-family:Segoe UI,sans-serif;"
            "display:flex;align-items:center;justify-content:center;height:100vh;text-align:center;'>"
            "<div><h2 style='color:#e5a00d'>Signed in!</h2>"
            "<p>Loading your stats & artwork...</p></div></body>"
        ))

        try:
            user_req = urllib.request.Request(
                "https://plex.tv/api/v2/user", headers={**PLEX_HEADERS, "X-Plex-Token": token}
            )
            with urllib.request.urlopen(user_req, timeout=15) as resp:
                user = json.loads(resp.read().decode())
            username = user.get("username") or user.get("title") or "Plex User"

            html_doc = build_wrapped_plex_direct(username, token, year, include_types)
            state["html"] = html_doc
            state["filename"] = f"plex_wrapped_{username}_{year}.html"
            win.load_url(write_temp_html(html_doc))
        except Exception as e:
            err = html.escape(str(e))
            win.load_url(write_temp_html(
                "<body style='background:#0f0f14;color:#fff;font-family:Segoe UI,sans-serif;"
                "display:flex;align-items:center;justify-content:center;height:100vh;padding:24px;text-align:center;'>"
                f"<div><h2 style='color:#e11d48'>Error</h2><p>{err}</p></div></body>"
            ))

    webview.start(func=poll_and_load, gui="edgechromium")


class App(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title(APP_TITLE)
        self.resizable(False, False)
        self.tautulli_open = False
        self.pending_html = None
        self.pending_filename = f"plex_wrapped_{datetime.now().year}.html"
        self.start_embedded_plex = False
        self.selected_types = []
        self.selected_year = datetime.now().year

        base_path = Path(getattr(sys, "_MEIPASS", Path(__file__).parent))
        icon_path = base_path / "plex_wrapped.ico"
        if icon_path.exists():
            self.iconbitmap(default=str(icon_path))

        if sys.platform == "win32":
            self.update()
            try:
                hwnd = ctypes.windll.user32.GetParent(self.winfo_id())
                ctypes.windll.dwmapi.DwmSetWindowAttribute(
                    hwnd, 20, ctypes.byref(ctypes.c_int(1)), 4
                )
            except Exception:
                pass

        BG = "#0f0f14"
        CARD = "#181822"
        INPUT_BG = "#232332"
        FG = "#f4f4f8"
        MUTED = "#9898b0"
        self.BG, self.CARD, self.FG, self.MUTED = BG, CARD, FG, MUTED

        self.configure(bg=BG)

        style = ttk.Style(self)
        style.theme_use("clam")
        style.configure("Sub.TLabel", background=BG, foreground=MUTED, font=("Segoe UI", 9))
        style.configure("Field.TLabel", background=CARD, foreground=MUTED, font=("Segoe UI", 9, "bold"))
        style.configure("Status.TLabel", background=BG, foreground=MUTED, font=("Segoe UI", 10))
        style.configure("Dark.TCheckbutton", background=CARD, foreground=FG, font=("Segoe UI", 10))
        style.map("Dark.TCheckbutton", background=[("active", CARD)])

        # Header
        header = tk.Frame(self, bg=BG)
        header.pack(fill="x", padx=28, pady=(26, 12))

        logo_row = tk.Frame(header, bg=BG)
        logo_row.pack(anchor="w")
        tk.Label(logo_row, text="Plex", bg=BG, fg=FG, font=("Segoe UI", 26, "bold")).pack(side="left")

        chevron = tk.Canvas(logo_row, width=22, height=28, bg=BG, highlightthickness=0)
        chevron.create_polygon(4, 3, 12, 3, 20, 14, 12, 25, 4, 25, 12, 14, fill=PLEX_YELLOW, outline="")
        chevron.pack(side="left", padx=(4, 4), pady=(5, 0))

        tk.Label(logo_row, text="Wrapped", bg=BG, fg=PLEX_YELLOW, font=("Segoe UI", 24, "normal")).pack(side="left", pady=(2, 0))
        ttk.Label(header, text="Sign in with Plex for an instant recap with posters & cover art", style="Sub.TLabel").pack(anchor="w", pady=(4, 0))

        # Media & Year Card
        opts = tk.Frame(self, bg=CARD, highlightbackground="#2a2a3b", highlightthickness=1)
        opts.pack(fill="x", padx=28, pady=(4, 12), ipady=8)

        ttk.Label(opts, text="INCLUDE", style="Field.TLabel").pack(anchor="w", padx=18, pady=(10, 4))
        checks = tk.Frame(opts, bg=CARD)
        checks.pack(fill="x", padx=16, pady=(0, 6))

        self.inc_music = tk.BooleanVar(value=True)
        self.inc_tv = tk.BooleanVar(value=True)
        self.inc_movies = tk.BooleanVar(value=True)
        ttk.Checkbutton(checks, text="Music", variable=self.inc_music, style="Dark.TCheckbutton").pack(side="left", padx=(0, 16))
        ttk.Checkbutton(checks, text="TV Shows", variable=self.inc_tv, style="Dark.TCheckbutton").pack(side="left", padx=(0, 16))
        ttk.Checkbutton(checks, text="Movies", variable=self.inc_movies, style="Dark.TCheckbutton").pack(side="left")

        yr_row = tk.Frame(opts, bg=CARD)
        yr_row.pack(fill="x", padx=18, pady=(6, 4))
        ttk.Label(yr_row, text="YEAR", style="Field.TLabel").pack(side="left", padx=(0, 10))
        self.year_var = tk.StringVar(value=str(datetime.now().year))
        tk.Entry(
            yr_row, textvariable=self.year_var, width=10, bg=INPUT_BG, fg=FG, insertbackground=FG,
            relief="flat", font=("Segoe UI", 10), highlightthickness=1,
            highlightbackground="#323246", highlightcolor=PLEX_YELLOW,
        ).pack(side="left", ipady=4)

        # Primary CTA (Plex Sign-In Default)
        self.plex_btn = tk.Button(
            self, text="Sign in with Plex", command=self.run_plex_direct,
            bg=PLEX_YELLOW, fg="#111114", activebackground=PLEX_YELLOW_HOVER, activeforeground="#111114",
            font=("Segoe UI", 12, "bold"), relief="flat", cursor="hand2", bd=0,
        )
        self.plex_btn.pack(fill="x", padx=28, pady=(4, 10), ipady=11)

        # Expandable Tautulli Drawer Toggle
        self.toggle_btn = tk.Button(
            self,
            text="Have Tautulli set up? Click here for detailed stats",
            command=self.toggle_tautulli,
            bg=BG, fg=MUTED, activebackground=BG, activeforeground=PLEX_YELLOW,
            font=("Segoe UI", 10, "underline"), relief="flat", cursor="hand2", bd=0,
        )
        self.toggle_btn.pack(pady=(6, 6))

        # Collapsible Tautulli Form
        self.tautulli_card = tk.Frame(self, bg=CARD, highlightbackground="#2a2a3b", highlightthickness=1)

        def make_entry(parent, label, var, show=""):
            ttk.Label(parent, text=label, style="Field.TLabel").pack(anchor="w", padx=18, pady=(10, 3))
            e = tk.Entry(
                parent, textvariable=var, show=show, bg=INPUT_BG, fg=FG, insertbackground=FG,
                relief="flat", font=("Segoe UI", 10), highlightthickness=1,
                highlightbackground="#323246", highlightcolor=PLEX_YELLOW,
            )
            e.pack(fill="x", padx=18, ipady=5)
            return e

        self.url_var = tk.StringVar(value="http://localhost:8181")
        self.key_var = tk.StringVar()
        self.user_var = tk.StringVar()
        self.min_sec_var = tk.StringVar(value="30")

        make_entry(self.tautulli_card, "TAUTULLI URL", self.url_var)
        make_entry(self.tautulli_card, "API KEY", self.key_var, show="•")
        make_entry(self.tautulli_card, "PLEX USERNAME", self.user_var)
        make_entry(self.tautulli_card, "MIN SECONDS", self.min_sec_var)

        self.tautulli_btn = tk.Button(
            self.tautulli_card, text="Generate Detailed Recap (Tautulli)", command=self.run_tautulli,
            bg="#2d2d40", fg=FG, activebackground=PLEX_YELLOW, activeforeground="#111114",
            font=("Segoe UI", 10, "bold"), relief="flat", cursor="hand2", bd=0,
        )
        self.tautulli_btn.pack(fill="x", padx=18, pady=(14, 16), ipady=8)

        # Status bar
        self.status = ttk.Label(self, text="Ready", style="Status.TLabel")
        self.status.pack(pady=(6, 18))

        self.minsize(460, 0)

    def toggle_tautulli(self):
        self.tautulli_open = not self.tautulli_open
        if self.tautulli_open:
            self.tautulli_card.pack(fill="x", padx=28, pady=(4, 10), before=self.status)
            self.toggle_btn.config(text="Hide Tautulli settings")
        else:
            self.tautulli_card.pack_forget()
            self.toggle_btn.config(text="Have Tautulli set up? Click here for detailed stats")

    def _selected_types(self):
        types = []
        if self.inc_music.get():
            types.append("track")
        if self.inc_tv.get():
            types.append("episode")
        if self.inc_movies.get():
            types.append("movie")
        return types

    def _set_busy(self, busy, status_text):
        state = "disabled" if busy else "normal"
        self.plex_btn.config(state=state)
        self.tautulli_btn.config(state=state)
        self.status.config(text=status_text)

    def run_plex_direct(self):
        types = self._selected_types()
        if not types:
            messagebox.showwarning("Select Media", "Check at least one media type.")
            return
        if not HAS_WEBVIEW:
            messagebox.showerror("Missing Dependency", "Install pywebview first:\npython -m pip install pywebview")
            return
        self.start_embedded_plex = True
        self.selected_types = types
        self.selected_year = int(self.year_var.get())
        self.destroy()

    def run_tautulli(self):
        types = self._selected_types()
        if not types:
            messagebox.showwarning("Select Media", "Check at least one media type.")
            return
        if not self.key_var.get().strip():
            messagebox.showwarning("Missing API Key", "Enter your Tautulli API key.")
            return
        if not self.user_var.get().strip():
            messagebox.showwarning("Missing Username", "Enter a Plex username.")
            return

        self._set_busy(True, "Fetching Tautulli history & artwork...")

        def worker():
            try:
                user = self.user_var.get().strip()
                yr = int(self.year_var.get())
                html_doc = build_wrapped_tautulli(
                    self.url_var.get(), self.key_var.get(), user,
                    yr, int(self.min_sec_var.get()), types,
                )
                self.after(0, lambda: self.show_wrapped(html_doc, f"plex_wrapped_{user}_{yr}.html"))
            except Exception as e:
                self.after(0, lambda err=e: self.fail(err))

        threading.Thread(target=worker, daemon=True).start()

    def show_wrapped(self, html_doc, filename):
        if HAS_WEBVIEW:
            self.pending_html = html_doc
            self.pending_filename = filename
            self.destroy()
        else:
            out = Path.cwd() / filename
            out.write_text(html_doc, encoding="utf-8")
            self._set_busy(False, f"Saved: {out.name}")
            webbrowser.open(out.resolve().as_uri())

    def fail(self, err):
        self._set_busy(False, "Error")
        messagebox.showerror("Error", str(err))


if __name__ == "__main__":
    app = App()
    app.mainloop()
    base_path = Path(getattr(sys, "_MEIPASS", Path(__file__).parent))
    icon_file = base_path / "plex_wrapped.ico"

    if HAS_WEBVIEW and app.start_embedded_plex:
        run_embedded_plex_flow(app.selected_year, app.selected_types, icon_file)
    elif HAS_WEBVIEW and app.pending_html:
        state = {"win": None, "html": app.pending_html, "filename": app.pending_filename}
        api = WrappedAPI(
            lambda: state["win"],
            lambda: state["html"],
            lambda: state["filename"],
        )
        win = webview.create_window(
            title=APP_TITLE,
            url=write_temp_html(app.pending_html),
            js_api=api,
            width=470,
            height=780,
            resizable=False,
        )
        state["win"] = win
        webview.start(
            func=lambda: apply_windows_titlebar(APP_TITLE, icon_file),
            gui="edgechromium",
        )
