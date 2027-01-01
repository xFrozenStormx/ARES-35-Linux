# ARES-35 Linux – Complete Setup Guide & Troubleshooting (as of `v1.5.15`)

This guide walks step by step through setting up **ARES-35 (Firefall Open Beta `v0.7.1688`)** on **Desktop Linux** and **Steam Deck / SteamOS** – including real GUI screenshots, workflow & troubleshooting diagrams, common errors, and the verified Steam Deck setup.

> [!NOTE]
> The German version is available in [`SETUP-GUIDE-DE.md`](SETUP-GUIDE-DE.md).  
> All commands and screenshots are sanitized without personal paths or email addresses.  
> **Current state:** Release **`v1.5.15`** (2027-01-01) – automatic X11 focus fix (`N/N`) & staging hint on **Bazzite (KDE Plasma Wayland)** + nested `drive_c` path warning, customizable **Addons Folder** (`v1.5.14`), **Mods Storage** & **Mod ZIPs Folder** (`v1.5.13`), proactive `gamescope` & 32-bit audio recommendations (`v1.5.12`), automatic COSMIC/Pop!_OS detection (`v1.5.11`), AMD PCI filter fix (`v1.5.10`) & Arch/KDE Wayland fix (`v1.5.9`).

### Current Community Status (`v1.5.15`, as of 2027-01-01)

| Distribution / Platform | Status | Notes |
|---|---|---|
| **Ubuntu** | ✅ Working | Community-confirmed (multiarch 32-bit Vulkan fix in `v1.5.6`) |
| **Debian** | ✅ Working | Community-confirmed (multiarch 32-bit Vulkan fix in `v1.5.6`) |
| **Bazzite** | ✅ Working | Community-confirmed (AMD/NVIDIA/hybrid setups, DXVK `v2.6.2`) |
| **Fedora** | ✅ Working | Community-confirmed |
| **SteamOS (Steam Deck)** | ✅ Working | Confirmed in Gaming Mode @ `60 FPS` (`v1.5.8+`: `wine-11.23-staging`, 32-bit `libXi.so.6`, `gamescope-explorer`, `[focus-helper]`, `d3d9=n`) |
| **Arch Linux (KDE Plasma Wayland)** | ✅ Working | Confirmed since `v1.5.9`: X11 focus fix (`UseTakeFocus="N"`/`GrabFullscreen="N"`), 32-bit `libXi.so.6` check (`lib32-libxi`) & `install-runner --staging` |
| **Pop!_OS** | ✅ Working | Confirmed on Pop!_OS 26.04 + COSMIC (multi-monitor): since `v1.5.11` automatic `gamescope`, focus fix `N/N`, `wine-11.23-staging` & 32-bit audio check |

*(Compact 1–2 page report for Discord: [`STATUS-REPORT-EN.md`](STATUS-REPORT-EN.md) / `ARES35-Linux-Status-Report-EN.pdf`.)*

---

## 1. Setup Flow at a Glance

```mermaid
flowchart TD
    A["Extract ARES35-Linux.zip & provide ARES35-Launcher.ps1"] --> B["Launch Setup GUI: python3 ares35-setup-gui.py"]
    B --> C{"Platform detected?"}
    C -->|"Desktop Linux"| D["Auto runner: Wine-Proton (Kron4ek) Latest"]
    C -->|"Steam Deck / SteamOS"| E["Auto runner: Kron4ek wine-11.23-staging (non-Proton)"]
    D --> F["Create 32-bit prefix + d3dcompiler_43, d3dx9, vcrun2008 + server.cer"]
    E --> F
    F --> G["Hardware detection: GPU, 32-bit Vulkan ICD, VK_DRIVER_FILES, DXVK v2.6.2"]
    G --> H["Write ares35-local.json + dxvk.conf"]
    H --> I{"Launch mode"}
    I -->|"Desktop Linux"| J["WebKitGTK launcher -> FirefallClient.exe"]
    I -->|"Steam Deck (Desktop Mode)"| K["Browser app mode -> explorer /desktop=ARES35,1280x800"]
    I -->|"Steam Deck (Gaming Mode)"| L["gamescope-explorer (1280x800) + libXi.so.6 + focus-helper"]
```

### Quick Start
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

> [!TIP]
> **1-Click Updates:** Click **Check Updates** (top-left of the Setup GUI) – or run `python3 ares35-linux.py self-update`. Your game files, `.wine32-prefix`, `ares35-local.json`, and installed mods are never touched.

---

## 2. What the GUIs Look Like

### Setup Assistant (`ares35-setup-gui.py`)
On **Desktop Linux**, the native GTK 4 window opens (with a Tkinter fallback). On **SteamOS / Steam Deck** (where WebKitGTK 6.0 is typically absent), a browser app-mode setup UI (`--web`) is also available.

![ARES-35 Setup GUI in English](images/setup-gui-en.png)

The **6 sections** at a glance:
1. **Folders & Launcher Package:** Choose your game folder (~12 GB, **warns if path length > 45 characters**) and `ARES35-Launcher.ps1`.
2. **ARES-35 Account (optional / for download & updates):** Used for downloading/patching; your password is **never stored**. Expand the invite section to redeem an invite code directly. *(Since `v1.5.9`: non-blocking DE/EN warning if username/login contains digits or special characters.)*
3. **Wine Runner (32-bit capable):** Automatic selection & installation (Desktop: `Wine-Proton (Kron4ek) Latest`; Steam Deck: `Kron4ek wine-11.23-staging`, non-Proton, **non-wow64**).
4. **Graphics, Hardware & DXVK v2.6.2:** Automatic GPU/Vulkan detection with mode selector (`DXVK` vs. `WineD3D`) and optional `DXVK_HUD`.
5. **Shortcuts (`.desktop`):** Creates desktop and application menu entries.
6. **Live Progress & Log:** Collapsible log showing runner, hardware, and DXVK setup details.

![Setup GUI: Hardware, DXVK and expanded log (DE)](images/setup-gui-hardware-log-de.png)

*(Tip: Use the top-right dropdown to switch languages live between **English** and **German**; community translation files in `locales/*.json` are loaded automatically.)*

### Original ARES-35 Launcher (`ares35-linux.py gui`)
On Desktop Linux, the original ARES-35 Launcher opens via **WebKitGTK 6.0** (on SteamOS it automatically falls back to **browser app mode**, e.g. Firefox Flatpak). The **“MODS (N)”** button sits directly in the bottom-left corner.

![Original ARES-35 Launcher window on Linux](images/launcher-ui.png)

### Native Linux Mod Manager (`mod-manager/ares35-mods.py`)
100% native Linux (GTK 4 + CLI) – **no Wine, no .NET, and no Meldii** required.

![Native ARES-35 Linux Mod Manager](images/mod-manager.png)

- **Lossless library & customizable folders:** Stores `.zip` archives in `<game-dir>/.ares35-mods/` by default for clean enable/disable without losing files. **Mods Storage** (`--mods-dir`, including a migration prompt), **Mod ZIPs Folder** (`--zips-dir`, default `~/Downloads`), and **Addons Folder** (`--addons-dir`, default `<game-dir>/system/gui/components/MainUI/Addons`, e.g. `~/Documents/Firefall/Addons` in your home directory, including symlink support) can all be freely chosen right inside the Mod Manager and are saved in `~/.config/ares35-linux/mod-manager.json` (the game folder is inherited from the Setup GUI / `--dir`).
- **Auto-detection:** Handles `melder_info.ini`, folder-based and flat archives, Windows backslashes, and `Quick Guide.txt` / `README.txt`.
- **Update protection:** `ares35-linux.py` automatically re-applies active mods after `install`/`update` (`reapply`).
- **Adopt manual addons:** Click **Scan** or run `python3 ares35-linux.py mods --dir <game-dir> scan --adopt`.

---

## 3. Desktop Linux: Hardware, Vulkan & DXVK (`v1.5.10`)

The hardware configurator (`ares35-configure-hardware.py`) runs automatically during `install`, or standalone:
```bash
python3 ares35-linux.py configure-hardware --dir ~/ARES35-Online
```

| System / GPU Type | What `ares35-configure-hardware.py` sets | Important Notes |
|---|---|---|
| **AMD (Single GPU)** | `VK_DRIVER_FILES` + `VK_ICD_FILENAMES` (`radeon_icd...`), `WINEDLLOVERRIDES=d3d9=n`, `DXVK v2.6.2` | **Never leave NVIDIA env vars** (`__NV_PRIME_RENDER_OFFLOAD`, `nvidia_icd...`) in `ares35-local.json`! 32-bit RADV is required (`mesa-vulkan-drivers.i686` / `lib32-vulkan-radeon` / `mesa-vulkan-drivers:i386`). |
| **AMD Hybrid / Laptop (iGPU + dGPU)** | Specific `DXVK_FILTER_DEVICE_NAME` (since `v1.5.10`: for shared PCI names like `RX 7700 XT / 7800 XT`, uses exact `vulkaninfo` model or **`Radeon RX`** instead of wrong first match `RX 7700`), `DRI_PRIME=1` **only** when the dGPU is not `boot_vga` | Prevents `DXVK: No adapters found` and `redhanded (error=0xd9172371)` caused by wrong/over-specific filters. |
| **NVIDIA (Single & Hybrid)** | `DXVK_FILTER_DEVICE_NAME=NVIDIA`, `WINEDLLOVERRIDES=d3d9=n;nvapi,nvapi64=d`, plus `__NV_PRIME_RENDER_OFFLOAD=1` + `__GLX_VENDOR_LIBRARY_NAME=nvidia` on hybrid laptops | Requires 32-bit NVIDIA Vulkan libraries (`xorg-x11-drv-nvidia-libs.i686` / `lib32-nvidia-utils`). |
| **Intel (Single & Hybrid)** | `DXVK_FILTER_DEVICE_NAME=Intel` (on hybrid), `WINEDLLOVERRIDES=d3d9=n` | Requires 32-bit Intel Vulkan (`mesa-vulkan-drivers.i686` / `lib32-vulkan-intel` / `mesa-vulkan-drivers:i386`). |
| **Debian / Ubuntu Multiarch** | Since **`v1.5.6`**, `_has_32bit_bare_library()` also detects single ICD JSON files with bare library names (`"library_path": "libvulkan_radeon.so"`, `libvulkan_intel.so`, `nvidia`) in `/usr/lib/i386-linux-gnu`, `/lib/i386-linux-gnu`, `/usr/lib32` & `/lib32` | Previously failed for AMD/Intel because only `vendor == "nvidia"` was checked. |

> [!IMPORTANT]
> Since **`v1.5.4`**, saved GPU/Vulkan settings in `ares35-local.json` (`VK_DRIVER_FILES`, `VK_ICD_FILENAMES`, `DXVK_FILTER_DEVICE_NAME`, `DRI_PRIME`, `__NV_PRIME_RENDER_OFFLOAD`, `__GLX_VENDOR_LIBRARY_NAME`) **override** stale inherited shell environment variables at launch – and `VK_ICD_FILENAMES` ↔ `VK_DRIVER_FILES` are mirrored automatically.

---

## 4. Steam Deck / SteamOS: Specifics & Verified Setup (`v1.5.8`)

`ares35-linux.py` detects Steam Deck automatically (`dmi:Valve/Jupiter` / SteamOS) and gates all Steam Deck fixes strictly to Steam Deck hardware – Desktop Linux remains unchanged.

### Default Automated Setup (`v1.5.8`)
- **Runner:** Kron4ek **`wine-11.23-staging`** (pure 32-bit-capable Wine Staging **without** Proton patches and **without** `wow64`). Since `v1.5.4`, mistakenly installed `-rc` builds (like `wine-12.0-rc2` from `v1.5.2`) are detected and replaced automatically; since **`v1.5.8`**, the broken-on-Deck `wine-11.12-staging` from `v1.5.7` is also automatically migrated back to `wine-11.23-staging`.
- **32-bit `libXi.so.6` (required for camera look):** SteamOS ships without `/usr/lib32/libXi.so.6`. Since **`v1.5.8`**, `ensure_steamdeck_libxi32()` automatically copies the 32-bit library from `SteamLinuxRuntime_4` (or `SteamLinuxRuntime*`) into `~/.local/share/ares35-linux/lib32/` and prepends it to `LD_LIBRARY_PATH` → `XInput2 2.2 available`, full camera look (right trackpad & right stick) @ `60 FPS`.
- **`winetricks` on read-only SteamOS:** Automatically uses **Protontricks Flatpak** (`com.github.Matoking.protontricks`), which bundles both `winetricks` and `cabextract`.
- **Launcher UI:** Because `WebKitGTK 6.0` is usually unavailable on SteamOS, the launcher automatically uses **browser app mode** (e.g., Firefox Flatpak).
- **Launch mode switching:**
  - **Desktop Mode (`desktop-explorer`):** `explorer /desktop=ARES35,1280x800` (avoids the portrait XWayland EDID `800x1280` and nested Gamescope/`libei` errors). Disable with `ARES35_STEAMDECK_DESKTOP=0`.
  - **Gaming Mode (`gamescope-explorer`, since `v1.5.8`):** `explorer /desktop=ARES35,1280x800` with `ENABLE_GAMESCOPE_WSI=0` / `DISABLE_GAMESCOPE_WSI=1` and `rd.videoMode "3"`, paired with `_start_steamdeck_focus_helper()` (`xdotool windowfocus` onto the Firefall window for `STEAM + X`) and forced `d3d9=n` (even when Steam pre-sets `WINEDLLOVERRIDES`).
  - **Wine-Proton guard:** If `Wine-Proton (Kron4ek)` is selected on Steam Deck, the `explorer /desktop` wrapper is skipped automatically with a warning.
- **X11 Driver Registry (`v1.5.8`):** Sets **`UseTakeFocus="N"`** and **`GrabFullscreen="N"`** (automatically migrates older `Y/Y` markers from `v1.5.7` back to `N/N`).
- **Recommended KWin configuration (Desktop Mode):**
  - **On-screen keyboard (`STEAM + X`):** Add `XwaylandEisNoPrompt=true` under `[Xwayland]` in `~/.config/kwinrc` (template: `steamdeck/configs/kwinrc-xwayland.snippet.ini`), then run `qdbus6 org.kde.KWin /KWin reconfigure`.
  - **Clean `1280x800` window:** Optional KWin rule in `steamdeck/configs/kwinrulesrc`.
- **Steam Deck controller:** Firefall `v0.7.1688` lacks full native gamepad bindings, and SteamOS lacks 32-bit `libSDL2-2.0.so.0`. Launch **via Steam** (`ARES-35 (Firefall)`) with the **`controller_neptune_wasd.vdf`** template (*Keyboard (WASD) and Mouse*) – set **Right Stick / Right Trackpad to “As Mouse”** (not *Mouse Region* and not *Joystick*).

---

## 5. Error Decision Tree & Troubleshooting

```mermaid
flowchart TD
    S["Issue at launch or in game"] --> Q1{"Which symptom?"}
    Q1 -->|"X Error: BadWindow (X_CreateWindow)"| F1["Check v1.5.4+ (wine-12.0-rc2 auto-repair). If still crashing: test ARES35_STEAMDECK_DESKTOP=0"]
    Q1 -->|"Dumptruck / vkd3d OOM / pdh.dll"| F2["v1.5.5+: [DX9 Shader Check] verifies native d3dcompiler_43 & d3dx9; otherwise rerun setup-prefix"]
    Q1 -->|"Failed to initialize redhanded (0xd9172371)"| F3["Wrong GPU on hybrid laptop: run v1.5.4+ configure-hardware & verify DXVK_FILTER_DEVICE_NAME"]
    Q1 -->|"32-bit Vulkan not found (Debian/Ubuntu AMD/Intel)"| F4["Update to v1.5.6+ (multiarch bare-lib detection) & check libvulkan_*.so in i386-linux-gnu"]
    Q1 -->|"Brief 'Please wait' on login"| F5["Check server.cer / CA bundle, restart once, or capture a --debug log"]
    Q1 -->|"No camera look / whitescreen / STEAM+X (Steam Deck)"| F6["Update to v1.5.8+: libXi.so.6, gamescope-explorer, focus-helper & d3d9=n (see Section 6)"]
```

### Common Errors in Detail

| Error / Symptom | Root Cause | Solution |
|---|---|---|
| **`Failed to initialize redhanded (error=0xd9172371)`** | On hybrid laptops, DXVK picked the iGPU instead of the dGPU (or `DXVK_FILTER_DEVICE_NAME` was too generic for AMD laptop suffixes like `RX 6600M`). | On `v1.5.4+`, run `python3 ares35-linux.py configure-hardware --dir <game-dir>`. Confirm `VK_DRIVER_FILES`, `VK_ICD_FILENAMES`, and `DXVK_FILTER_DEVICE_NAME` point to the dGPU. |
| **“Cannot find 32-bit Vulkan” (Debian/Ubuntu, AMD/Intel)** | Single `radeon_icd.json` / `intel_icd.json` with bare filename (`libvulkan_radeon.so`) was not recognized before `v1.5.6`. | Update to **`v1.5.6+`** and rerun `configure-hardware`. Verify `libvulkan_radeon.so` exists in `/usr/lib/i386-linux-gnu/` (`mesa-vulkan-drivers:i386`). |
| **Black particle squares / poor FPS** | DXVK is inactive (silent WineD3D fallback) or NVIDIA env vars leaked onto an AMD setup. | Run `ares35-configure-hardware.py` and enable `--hud` briefly (confirm `DXVK v2.6.2` and the right GPU). |
| **Steam Deck: blank blue Wine desktop** | `Wine-Proton (Kron4ek)` ran inside `explorer /desktop`. | Switch to `Kron4ek wine-11.23-staging` (`python3 ares35-linux.py install-runner`). |
| **Steam Deck: `X Error: BadWindow (X_CreateWindow)`** | **Case 1 (`v1.5.2`):** `wine-12.0-rc2-staging` was mistakenly downloaded into `wine-11.23-staging`.<br>**Case 2 (even on `v1.5.4+`):** `explorer /desktop=ARES35,1280x800` fails on some SteamOS/XWayland builds. | **Case 1:** `v1.5.4+` auto-repairs (`install-runner --force` forces reinstall).<br>**Case 2:** Launch with **`ARES35_STEAMDECK_DESKTOP=0`** and set **Borderless Window** in game. |
| **Dumptruck crash: `vkd3d_realloc Out of memory` / `d3dbc_operand_from_vsir` / `pdh.dll`** | Wine uses builtin `vkd3d-shader` instead of native `d3dcompiler_43.dll` / `d3dx9_43.dll` (or missing `d3dcompiler_43=n,b` override). `pdh.dll` is typically triggered afterward by the crash reporter. | **`v1.5.5+`** automatically checks both DLLs (including `MZ` PE header), attempts repair via `winetricks`/Protontricks, and fixes `WINEDLLOVERRIDES`. Manual: `rm -f <prefix>/.ares35-winetricks-done && python3 ares35-linux.py setup-prefix --dir <game-dir>`. *(Disable with `ARES35_SKIP_DX9_AUTOFIX=1`.)* |
| **In-game login: brief “Please wait”, then nothing happens** | Usually transient login/session state, missing `server.cer` in the Wine Root store, or digits/special characters in username. | Restart once; if it persists, verify `server.cer`, `.ares35-cert-reg-installed`, and `ares35-ca-bundle.pem`. For new accounts, prefer letters only (`A–Z`) (`v1.5.9+` warns automatically). |
| **Arch/KDE Wayland (or COSMIC): freeze on `Options` / typing** | `Wine-Proton (Kron4ek)` under Wayland/XWayland, missing `UseTakeFocus="N"`/`GrabFullscreen="N"`, or missing 32-bit `libXi.so.6`. | Update to **`v1.5.9+`**: run `python3 ares35-linux.py install-runner --staging` and test with `wine-11.23-staging` (focus fix applies automatically on Arch+KDE Wayland, or set `ARES35_X11_FOCUS_FIX=1`). On Arch also run `sudo pacman -S lib32-libxi`. |
| **`DXVK: No adapters found` despite 32-bit Vulkan installed (AMD)** | Shared PCI string like `Navi 32 [Radeon RX 7700 XT / 7800 XT]` produced a wrong `DXVK_FILTER_DEVICE_NAME` before `v1.5.10` (`RX 7700` on an RX 7800 XT). | Update to **`v1.5.10+`** (`self-update`) and rerun `python3 ares35-linux.py configure-hardware --dir <game-dir>`. |
| **Pop!_OS / COSMIC (multi-monitor): cannot click or scroll EULA** | COSMIC/XWayland passes broken pointer/focus state to Firefall on multi-monitor setups. | Since **`v1.5.11`**, launches automatically inside **`gamescope`** (just `sudo apt install gamescope`; opt-in anywhere via `--gamescope`, disable via `--no-gamescope`, custom size via `ARES35_GAMESCOPE_RES=WxH`). |
| **No audio on Pop!_OS / Ubuntu / Debian (`mmdevapi:init_driver`)** | Missing 32-bit audio libraries for 32-bit Wine. | Install `sudo apt install libpulse0:i386 libasound2-plugins:i386`. |
| **Steam Deck (`v1.5.7`): no keyboard input / unclickable UI** | Experimental `wine-11.12-staging` + `UseTakeFocus="Y"` / `GrabFullscreen="Y"` from `v1.5.7`. | Update to **`v1.5.8+`** – automatically migrates back to **`wine-11.23-staging`** and **`N/N`**. |
| **Squad member icons disappear on map** | Not a Linux/Wine/mod bug – server entity streaming range (~200–300 m) + client `EntityRules.lua`. | Workaround: Have the squad leader place a squad waypoint (always globally visible). |

---

## 6. Steam Deck: Verified Root Causes & Resolution (`v1.5.8`)

> [!TIP]
> **Status: ✅ Verified in Gaming Mode (`v1.5.8`, 2026-12-27).**  
> With **`wine-11.23-staging`**, locally staged **32-bit `libXi.so.6`**, **`gamescope-explorer`**, and **`[focus-helper]`**, login, on-screen keyboard (`STEAM + X`), controller, and camera look run stably at **`1280x800` / `60 FPS`**.

### Verified Root Causes & Fixes (`v1.5.8`)
1. **No camera look / dead mouse turning (root cause):**
   - SteamOS lacks `/usr/lib32/libXi.so.6`. Without it, `wine-11.23-staging` could not load XInput 2.0 / `XI_RawMotion` (0 relative `WM_INPUT` mouse deltas). *(The earlier Wine 11.13+ RawInput refactor hypothesis is superseded.)*
   - **Fix (`ensure_steamdeck_libxi32()`):** Copies 32-bit `libXi.so.6*` from `SteamLinuxRuntime_4` (or `SteamLinuxRuntime*`) into `~/.local/share/ares35-linux/lib32/` and prepends it to `LD_LIBRARY_PATH` → `XInput2 2.2 available` (verified: `6,776` relative mouse deltas, `60 FPS`).
2. **Whitescreen / blackscreen in Gaming Mode:**
   - WineD3D fallback (when Steam pre-set `WINEDLLOVERRIDES`) and `direct-gamescope` hanging before swapchain creation.
   - **Fix:** Forces `d3d9=n` in `build_runner_env()`, sets `ENABLE_GAMESCOPE_WSI=0` / `DISABLE_GAMESCOPE_WSI=1`, and launches via **`gamescope-explorer`** (`explorer /desktop=ARES35,1280x800` + `rd.videoMode "3"`).
3. **No keyboard input in password field (`STEAM + X`):**
   - The virtual desktop container (`explorer.exe`) retained X11 focus.
   - **Fix:** `_start_steamdeck_focus_helper()` runs `xdotool windowfocus` onto the `Firefall` window.
4. **Rollback from `v1.5.7` (`wine-11.12-staging` + `Y/Y`):**
   - `wine-11.12-staging` and `UseTakeFocus="Y"` / `GrabFullscreen="Y"` caused missing keyboard input / unclickable UI on real Steam Deck hardware. `v1.5.8` automatically migrates back to **`wine-11.23-staging`** and **`UseTakeFocus="N"` / `GrabFullscreen="N"`**.

### Optional Remaining Checks (Desktop Mode)
- Quick re-check in **Desktop Mode** with `libXi.so.6` enabled (incl. external keyboard `WASD` and auto-hiding panel).
- Optional: map back buttons (`L4`/`R4`/`L5`/`R5`) in Steam Input; verify Steam Cloud persistence of `configset_controller_neptune.vdf`.

### Diagnostic Command (if needed)
```bash
WINEDEBUG=+rawinput,+cursor,+clipping,+event python3 ares35-linux.py play --dir "<game-dir>" 2>&1 \
  | grep -i -E "libXi|XInput|RawMotion|valuator|ClipCursor|Grab|FocusIn|FocusOut|rawinput" \
  | head -n 200
```

---

## 7. Further Documentation
- [`README-EN.md`](../README-EN.md) | [`README-DE.md`](../README-DE.md)
- [`GRAPHICS-TROUBLESHOOTING-EN.md`](../GRAPHICS-TROUBLESHOOTING-EN.md) | [`GRAPHICS-TROUBLESHOOTING-DE.md`](../GRAPHICS-TROUBLESHOOTING-DE.md)
- [`QUICKSTART-DE-EN.txt`](../QUICKSTART-DE-EN.txt)
- [`mod-manager/README-EN.md`](../mod-manager/README-EN.md) | [`mod-manager/README-DE.md`](../mod-manager/README-DE.md)
- [`steamdeck/README.md`](../steamdeck/README.md)
