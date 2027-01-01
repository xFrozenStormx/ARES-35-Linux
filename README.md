# ARES-35 Linux (Community Launcher, Setup GUI & Mod Manager)

Community Linux toolkit for **ARES-35** (Firefall Open Beta `v0.7.1688`) on **Desktop Linux** and **Steam Deck / SteamOS**.

- **Zero external Python dependencies** for the core launcher (standard library only)
- **Graphical Setup Assistant** (`ares35-setup-gui.py`, GTK 4 + Tkinter fallback, DE/EN)
- **Original ARES-35 Launcher UI** (WebKitGTK 6.0 on desktop, automatic Browser App-Mode fallback on SteamOS / Steam Deck)
- **Automatic Runner & Graphics Setup**: 32-bit `Wine-Proton (Kron4ek) Latest` + GPU/Vulkan auto-detection + `DXVK v2.6.2`
- **Native Linux Mod Manager** (`mod-manager/ares35-mods.py`)
- **Built-in 1-Click Self-Updater** via GitHub Releases (`python3 ares35-linux.py self-update` or directly inside the Setup GUI)

---

## Quick Download

Download the latest release archive directly:

- **[ARES35-Linux.zip (Latest Release)](https://github.com/xFrozenStormx/ARES-35-Linux/releases/latest/download/ARES35-Linux.zip)**
- **[ARES35-ModManager-Linux.zip (Standalone Mod Manager)](https://github.com/xFrozenStormx/ARES-35-Linux/releases/latest/download/ARES35-ModManager-Linux.zip)**
- **[All Releases & Changelogs](https://github.com/xFrozenStormx/ARES-35-Linux/releases)**

## Quick Start

```bash
unzip ARES35-Linux.zip -d ARES35-Linux
cd ARES35-Linux
python3 ares35-setup-gui.py
```

Or via CLI:

```bash
python3 ares35-linux.py install --dir ~/ARES35-Online --launcher /path/to/ARES35-Launcher.ps1
python3 ares35-linux.py gui --dir ~/ARES35-Online
```

## Documentation

- **Setup Guide (with Screenshots & Flowcharts):** [DE](docs/SETUP-GUIDE-DE.md) ([PDF](docs/ARES35-Linux-Setup-Guide-DE.pdf)) | [EN](docs/SETUP-GUIDE-EN.md) ([PDF](docs/ARES35-Linux-Setup-Guide-EN.pdf))
- **Community Status Report (`v1.5.15`):** [DE](docs/STATUS-REPORT-DE.md) ([PDF](docs/ARES35-Linux-Status-Report-DE.pdf)) | [EN](docs/STATUS-REPORT-EN.md) ([PDF](docs/ARES35-Linux-Status-Report-EN.pdf))
- **English:** [README-EN.md](README-EN.md) | [GRAPHICS-TROUBLESHOOTING-EN.md](GRAPHICS-TROUBLESHOOTING-EN.md) | [Mod Manager (EN)](mod-manager/README-EN.md)
- **Deutsch:** [README-DE.md](README-DE.md) | [GRAPHICS-TROUBLESHOOTING-DE.md](GRAPHICS-TROUBLESHOOTING-DE.md) | [Mod-Manager (DE)](mod-manager/README-DE.md)
- **Quickstart (DE + EN):** [QUICKSTART-DE-EN.txt](QUICKSTART-DE-EN.txt)
- **Steam Deck (Setup, Configs & Notes):** [steamdeck/README.md](steamdeck/README.md)

## Updating

- **In the Setup GUI:** Click **Check Updates** (top-left) or use the **Update Now (1-Click)** banner when a new release is available.
- **In the terminal:**
  ```bash
  python3 ares35-linux.py self-update
  ```
  Your game files, `.wine32-prefix`, `ares35-local.json`, and installed mods are never touched.
