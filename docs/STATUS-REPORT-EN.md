# ARES-35 Linux – Community Status Report (`v1.5.9`)

**Date:** 2026-12-28 | **Project:** ARES-35 Linux (Firefall Open Beta `v0.7.1688`)

> [!NOTE]
> Short overview of currently tested Linux distributions, recent releases (`v1.5.4`–`v1.5.9`), and open testing items.

---

## 1. Compatibility Status by Distribution

| Distribution / Platform | Status | Current State & Notes |
|---|---|---|
| **Ubuntu** | ✅ Working | Confirmed running by community members; **`v1.5.6`** adds automatic detection for multiarch 32-bit Vulkan ICDs (AMD/Intel/NVIDIA). |
| **Debian** | ✅ Working | Confirmed running by community members; **`v1.5.6`** detects `libvulkan_radeon.so` / `libvulkan_intel.so` in `/usr/lib/i386-linux-gnu/`. |
| **Bazzite** | ✅ Working | Confirmed running by community members (desktop & hybrid GPUs, `Wine-Proton (Kron4ek) Latest` + `DXVK v2.6.2`). |
| **Fedora** | ✅ Working | Confirmed running by community members. |
| **SteamOS (Steam Deck)** | ✅ Working | Confirmed working in **Gaming Mode @ `60 FPS`** (DXVK `v2.6.2`). **`v1.5.8`** includes `wine-11.23-staging`, 32-bit `libXi.so.6` (`XInput2 2.2` / Raw Input for camera look), `gamescope-explorer`, `[focus-helper]` (`STEAM + X`), forced `d3d9=n`, and `UseTakeFocus="N"` / `GrabFullscreen="N"`. |
| **Arch Linux (KDE Plasma Wayland)** | 🟡 Testing | Since **`v1.5.9`**: automatic X11 focus fix (`UseTakeFocus="N"` / `GrabFullscreen="N"`), cross-distro 32-bit `libXi.so.6` check (`lib32-libxi`), & `install-runner --staging` (`wine-11.23-staging`). |
| **Pop!_OS** | 🟡 In Progress | **Current focus** – testing around **Vulkan drivers, hybrid GPU switching, and Wayland / COSMIC** (incl. `wine-11.23-staging`, `ARES35_X11_FOCUS_FIX=1`, `100%` scaling, Virtual Desktop & `gamescope`). |

---

## 2. Summary of Recent Releases (`v1.5.4` – `v1.5.9`)

- **`v1.5.9` – Arch/KDE Wayland Focus Fix, `libXi.so.6` Check, `--staging` & Username Warning**
  - **Cross-distro `libXi.so.6` check (`ensure_libxi32()`):** Checks for 32-bit `libXi.so.6` on all distros; falls back to `SteamLinuxRuntime*` when missing or prints a distro-aware install command (`sudo pacman -S lib32-libxi` / `apt install libxi6:i386` / `dnf install libXi.i686`).
  - **X11 Driver focus fix (`should_apply_x11_focus_fix()`):** Applies `UseTakeFocus="N"` & `GrabFullscreen="N"` on **Arch-based distros running KDE Plasma Wayland** as well (opt-in everywhere via `ARES35_X11_FOCUS_FIX=1`).
  - **`install-runner --staging` & hint:** Installs Kron4ek `wine-11.23-staging` (non-Proton) directly, plus prints a hint if `Wine-Proton (Kron4ek)` is still used under Arch/KDE/Wayland (`Options` freeze).
  - **Username warning (`e39e2ee`):** Non-blocking bilingual DE/EN warning when username/login contains digits or special characters (`ares35-linux.py` CLI `invite`, `ares35-setup-gui.py` GTK 4 / Tkinter / `--web`).
- **`v1.5.8` – Verified Steam Deck Gaming Mode Fix**
  - **Root cause of dead camera look on SteamOS:** `/usr/lib32/libXi.so.6` was missing → local copy from `SteamLinuxRuntime_4` (`XInput2 2.2 available`, full camera look @ `60 FPS`).
  - **Gaming Mode (`gamescope-explorer`):** `explorer /desktop=ARES35,1280x800`, `ENABLE_GAMESCOPE_WSI=0` / `DISABLE_GAMESCOPE_WSI=1`, `rd.videoMode "3"`, `[focus-helper]` (`STEAM + X`), & forced `d3d9=n`.
  - **Restored proven defaults:** **`wine-11.23-staging`** & **`UseTakeFocus="N"` / `GrabFullscreen="N"`** (auto-migrates `v1.5.7`).
- **`v1.5.4` – `v1.5.6` – Desktop GPU, Shader & Multiarch Fixes**
  - **`v1.5.4`:** Specific `DXVK_FILTER_DEVICE_NAME` for AMD laptop GPUs, `VK_DRIVER_FILES` alongside `VK_ICD_FILENAMES`, auto-repair for `-rc` builds on Steam Deck.
  - **`v1.5.5`:** Pre-launch check & auto-repair for native DX9 shader DLLs (`d3dcompiler_43`, `d3dx9`) incl. `WINEDLLOVERRIDES` precedence.
  - **`v1.5.6`:** Multiarch 32-bit Vulkan ICD detection for **AMD, Intel, and NVIDIA** on Debian/Ubuntu.

---

## 3. Next Steps & Community Feedback

- **Arch Linux (KDE Plasma Wayland):** Live test of **`v1.5.9`** (`self-update` → `install-runner --staging` → `wine-11.23-staging` + automatic X11 focus fix `N/N` & `lib32-libxi`).
- **Pop!_OS (current focus):** Gather feedback and logs covering Vulkan, hybrid GPU, and Wayland/COSMIC (incl. `install-runner --staging` + `ARES35_X11_FOCUS_FIX=1`, `100%` scaling, Virtual Desktop, `gamescope`).
- **SteamOS (Steam Deck):** Confirmed working in Gaming Mode – optional quick re-check in Desktop Mode with `libXi.so.6`, plus back buttons / Steam Cloud persistence.
- **Full Documentation:** Step-by-step guide with real GUI screenshots & troubleshooting flowchart in [`SETUP-GUIDE-EN.md`](SETUP-GUIDE-EN.md) / `ARES35-Linux-Setup-Guide-EN.pdf`.

> [!TIP]
> **Update to `v1.5.9`:** Click **Check Updates** in the Setup GUI or run `python3 ares35-linux.py self-update`. Game files, prefix, `ares35-local.json`, and mods remain untouched.
