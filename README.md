<div align="center">
  <h1>Plex <span style="color:#e5a00d;">&gt;</span> Wrapped</h1>
  <p><strong>A Spotify Wrapped-style year in review desktop app for Plex & Tautulli.</strong></p>

  <p>
    <a href="https://justacodingfrog.github.io/plex-wrapped/">
      <img src="https://img.shields.io/badge/Website-GitHub%20Pages-e5a00d?style=for-the-badge&logo=githubpages&logoColor=111114" alt="Website" />
    </a>
    <a href="https://github.com/JustACodingFrog/plex-wrapped/releases/latest/download/PlexWrapped.exe">
      <img src="https://img.shields.io/badge/Download-Windows%20.exe-2ea44f?style=for-the-badge&logo=windows&logoColor=white" alt="Download" />
    </a>
    <img src="https://img.shields.io/github/v/release/JustACodingFrog/plex-wrapped?style=for-the-badge&color=181822" alt="Latest Release" />
  </p>

  <br />
  <img src="preview.png" alt="Plex Wrapped" width="420" />
</div>

---

## Features

* **Sign in with Plex (Default):** Opens Plex login right inside the app—no external browser redirects, no config files, and nothing saved to disk.
* **Optional Tautulli Mode:** Already run Tautulli? Expand the drawer for deeper stats including play durations, peak listening hour, biggest binge day, top albums, and top devices.
* **Real Cover Art & Posters:** Pulls album covers, TV show posters, and movie posters and bakes them directly into the recap cards.
* **Native Embedded Viewer:** Displays your Wrapped cards right inside a dark-themed Windows app powered by Edge WebView2.
* **Save Only If You Want:** Click **Save** inside the recap to export a standalone, self-contained HTML copy anywhere on your PC.

---

## Quick Start

1. Go to the **[Download Page](https://justacodingfrog.github.io/plex-wrapped/)** or grab `PlexWrapped.exe` directly from the **[Latest Release](https://github.com/JustACodingFrog/plex-wrapped/releases/latest)**.
2. Launch `PlexWrapped.exe`.
   * *Note: Because this is an unsigned indie `.exe`, Windows SmartScreen may show a "Windows protected your PC" prompt on first launch. Click **More info → Run anyway**.*
3. Choose **Music**, **TV Shows**, and/or **Movies** and click **Sign in with Plex** (or expand **Tautulli settings** for detailed stats).

---

## Privacy

* **Zero data stored:** Your Plex token, username, and Tautulli API key stay in memory only while the app is open and are cleared as soon as you close it.
* **No automatic downloads:** Nothing is saved to your computer unless you click the in-app **Save** button.

---

## Build from Source

Requires Python 3.10+ on Windows.

```bash
python -m pip install pywebview pyinstaller
python -m PyInstaller --onefile --windowed --name="PlexWrapped" --icon="plex_wrapped.ico" --add-data="plex_wrapped.ico;." --collect-all webview --collect-all pythonnet --hidden-import=clr --hidden-import=clr_loader plex_wrapped_app.py
