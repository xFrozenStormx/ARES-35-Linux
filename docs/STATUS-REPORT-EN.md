# ARES-35 Linux – Community Status Report (`v1.5.6`)

**Date:** 2026-12-26 | **Project:** ARES-35 Linux (Firefall Open Beta `v0.7.1688`)

> [!NOTE]
> Short overview of currently tested Linux distributions, recent hotfixes (`v1.5.4`–`v1.5.6`), and open testing items.

---

## 1. Compatibility Status by Distribution

| Distribution / Platform | Status | Current State & Notes |
|---|---|---|
| **Ubuntu** | ✅ Working | Confirmed running by community members; **`v1.5.6`** adds automatic detection for multiarch 32-bit Vulkan ICDs (AMD/Intel/NVIDIA). |
| **Debian** | ✅ Working | Confirmed running by community members; **`v1.5.6`** detects `libvulkan_radeon.so` / `libvulkan_intel.so` in `/usr/lib/i386-linux-gnu/`. |
| **Bazzite** | ✅ Working | Confirmed running by community members (desktop & hybrid GPUs, `Wine-Proton (Kron4ek) Latest` + `DXVK v2.6.2`). |
| **Fedora** | ✅ Working | Confirmed running by community members. |
| **SteamOS (Steam Deck)** | 🟡 In Progress | Launch, login, movement & firing work with **`v1.5.5+`** (using `ARES35_STEAMDECK_DESKTOP=0` + Borderless). **Still open:** camera look (mouse/joystick) & Alt+Tab input freeze → testing `wine-11.12-staging` + `GrabFullscreen="Y"` / `UseTakeFocus="Y"`. |
| **Pop!_OS** | 🟡 In Progress | Under investigation – including potential tests around **Vulkan drivers, hybrid GPU switching, and Wayland / COSMIC**. |

---

## 2. Summary of Recent Hotfixes (`v1.5.4` – `v1.5.6`)

- **`v1.5.4` – Laptop GPU Filter, `VK_DRIVER_FILES` & Steam Deck Runner Auto-Repair**
  - AMD laptop GPUs with suffixes (e.g. `RX 6600M`, `RX 6700S`, `RX 6850M XT`, `RX 7600XT`) now receive a specific `DXVK_FILTER_DEVICE_NAME` (prevents `Failed to initialize redhanded (error=0xd9172371)` caused by picking the wrong GPU).
  - Sets modern `VK_DRIVER_FILES` alongside legacy `VK_ICD_FILENAMES`, and lets saved GPU/Vulkan values in `ares35-local.json` override stale shell env vars.
  - Detects and automatically replaces mistakenly installed `-rc` builds on Steam Deck (e.g. `wine-12.0-rc2` inside `wine-11.23-staging`) using both metadata and `wine --version` checks.
- **`v1.5.5` – Pre-Launch Native DX9 Shader DLL Check (`d3dcompiler_43`, `d3dx9`)**
  - Verifies genuine native Windows PE DLLs (`MZ` header) in the 32-bit prefix before launch and attempts automatic repair via `winetricks`/Protontricks (fixes Dumptruck/OOM crashes caused by Wine's builtin `vkd3d-shader`).
  - Fixes `WINEDLLOVERRIDES` (`d3dcompiler_43=n,b`) respecting Wine's precedence (`WINEDLLOVERRIDES` > `user.reg`).
- **`v1.5.6` – Debian/Ubuntu Multiarch 32-Bit Vulkan ICDs (AMD & Intel)**
  - Recognizes single ICD JSON files with bare filenames (`"library_path": "libvulkan_radeon.so"`, etc.) for **AMD, Intel, and NVIDIA** (previously NVIDIA only), checking `/usr/lib/i386-linux-gnu`, `/lib/i386-linux-gnu`, `/usr/lib32`, and `/lib32`.

---

## 3. Next Steps & Community Feedback

- **SteamOS (Steam Deck):** Complete live testing of Kron4ek **`wine-11.12-staging`** (pre-Wine-11.13 RawInput refactor) with `GrabFullscreen="Y"` and `UseTakeFocus="Y"` in Desktop Mode & Gaming Mode, then update defaults in `ares35-linux.py`.
- **Pop!_OS:** Gather feedback and logs covering Vulkan detection, hybrid GPU behavior, and Wayland/COSMIC.
- **Full Documentation:** Step-by-step guide with real GUI screenshots & troubleshooting flowchart in [`SETUP-GUIDE-EN.md`](SETUP-GUIDE-EN.md) / `ARES35-Linux-Setup-Guide-EN.pdf`.

> [!TIP]
> **Update to `v1.5.6`:** Click **Check Updates** in the Setup GUI or run `python3 ares35-linux.py self-update`. Game files, prefix, `ares35-local.json`, and mods remain untouched.
