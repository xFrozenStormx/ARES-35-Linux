# ARES-35 Linux – Community Status Report (`v1.5.8`)

**Date:** 2026-12-28 | **Project:** ARES-35 Linux (Firefall Open Beta `v0.7.1688`)

> [!NOTE]
> Short overview of currently tested Linux distributions, recent hotfixes (`v1.5.4`–`v1.5.8` incl. `main` @ `e39e2ee`), and open testing items.

---

## 1. Compatibility Status by Distribution

| Distribution / Platform | Status | Current State & Notes |
|---|---|---|
| **Ubuntu** | ✅ Working | Confirmed running by community members; **`v1.5.6`** adds automatic detection for multiarch 32-bit Vulkan ICDs (AMD/Intel/NVIDIA). |
| **Debian** | ✅ Working | Confirmed running by community members; **`v1.5.6`** detects `libvulkan_radeon.so` / `libvulkan_intel.so` in `/usr/lib/i386-linux-gnu/`. |
| **Bazzite** | ✅ Working | Confirmed running by community members (desktop & hybrid GPUs, `Wine-Proton (Kron4ek) Latest` + `DXVK v2.6.2`). |
| **Fedora** | ✅ Working | Confirmed running by community members. |
| **SteamOS (Steam Deck)** | ✅ Working | Confirmed working in **Gaming Mode @ `60 FPS`** (DXVK `v2.6.2`). **`v1.5.8`** includes `wine-11.23-staging`, 32-bit `libXi.so.6` (`XInput2 2.2` / Raw Input for camera look), `gamescope-explorer`, `[focus-helper]` (`STEAM + X`), forced `d3d9=n`, and `UseTakeFocus="N"` / `GrabFullscreen="N"`. |
| **Pop!_OS** | 🟡 In Progress | **Current focus** – testing around **Vulkan drivers, hybrid GPU switching, and Wayland / COSMIC** (incl. `100%` scaling, `UseTakeFocus="N"`, Virtual Desktop & `gamescope`). |

---

## 2. Summary of Recent Releases & Hotfixes (`v1.5.4` – `v1.5.8` + `main`)

- **`v1.5.8` – Verified Steam Deck Gaming Mode Fix**
  - **Root cause of dead camera look on SteamOS:** `/usr/lib32/libXi.so.6` is missing. `ensure_steamdeck_libxi32()` copies 32-bit `libXi.so.6*` from `SteamLinuxRuntime_4` (or `SteamLinuxRuntime*`) into `~/.local/share/ares35-linux/lib32/` and sets `LD_LIBRARY_PATH` → `XInput2 2.2 available`, full camera look (right trackpad & right stick) @ `60 FPS`.
  - **Gaming Mode (`gamescope-explorer`):** Runs `explorer /desktop=ARES35,1280x800` with `ENABLE_GAMESCOPE_WSI=0` / `DISABLE_GAMESCOPE_WSI=1` and `rd.videoMode "3"`, paired with `_start_steamdeck_focus_helper()` (`xdotool windowfocus` onto the Firefall window for `STEAM + X`).
  - **Whitescreen fix:** Forces saved `d3d9=n` even when Steam pre-populates `WINEDLLOVERRIDES`.
  - **Restored proven defaults:** Default runner back to **`wine-11.23-staging`**, X11 Driver registry back to **`UseTakeFocus="N"` & `GrabFullscreen="N"`** (auto-migrates `v1.5.7` setups).
- **`v1.5.7` *(superseded by `v1.5.8`)* – Experimental Test (`wine-11.12-staging`, `Y/Y`)**
  - Caused missing keyboard input / unclickable UI on real Steam Deck hardware; automatically migrated back in `v1.5.8`.
- **`v1.5.4` – `v1.5.6` – Desktop GPU, Shader & Multiarch Fixes**
  - **`v1.5.4`:** Specific `DXVK_FILTER_DEVICE_NAME` for AMD laptop GPUs (`RX 6600M`, `RX 6700S`, `RX 6850M XT`, `RX 7600XT`), `VK_DRIVER_FILES` alongside `VK_ICD_FILENAMES`, auto-repair for accidental `-rc` builds on Steam Deck.
  - **`v1.5.5`:** Pre-launch check & auto-repair for native DX9 shader DLLs (`d3dcompiler_43`, `d3dx9`) incl. `WINEDLLOVERRIDES` precedence.
  - **`v1.5.6`:** Multiarch 32-bit Vulkan ICD detection (bare filenames like `libvulkan_radeon.so`) for **AMD, Intel, and NVIDIA** on Debian/Ubuntu.
- **Current `main` Hotfix (`e39e2ee`, not yet tagged):**
  - Bilingual non-blocking DE/EN warning when username/login contains digits or special characters (`ares35-linux.py` CLI `invite`, `ares35-setup-gui.py` GTK 4 / Tkinter / `--web`), since these can currently cause server issues.

---

## 3. Next Steps & Community Feedback

- **Pop!_OS (current focus):** Gather feedback and logs covering Vulkan detection, hybrid GPU behavior, and Wayland/COSMIC (`100%` scaling, `UseTakeFocus="N"`, `winecfg` Virtual Desktop, `gamescope`).
- **SteamOS (Steam Deck):** Confirmed working in Gaming Mode – optional quick re-check in Desktop Mode with `libXi.so.6`, plus back buttons / Steam Cloud persistence.
- **Release planning:** Optionally tag `e39e2ee` (username warning) as `v1.5.9`.
- **Full Documentation:** Step-by-step guide with real GUI screenshots & troubleshooting flowchart in [`SETUP-GUIDE-EN.md`](SETUP-GUIDE-EN.md) / `ARES35-Linux-Setup-Guide-EN.pdf`.

> [!TIP]
> **Update to `v1.5.8`:** Click **Check Updates** in the Setup GUI or run `python3 ares35-linux.py self-update`. Game files, prefix, `ares35-local.json`, and mods remain untouched.
