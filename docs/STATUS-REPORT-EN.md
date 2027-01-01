# ARES-35 Linux – Community Status Report (`v1.5.15`)

**Date:** 2027-01-01 | **Project:** ARES-35 Linux (Firefall Open Beta `v0.7.1688`)

> [!NOTE]
> All 7 tested Linux distributions are now **✅ confirmed working** – including Steam Deck (SteamOS), Arch Linux (KDE Plasma Wayland), and Pop!_OS 26.04 (COSMIC, multi-monitor).

---

## 1. Compatibility Status by Distribution

| Distribution / Platform | Status | Current State & Notes |
|---|---|---|
| **Ubuntu** | ✅ Working | Confirmed running by community members; **`v1.5.6`** adds automatic detection for multiarch 32-bit Vulkan ICDs (AMD/Intel/NVIDIA). |
| **Debian** | ✅ Working | Confirmed running by community members; **`v1.5.6`** detects `libvulkan_radeon.so` / `libvulkan_intel.so` in `/usr/lib/i386-linux-gnu/`. |
| **Bazzite** | ✅ Working | Community-confirmed (desktop & hybrid GPUs). **`v1.5.15`** adds the automatic X11 focus fix (`UseTakeFocus="N"` / `GrabFullscreen="N"`) & staging hint (`wine-11.23-staging`) on **KDE Plasma Wayland**, plus a warning for nested `drive_c` install paths. |
| **Fedora** | ✅ Working | Confirmed running by community members. |
| **SteamOS (Steam Deck)** | ✅ Working | Confirmed working in **Gaming Mode @ `60 FPS`** (DXVK `v2.6.2`). **`v1.5.8`** includes `wine-11.23-staging`, 32-bit `libXi.so.6` (`XInput2 2.2` / Raw Input for camera look), `gamescope-explorer`, `[focus-helper]` (`STEAM + X`), forced `d3d9=n`, and `UseTakeFocus="N"` / `GrabFullscreen="N"`. |
| **Arch Linux (KDE Plasma Wayland)** | ✅ Working | Confirmed with **`v1.5.9+`**: automatic X11 focus fix (`UseTakeFocus="N"` / `GrabFullscreen="N"`), cross-distro 32-bit `libXi.so.6` check (`lib32-libxi`), & `install-runner --staging` (`wine-11.23-staging`). |
| **Pop!_OS** | ✅ Working | Confirmed on Pop!_OS 26.04 + COSMIC (3 monitors, RX 7800 XT + Raphael iGPU): **`v1.5.11`** enables **`gamescope`**, X11 focus fix (`N/N`), `wine-11.23-staging` recommendation & 32-bit audio check automatically. |

---

## 2. Summary of Recent Releases (`v1.5.4` – `v1.5.15`)

- **`v1.5.15` – Bazzite KDE Wayland Focus Fix & Nested `drive_c` Path Warning**
  - `should_apply_x11_focus_fix()` now also triggers automatically on **Bazzite + KDE Plasma Wayland** (`UseTakeFocus="N"` / `GrabFullscreen="N"` + hint to switch to `install-runner --staging` / `wine-11.23-staging` when running `Wine-Proton`).
  - Added non-blocking `check_nested_wine_prefix_path()` warning when the game folder is placed inside another Wine prefix's `drive_c` directory.

- **`v1.5.14` – Customizable Addons Target Folder (e.g. `~/Documents/Firefall/Addons`) & Symlink Support**
  - The GTK 4 Mod Manager and CLI (`--addons-dir`) now let you freely choose the **Addons Folder** (e.g. `~/Documents/Firefall/Addons` in your home directory, which Firefall loads ahead of `system/gui/components/MainUI/Addons/`), saved persistently in `~/.config/ares35-linux/mod-manager.json` (including a migration prompt for active UI addons).
  - `_safe_game_target()` confines UI addon targets cleanly inside the active `addons_dir` (also supporting symlinks pointing outside the game directory) while keeping path-traversal (`..`) and symlink-escape protection intact.
- **`v1.5.13` – Customizable Mods Storage & Mod ZIPs Folder in Mod Manager**
  - The GTK 4 Mod Manager now lets you freely choose **Mods Storage** (default `<game_dir>/.ares35-mods`, including a migration prompt for existing mods/backups) and **Mod ZIPs Folder** (default `~/Downloads`), saved persistently in `~/.config/ares35-linux/mod-manager.json` (CLI: `--mods-dir`, `--zips-dir`).
  - `ares35-linux.py` honors custom mod storage paths for update protection (`reapply`) and the launcher `MODS` badge; standalone Mod Manager runs fall back to the game folder saved in `setup-gui.json`.
- **`v1.5.12` – Proactive `gamescope` & 32-Bit Audio Recommendations During Setup**
  - `check_gamescope_recommendation()` & `check_32bit_audio_libs()` now appear proactively when opening the Setup GUI (GTK 4 / Tkinter), during `configure-hardware`, and during `install` – not only at game launch.
  - `SetupController.default_runner_install_target()` consistently targets `wine-11.23-staging` on COSMIC Wayland (Pop!_OS).
- **`v1.5.11` – Automatic COSMIC / Pop!_OS Detection, `--gamescope` & 32-Bit Audio Check**
  - Auto-Gamescope (`xrandr` resolution; `--gamescope` / `--no-gamescope` / `ARES35_GAMESCOPE_RES`), X11 focus fix `N/N` on COSMIC Wayland, `wine-11.23-staging` for fresh installs & 32-bit audio check (`libpulse0:i386 libasound2-plugins:i386`).
- **`v1.5.10` – Fix for Shared AMD PCI Names (`RX 7700 XT / 7800 XT` → `DXVK: No adapters found`)**
  - Uses `vulkaninfo --summary` for the exact model name (`RX 7800`), falling back safely to `"Radeon RX"` on multi-model `/` strings alongside an iGPU.
- **`v1.5.9` – Arch/KDE Wayland Focus Fix, `libXi.so.6` Check, `--staging` & Username Warning**
  - Cross-distro `ensure_libxi32()` (`SteamLinuxRuntime*` fallback or `pacman`/`apt`/`dnf` hint), X11 focus fix (`UseTakeFocus="N"`/`GrabFullscreen="N"`) on Arch+KDE Wayland (`ARES35_X11_FOCUS_FIX=1` anywhere), `install-runner --staging` (`wine-11.23-staging`), & DE/EN username warning.
- **`v1.5.8` – Verified Steam Deck Gaming Mode Fix**
  - 32-bit `libXi.so.6` from `SteamLinuxRuntime_4` (`XInput2 2.2`, camera look @ `60 FPS`), `gamescope-explorer`, `[focus-helper]` (`STEAM + X`), forced `d3d9=n`, & `wine-11.23-staging` (`N/N`).
- **`v1.5.4` – `v1.5.6` – Desktop GPU, Shader & Multiarch Fixes**
  - `DXVK_FILTER_DEVICE_NAME` for AMD laptop GPUs & `VK_DRIVER_FILES` (`v1.5.4`), pre-launch native DX9 shader DLL check (`v1.5.5`), multiarch 32-bit Vulkan ICD detection for AMD/Intel/NVIDIA on Debian/Ubuntu (`v1.5.6`).

---

## 3. Verified Tips for Arch & Pop!_OS (COSMIC)

- **Arch Linux (KDE Plasma Wayland):** `self-update` to **`v1.5.9+`** → `python3 ares35-linux.py install-runner --staging` → launch with `wine-11.23-staging` (X11 focus fix `N/N` applies automatically; install `sudo pacman -S lib32-libxi` if needed).
- **Pop!_OS 26.04 + COSMIC (Multi-Monitor):** On **`v1.5.11`**, just run `self-update` → `configure-hardware` → launch normally (Gamescope, focus fix `N/N`, runner & audio check apply automatically; disable with `--no-gamescope`).
- **SteamOS (Steam Deck):** Confirmed working in Gaming Mode – optional quick re-check in Desktop Mode with `libXi.so.6`, plus back buttons / Steam Cloud persistence.
- **Full Documentation:** Step-by-step guide with real GUI screenshots & troubleshooting flowchart in [`SETUP-GUIDE-EN.md`](SETUP-GUIDE-EN.md) / `ARES35-Linux-Setup-Guide-EN.pdf`.

> [!TIP]
> **Update to `v1.5.15`:** Click **Check Updates** in the Setup GUI or run `python3 ares35-linux.py self-update`. Game files, prefix, `ares35-local.json`, and mods remain untouched.
