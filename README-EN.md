# Installing & Playing ARES-35 on Linux (Community Guide)

This guide explains step-by-step how to install, configure, and play **ARES-35** (Firefall Open Beta `v0.7.1688`) on **Linux** (e.g. Bazzite, SteamOS, Fedora, Ubuntu, Arch) at **60 FPS with clean graphics** using the zero-dependency Python 3 script [ares35-linux.py](./ares35-linux.py).

> **Security & Privacy:** This package contains **no** server IPs, certificates, keys, upload tokens, or tester IDs. The script dynamically reads connection settings from your personal `ARES35-Launcher.ps1` provided by the ARES-35 host. **Never** share your `ARES35-Launcher.ps1` with others!

### Included Files (Safe to Share)
- `ares35-setup-gui.py` — **Graphical Setup & Management Assistant** (GTK 4 with native KDE/GNOME dialogs + Tkinter fallback, EN/DE + extensible via `locales/*.json`)
- `ares35-linux.py` — Installer, updater & launcher (CLI + original ARES-35 Launcher UI via `--gui` / `gui`)
- `ares35-configure-hardware.py` — Automatic GPU & 32-bit Vulkan detection to configure `ares35-local.json`
- `mod-manager/ares35-mods.py` — Native Linux Mod Manager (CLI + GTK 4 GUI, also usable standalone — see [mod-manager/README-EN.md](./mod-manager/README-EN.md))
- `dxvk.conf` — Recommended DXVK configuration for ARES-35
- `ares35-local.example.json` — Example config for DXVK + hybrid laptops
- `README-EN.md` / `README-DE.md` — Installation & configuration guide (EN / DE)
- `GRAPHICS-TROUBLESHOOTING-EN.md` / `GRAPHICS-TROUBLESHOOTING-DE.md` — Detailed graphics & DXVK troubleshooting guide (EN / DE)

---

## Why 32-bit Wine instead of 64-bit Proton?

`FirefallClient.exe` is a 32-bit Direct3D 9 application with an integrated watchdog/debugger (`RedHanded.exe`):
- Under **64-bit Proton** (WoW64), the game spawns 64-bit `64\RedHanded.exe`, where 64-bit-on-32-bit debugging fails under Wine/Proton with `Failed to initialize redhanded (error=0x2d024f78)`.
- In a **32-bit Wine prefix (`WINEARCH=win32`)**, Firefall automatically uses the **32-bit `RedHanded.exe`**, and the game launches cleanly.

---

## Prerequisites

1. **Python 3** (pre-installed on almost all Linux distributions)
2. **32-bit-capable Wine** — recommended: **Wine-Proton (Kron4ek) Latest** (**automatically** downloaded and installed by `ares35-linux.py install` / `install-runner`; alternatives: Wine-Staging Kron4ek or Wine-GE 8-26) — *not 64-bit-only Proton*
3. **`winetricks`** — automatically installs `d3dcompiler_43`, `d3dx9`, and **`vcrun2008`** (required to prevent shader crashes and disappearing characters/NPCs/enemies!)
4. **Your personal ARES-35 launcher package** from the host (containing `ARES35-Launcher.ps1`)
5. **~12 GB free disk space** in a **short path** (e.g. `~/ARES35-Online` or `/mnt/games/ARES35-Online` — Firefall's audio loader dislikes paths longer than ~45 characters)

---

## Step-by-Step Installation

### Quickstart with Graphical Setup Assistant (recommended)
```bash
python3 ares35-setup-gui.py
# or:
python3 ares35-linux.py setup-gui
```
The graphical assistant uses native KDE Plasma / GNOME file and folder dialogs and guides you through game folder selection (with 45-char path length check), `ARES35-Launcher.ps1`, login / invite redemption, automatic `Wine-Proton (Kron4ek) Latest` runner installation, hardware detection, DXVK v2.6.2, and desktop shortcut creation. Use the language selector in the top-right corner to switch between English and German (community translators can add more languages by dropping `locales/<code>.json` next to the script).

---

### Alternative via Terminal (CLI)

### 1. Prepare the folder
Place all files from this package (`ares35-linux.py`, `dxvk.conf`, etc.) in a folder of your choice.

### 2. (Optional) Check or pre-install Wine runners
```bash
python3 ares35-linux.py runners
# Manually install/update the recommended 'Wine-Proton (Kron4ek) Latest' runner:
python3 ares35-linux.py install-runner
```
The script automatically detects Lutris and system Wine runners and prefers **Wine-Proton (Kron4ek) Latest**. If it is not installed yet, `install` downloads it **automatically** (can be skipped with `--no-auto-runner`).

### 3. (If you don't have an account yet) Redeem your invite code
```bash
python3 ares35-linux.py invite --launcher "/path/to/ARES35-Launcher.ps1"
```

### 4. Install the game & set up the 32-bit Wine prefix
```bash
python3 ares35-linux.py install \
  --launcher "/path/to/ARES35-Launcher.ps1" \
  --dir "$HOME/ARES35-Online" \
  --save-config
```

What this does automatically:
1. Authenticates with the ARES-35 server (TLS certificate pinning + HMAC-SHA1 signature)
2. Verifies the RSA-signed manifest & runs a parallel, resumable ~11 GB download with per-file SHA-256 verification
3. Generates `lan-client.json`
4. Checks for / **automatically installs `Wine-Proton (Kron4ek) Latest`** (32-bit-capable non-wow64 build — into `~/.local/share/lutris/runners/wine/` if Lutris is installed, or `~/.local/share/ares35-linux/runners/` otherwise)
5. Creates a 32-bit Wine prefix (`<dir>/.wine32-prefix`, `WINEARCH=win32`)
6. Imports `server.cer` into Wine's CryptoAPI registry (`CurrentUser\Root`) via `regedit.exe` (required for WinHTTP)
7. Installs **`d3dcompiler_43`**, **`d3dx9`**, and **`vcrun2008`** via `winetricks`:
   - `d3dcompiler_43` + `d3dx9` fix the DX9 shader startup crash (`tex2Dlod is not defined`)
   - **`vcrun2008`** (native `msvcr90`, `msvcp90`, `vcomp90`/OpenMP) fixes angle-dependent disappearing characters, NPCs, enemies, Thumpers, and billboards
8. **Automatic hardware configuration** (detects NVIDIA/AMD/Intel, hybrid GPUs & 32-bit Vulkan ICD, copies `dxvk.conf`, and writes `<dir>/ares35-local.json`)
9. **Automatic DXVK v2.6.2 installation** (when 32-bit Vulkan is detected): installs `x32/d3d9.dll` into the prefix, renames the local `system/bin/d3d9.dll` shim to `.gatefix.bak`, and clears any stale `shaders.shdpak` cache

*(To update later, simply re-run `install` with the same `--dir` — unchanged files are verified via SHA-256 and skipped. Pass `--no-auto-runner` or `--no-auto-dxvk` to disable automatic downloads if desired.)*

---

## Graphics Setup (DXVK v2.6.2 — 60 FPS, Clean Particles/Water/Models)

With WineD3D OpenGL, particles often render as black squares, water lacks textures, and FPS stays below 20. With **DXVK v2.6.2**, ARES-35 runs at a steady **60 FPS** with clean visuals.

> **Handled automatically:** Installing via `ares35-linux.py install` already runs hardware detection, writes `ares35-local.json`, copies `dxvk.conf`, installs **DXVK v2.6.2 (`x32/d3d9.dll`)**, and disables the local `d3d9.dll` shim **automatically**! You only need the commands below if you change hardware/drivers later.

### Run individually / re-configure (recommended)
```bash
# Hardware configuration + automatic DXVK v2.6.2 installation in one step:
python3 ares35-linux.py configure-hardware --dir "$HOME/ARES35-Online"
# Or run the hardware configurator directly (includes auto-DXVK, --dry-run, --hud, --mode wined3d):
python3 ares35-configure-hardware.py --dir "$HOME/ARES35-Online"
# Install / reinstall DXVK v2.6.2 only:
python3 ares35-linux.py install-dxvk --dir "$HOME/ARES35-Online"
```

### Manual setup (optional)
1. Download [DXVK v2.6.2](https://github.com/doitsujin/dxvk/releases/tag/v2.6.2) and copy `x32/d3d9.dll` to `$HOME/ARES35-Online/.wine32-prefix/drive_c/windows/system32/d3d9.dll`.
2. Rename the local `system/bin/d3d9.dll` shim to `d3d9.dll.gatefix.bak` (`ares35-linux.py` also does this automatically on launch).
3. Copy [dxvk.conf](./dxvk.conf) into your game directory and add the `env` variables shown in [ares35-local.example.json](./ares35-local.example.json) to `$HOME/ARES35-Online/ares35-local.json`:

```json
"env": {
  "WINEARCH": "win32",
  "WINEDLLOVERRIDES": "d3d9=n;nvapi,nvapi64=d",
  "DXVK_CONFIG_FILE": "/path/to/ARES35-Online/dxvk.conf",
  "LC_ALL": "C"
}
```
For **AMD GPUs** (do **not** keep NVIDIA variables! Requires 32-bit RADV driver: Fedora/Bazzite `mesa-vulkan-drivers.i686`, Arch/SteamOS `lib32-vulkan-radeon`, Ubuntu/Debian `mesa-vulkan-drivers:i386`):
```json
"env": {
  "WINEARCH": "win32",
  "WINEDLLOVERRIDES": "d3d9=n",
  "DXVK_CONFIG_FILE": "/path/to/ARES35-Online/dxvk.conf",
  "VK_ICD_FILENAMES": "/usr/share/vulkan/icd.d/radeon_icd.i686.json",
  "LC_ALL": "C"
}
```
*(Only on hybrid laptops with a discrete AMD GPU, also add `"DRI_PRIME": "1"`.)*

For **hybrid laptops (Intel + NVIDIA)**, also add (adjust ICD path for your distro if needed):
```json
  "DXVK_FILTER_DEVICE_NAME": "NVIDIA",
  "VK_ICD_FILENAMES": "/usr/share/vulkan/icd.d/nvidia_icd.i686.json",
  "__NV_PRIME_RENDER_OFFLOAD": "1",
  "__GLX_VENDOR_LIBRARY_NAME": "nvidia"
```

> **2-second check to confirm DXVK is actually active:** Run once with `--hud` (`python3 ares35-configure-hardware.py --dir "$HOME/ARES35-Online" --hud`). If the DXVK overlay appears in the top-left corner (e.g. `RADV ...` or `NVIDIA ...` + FPS), DXVK is active. If it does not appear, Wine is still falling back to WineD3D OpenGL (usually missing `x32/d3d9.dll` in the prefix, missing 32-bit Vulkan drivers, or mismatched GPU env variables in `ares35-local.json`).

### 4. Clear the shader cache (if you previously launched with WineD3D)
```bash
rm -f "$HOME/ARES35-Online/.wine32-prefix/drive_c/users/"*/"AppData/Local/Red 5 Studios/ARES35-Online/cache/shaders.shdpak"
```

---

## Play & Original ARES-35 Launcher (GUI)

### Original Launcher UI (recommended & great for desktop shortcuts)
If **GTK 4 + WebKitGTK 6.0** (`python3-gobject` + `webkitgtk6.0` — pre-installed on Bazzite/Fedora) is available and the `a35-launcher/ui/` folder sits next to your `ARES35-Launcher.ps1`, `--gui` (or the `gui` command) hosts the **original ARES-35 HTML/WebGL launcher UI** natively on Linux — including the animated Thumper, Login/Remember-Me, Create Account, live Update/Verify progress bars, Linux "Check my PC", and Website/Donate links:
```bash
python3 ares35-linux.py play --dir "$HOME/ARES35-Online" --gui
# or directly:
python3 ares35-linux.py gui --dir "$HOME/ARES35-Online"
```
*(Optional: pass `--ui-dir /path/to/a35-launcher/ui` to specify the UI folder manually. If WebKitGTK or the UI folder is unavailable — or with `--simple-gui` — it automatically falls back to Tkinter, `kdialog`, or `zenity`.)*

### Terminal (CLI)
```bash
python3 ares35-linux.py play --dir "$HOME/ARES35-Online"
```

---

## Managing Mods & Addons on Linux (Native Mod Manager)

With the built-in **ARES-35 Linux Mod Manager** ([mod-manager/ares35-mods.py](./mod-manager/ares35-mods.py)), you can install and manage Firefall/ARES-35 `.zip` mods (with or without `melder_info.ini`) natively on Linux — no Meldii/Wine/.NET needed:

- **Inside the Launcher:** Click the **MODS** button in the bottom-left corner of the ARES-35 Launcher window.
- **Standalone GTK 4 Window:**
  ```bash
  python3 ares35-linux.py mods --dir "$HOME/ARES35-Online" --gui
  ```
- **Terminal (CLI):**
  ```bash
  python3 ares35-linux.py mods --dir "$HOME/ARES35-Online" add ~/Downloads/Cartographer.zip
  python3 ares35-linux.py mods --dir "$HOME/ARES35-Online" list
  python3 ares35-linux.py mods --dir "$HOME/ARES35-Online" guide cartographer
  # Optional custom Mods Storage, Mod ZIPs Folder & Addons Folder (e.g. in your home directory):
  python3 ares35-linux.py mods --dir "$HOME/ARES35-Online" --mods-dir "$HOME/ARES35-Mods" --zips-dir "$HOME/Mods" --addons-dir "$HOME/Documents/Firefall/Addons" --gui
  ```

Highlights: lossless enable/disable via `<dir>/.ares35-mods/` by default (**Mods Storage**, **Mod ZIPs Folder** (`~/Downloads`), and **Addons Folder** (e.g. `~/Documents/Firefall/Addons` instead of `<dir>/system/gui/components/MainUI/Addons`, including symlink support) can be freely chosen right inside the Mod Manager and are saved in `~/.config/ares35-linux/mod-manager.json`, including migration prompts), automatic original-file backups & conflict detection, update protection after `install`/verify, built-in Quick Guide viewer, and detection of manually installed addons. The game directory is taken from the Setup GUI (`--dir` / `setup-gui.json`). The `mod-manager/` subfolder can also be shared and run completely standalone (see [mod-manager/README-EN.md](./mod-manager/README-EN.md)).

---

## Quick FAQ & Troubleshooting

For in-depth graphics troubleshooting, see [GRAPHICS-TROUBLESHOOTING-EN.md](./GRAPHICS-TROUBLESHOOTING-EN.md).

| Issue | Cause | Fix |
|---|---|---|
| `Failed to initialize redhanded (error=0x2d024f78)` | 64-bit prefix / Proton (WoW64) | Use a 32-bit Wine runner with `WINEARCH=win32` and a fresh `.wine32-prefix` |
| Crash after 1s black screen (`tex2Dlod is not defined`) | Wine's built-in `d3dcompiler` | Run `winetricks -q d3dcompiler_43 d3dx9` (done automatically by `setup-prefix`) |
| Immediate crash with DXVK (`0xc0000005` at `0x00000000`) | Local `system/bin/d3d9.dll` (`gatefix`) conflicts with DXVK | Rename `system/bin/d3d9.dll` to `d3d9.dll.gatefix.bak` |
| Black square particles, missing water textures, mangled models, <20 FPS | WineD3D OpenGL or stale shader cache | Use DXVK v2.6.2, set `LC_ALL=C`, and delete `shaders.shdpak` |
| Character, NPCs, enemies, Thumpers & billboards disappear at certain camera angles | Wine's built-in `msvcr90`/`msvcp90`/`vcomp90` instead of native VC++ 2008 runtime | Install `winetricks -q vcrun2008` in `.wine32-prefix` (now done automatically by `setup-prefix`) |
| Login says `unable to issue login request` (`WinHTTP err=0x2f7d`) | `server.cer` missing in Wine registry | Run `python3 ares35-linux.py setup-prefix --dir <dir>` |
| Generate debug logs | — | Append `--debug` to `play` → writes `<dir>/ares35-debug.log` |

---

## What is Safe to Share

- **Safe to share:** `ares35-linux.py`, `mod-manager/` (`ares35-mods.py`, `README-EN.md`, `README-DE.md`), `dxvk.conf`, `ares35-local.example.json`, `README-EN.md`, `README-DE.md`, `GRAPHICS-TROUBLESHOOTING-EN.md`, `GRAPHICS-TROUBLESHOOTING-DE.md`
- **Never share:** your personal `ARES35-Launcher.ps1`, `lan-client.json`, `server.cer`, `ares35-local.json`, `.ares35-launcher/linux-session.json`, or account credentials.
