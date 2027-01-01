# ARES-35 Native Linux Mod Manager (Standalone)

A 100% native, dependency-free **Linux Mod Manager** (Python 3 + GTK 4 GUI + CLI) for **ARES-35** (Firefall Open Beta `v0.7.1688`) — no Wine, no second 64-bit prefix, and no .NET/WPF required.

Can be downloaded and run **standalone** (just this `mod-manager/` folder) or used directly inside the [ARES-35 Linux Launcher](../README-EN.md).

---

## Features

- **Smart `.zip` Mod Detection:**
  - Parses `melder_info.ini` (`TITLE`, `AUTHOR`, `VERSION`, `COMPATIBLE`, `DEST`, `DESC`)
  - Supports both folder-wrapped archives (e.g. `Cartographer.zip`, `DeployableHelper.zip`, `Medic!.zip`) and flat archives without a subfolder (e.g. `PrintLink1.0.5.zip`)
  - Automatically normalizes Windows backslashes (e.g. `HammerData.zip`)
  - Keeps root `Quick Guide.txt` / `README.txt` files cleanly in the library (instead of dumping them loose into `Addons/`) and renders them right inside the GUI
- **Lossless Enable / Disable & Customizable Folders:** Imported mods stay archived in `<game_dir>/.ares35-mods/library/` by default. **Mods Storage**, default **Mod ZIPs Folder** (default `~/Downloads`), and **Addons Folder** (default `<game_dir>/system/gui/components/MainUI/Addons`, e.g. `~/Documents/Firefall/Addons` in your home directory, including symlink support) can all be freely chosen right inside the Mod Manager GUI (or via `--mods-dir` / `--zips-dir` / `--addons-dir`) and are saved persistently in `~/.config/ares35-linux/mod-manager.json` (including migration prompts for existing mods/active addons).
- **Backup & Conflict Protection:** Any original game file under `system/` overwritten by a mod is backed up automatically and restored on disable/remove. File conflicts between enabled mods are highlighted immediately.
- **Update Protection:** After a game update/verify, `reapply` (or the **Scan** button) checks enabled mods, refreshes backups if official files changed, and restores active mods cleanly.
- **Manual Addon Detection:** Detects addons already dropped manually into `system/gui/components/MainUI/Addons/` and lets you adopt them into the manager in one click.

---

## Requirements

- **Python 3** (no extra packages needed for CLI)
- For the GUI (`--gui`): **GTK 4** (`python3-gobject` + `gtk4`, pre-installed on Bazzite/Fedora/Ubuntu/Arch)

---

## Usage

### Graphical Interface (GTK 4)
```bash
python3 ares35-mods.py --dir "$HOME/ARES35-Online" --gui
```
*(When using the full package, you can also run `python3 ares35-linux.py mods --dir "$HOME/ARES35-Online" --gui` or click the **MODS** button in the bottom-left of the launcher window. When `--dir` is omitted, the Mod Manager automatically reads the game folder saved by the Setup GUI in `~/.config/ares35-linux/setup-gui.json` before scanning fallback paths.)*

### Command Line (CLI)
```bash
# Optional: use custom Mods Storage, Mod ZIPs Folder & Addons Folder (e.g. in your home directory)
python3 ares35-mods.py --dir "$HOME/ARES35-Online" --mods-dir "$HOME/ARES35-Mods" --zips-dir "$HOME/Mods" --addons-dir "$HOME/Documents/Firefall/Addons" --gui

# List all managed & manual mods
python3 ares35-mods.py --dir "$HOME/ARES35-Online" list

# Import & enable one or more mod .zip archives
python3 ares35-mods.py --dir "$HOME/ARES35-Online" add ~/Downloads/Cartographer.zip ~/Downloads/PrintLink1.0.5.zip

# Import without enabling immediately
python3 ares35-mods.py --dir "$HOME/ARES35-Online" add ~/Downloads/Medic!.zip --no-enable

# Enable / Disable / Remove
python3 ares35-mods.py --dir "$HOME/ARES35-Online" disable cartographer
python3 ares35-mods.py --dir "$HOME/ARES35-Online" enable cartographer
python3 ares35-mods.py --dir "$HOME/ARES35-Online" remove cartographer

# Show a mod's Quick Guide / README
python3 ares35-mods.py --dir "$HOME/ARES35-Online" guide cartographer

# Scan (and optionally adopt) manually installed addons
python3 ares35-mods.py --dir "$HOME/ARES35-Online" scan
python3 ares35-mods.py --dir "$HOME/ARES35-Online" scan --adopt

# Verify & re-apply enabled mods after a game update
python3 ares35-mods.py --dir "$HOME/ARES35-Online" reapply
```

> **In-game tip:** After enabling or disabling UI addons while the game is running, type `/reloadui` in chat.
