# ARES-35 Linux – Community Status Report (`v1.5.10`)

**Date:** 2026-12-28 | **Project:** ARES-35 Linux (Firefall Open Beta `v0.7.1688`)

> [!NOTE]
> Short overview of currently tested Linux distributions, recent releases (`v1.5.4`–`v1.5.10`), and open testing items.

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
| **Pop!_OS** | 🟡 In Progress | **Current focus** – **`v1.5.10`** fixes `DXVK: No adapters found` on shared AMD PCI names (`Navi 32 [Radeon RX 7700 XT / 7800 XT]` + Raphael iGPU). Still testing: Wayland / COSMIC, `100%` scaling, Virtual Desktop & `gamescope`. |

---

## 2. Summary of Recent Releases (`v1.5.4` – `v1.5.10`)

- **`v1.5.10` – Fix for Shared AMD PCI Names (`RX 7700 XT / 7800 XT` → `DXVK: No adapters found`)**
  - On shared AMD PCI strings like `Navi 32 [Radeon RX 7700 XT / 7800 XT]`, `ares35-configure-hardware.py` previously picked the first model (`DXVK_FILTER_DEVICE_NAME="RX 7700"`), filtering out an installed RX 7800 XT completely.
  - Starting with **`v1.5.10`**: uses `vulkaninfo --summary` (if installed) for the exact model name (`RX 7800`), and for multiple slash-separated models alongside an iGPU safely falls back to **`"Radeon RX"`** (works across all RADV/Mesa/AMDVLK versions while excluding the iGPU).
- **`v1.5.9` – Arch/KDE Wayland Focus Fix, `libXi.so.6` Check, `--staging` & Username Warning**
  - Cross-distro `ensure_libxi32()` (`SteamLinuxRuntime*` fallback or `pacman`/`apt`/`dnf` hint), X11 focus fix (`UseTakeFocus="N"`/`GrabFullscreen="N"`) on Arch+KDE Wayland (`ARES35_X11_FOCUS_FIX=1` anywhere), `install-runner --staging` (`wine-11.23-staging`), & DE/EN username warning.
- **`v1.5.8` – Verified Steam Deck Gaming Mode Fix**
  - 32-bit `libXi.so.6` from `SteamLinuxRuntime_4` (`XInput2 2.2`, camera look @ `60 FPS`), `gamescope-explorer`, `[focus-helper]` (`STEAM + X`), forced `d3d9=n`, & `wine-11.23-staging` (`N/N`).
- **`v1.5.4` – `v1.5.6` – Desktop GPU, Shader & Multiarch Fixes**
  - `DXVK_FILTER_DEVICE_NAME` for AMD laptop GPUs & `VK_DRIVER_FILES` (`v1.5.4`), pre-launch native DX9 shader DLL check (`v1.5.5`), multiarch 32-bit Vulkan ICD detection for AMD/Intel/NVIDIA on Debian/Ubuntu (`v1.5.6`).

---

## 3. Next Steps & Community Feedback

- **Arch Linux (KDE Plasma Wayland):** Live test of **`v1.5.9`** (`self-update` → `install-runner --staging` → `wine-11.23-staging` + automatic X11 focus fix `N/N` & `lib32-libxi`).
- **Pop!_OS (current focus):** After **`v1.5.10`**, rerun `configure-hardware` (`DXVK_FILTER_DEVICE_NAME` → `RX 7800` / `Radeon RX`). Then continue testing Wayland/COSMIC (`install-runner --staging`, `ARES35_X11_FOCUS_FIX=1`, `100%` scaling).
- **SteamOS (Steam Deck):** Confirmed working in Gaming Mode – optional quick re-check in Desktop Mode with `libXi.so.6`, plus back buttons / Steam Cloud persistence.
- **Full Documentation:** Step-by-step guide with real GUI screenshots & troubleshooting flowchart in [`SETUP-GUIDE-EN.md`](SETUP-GUIDE-EN.md) / `ARES35-Linux-Setup-Guide-EN.pdf`.

> [!TIP]
> **Update to `v1.5.10`:** Click **Check Updates** in the Setup GUI or run `python3 ares35-linux.py self-update`. Game files, prefix, `ares35-local.json`, and mods remain untouched.
