# ARES-35 Linux – Community Status Report (`v1.5.11`)

**Date:** 2026-12-28 | **Project:** ARES-35 Linux (Firefall Open Beta `v0.7.1688`)

> [!NOTE]
> All 7 tested Linux distributions are now **✅ confirmed working** – including Steam Deck (SteamOS), Arch Linux (KDE Plasma Wayland), and Pop!_OS 26.04 (COSMIC, multi-monitor).

---

## 1. Compatibility Status by Distribution

| Distribution / Platform | Status | Current State & Notes |
|---|---|---|
| **Ubuntu** | ✅ Working | Confirmed running by community members; **`v1.5.6`** adds automatic detection for multiarch 32-bit Vulkan ICDs (AMD/Intel/NVIDIA). |
| **Debian** | ✅ Working | Confirmed running by community members; **`v1.5.6`** detects `libvulkan_radeon.so` / `libvulkan_intel.so` in `/usr/lib/i386-linux-gnu/`. |
| **Bazzite** | ✅ Working | Confirmed running by community members (desktop & hybrid GPUs, `Wine-Proton (Kron4ek) Latest` + `DXVK v2.6.2`). |
| **Fedora** | ✅ Working | Confirmed running by community members. |
| **SteamOS (Steam Deck)** | ✅ Working | Confirmed working in **Gaming Mode @ `60 FPS`** (DXVK `v2.6.2`). **`v1.5.8`** includes `wine-11.23-staging`, 32-bit `libXi.so.6` (`XInput2 2.2` / Raw Input for camera look), `gamescope-explorer`, `[focus-helper]` (`STEAM + X`), forced `d3d9=n`, and `UseTakeFocus="N"` / `GrabFullscreen="N"`. |
| **Arch Linux (KDE Plasma Wayland)** | ✅ Working | Confirmed with **`v1.5.9+`**: automatic X11 focus fix (`UseTakeFocus="N"` / `GrabFullscreen="N"`), cross-distro 32-bit `libXi.so.6` check (`lib32-libxi`), & `install-runner --staging` (`wine-11.23-staging`). |
| **Pop!_OS** | ✅ Working | Confirmed on Pop!_OS 26.04 + COSMIC (3 monitors, RX 7800 XT + Raphael iGPU): **`v1.5.11`** enables **`gamescope`**, X11 focus fix (`N/N`), `wine-11.23-staging` recommendation & 32-bit audio check automatically. |

---

## 2. Summary of Recent Releases (`v1.5.4` – `v1.5.11`)

- **`v1.5.11` – Automatic COSMIC / Pop!_OS Detection, `--gamescope` & 32-Bit Audio Check**
  - **Auto-Gamescope on COSMIC Wayland (`detect_cosmic_wayland()`, `should_use_gamescope()`):** Automatically wraps `FirefallClient.exe` in `gamescope` using primary monitor resolution (`xrandr`, else `1920x1080`; opt-in anywhere via `--gamescope`, disable with `--no-gamescope` / `ARES35_GAMESCOPE=0`, override via `ARES35_GAMESCOPE_RES`). Never nests when already inside Gamescope.
  - **X11 focus fix & runner:** Applies `UseTakeFocus="N"` / `GrabFullscreen="N"` automatically on COSMIC Wayland; fresh installs pick `wine-11.23-staging`.
  - **32-bit audio check (`check_32bit_audio_libs()`):** Friendly DE/EN hint to install `libpulse0:i386 libasound2-plugins:i386` if missing on Pop!_OS/Ubuntu/Debian.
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
> **Update to `v1.5.11`:** Click **Check Updates** in the Setup GUI or run `python3 ares35-linux.py self-update`. Game files, prefix, `ares35-local.json`, and mods remain untouched.
