# ARES-35 Linux – Complete Setup Guide & Troubleshooting (as of `v1.5.6`)

This guide walks step by step through setting up **ARES-35 (Firefall Open Beta `v0.7.1688`)** on **Desktop Linux** and **Steam Deck / SteamOS** – including real GUI screenshots, workflow & troubleshooting diagrams, common errors, and Steam Deck workarounds.

> [!NOTE]
> The German version is available in [`SETUP-GUIDE-DE.md`](SETUP-GUIDE-DE.md).  
> All commands and screenshots are sanitized without personal paths or email addresses.

### Current Community Status (`v1.5.6`)

| Distribution / Platform | Status | Notes |
|---|---|---|
| **Ubuntu** | ✅ Working | Community-confirmed (multiarch 32-bit Vulkan fix in `v1.5.6`) |
| **Debian** | ✅ Working | Community-confirmed (multiarch 32-bit Vulkan fix in `v1.5.6`) |
| **Bazzite** | ✅ Working | Community-confirmed (AMD/NVIDIA/hybrid setups, DXVK `v2.6.2`) |
| **Fedora** | ✅ Working | Community-confirmed |
| **SteamOS (Steam Deck)** | 🟡 In Progress | Login, movement & firing work; camera look (mouse/joystick) & Alt+Tab under test (`wine-11.12-staging`, `GrabFullscreen`/`UseTakeFocus=Y`) |
| **Pop!_OS** | 🟡 In Progress | Under investigation (possible Vulkan / hybrid GPU / Wayland / COSMIC tests) |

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
    I -->|"Steam Deck (Gaming Mode)"| L["Directly inside Steam's native Gamescope (1280x800)"]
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
2. **ARES-35 Account (optional / for download & updates):** Used for downloading/patching; your password is **never stored**. Expand the invite section to redeem an invite code directly.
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

- **Lossless library:** Stores `.zip` archives in `<game-dir>/.ares35-mods/` for clean enable/disable without losing files.
- **Auto-detection:** Handles `melder_info.ini`, folder-based and flat archives, Windows backslashes, and `Quick Guide.txt` / `README.txt`.
- **Update protection:** `ares35-linux.py` automatically re-applies active mods after `install`/`update` (`reapply`).
- **Adopt manual addons:** Click **Scan** or run `python3 ares35-linux.py mods --dir <game-dir> scan --adopt`.

---

## 3. Desktop Linux: Hardware, Vulkan & DXVK (`v1.5.6`)

The hardware configurator (`ares35-configure-hardware.py`) runs automatically during `install`, or standalone:
```bash
python3 ares35-linux.py configure-hardware --dir ~/ARES35-Online
```

| System / GPU Type | What `ares35-configure-hardware.py` sets | Important Notes |
|---|---|---|
| **AMD (Single GPU)** | `VK_DRIVER_FILES` + `VK_ICD_FILENAMES` (`radeon_icd...`), `WINEDLLOVERRIDES=d3d9=n`, `DXVK v2.6.2` | **Never leave NVIDIA env vars** (`__NV_PRIME_RENDER_OFFLOAD`, `nvidia_icd...`) in `ares35-local.json`! 32-bit RADV is required (`mesa-vulkan-drivers.i686` / `lib32-vulkan-radeon` / `mesa-vulkan-drivers:i386`). |
| **AMD Hybrid / Laptop (iGPU + dGPU)** | Specific `DXVK_FILTER_DEVICE_NAME` (since `v1.5.4` includes laptop suffixes such as `RX 6600M`, `RX 6700S`, `RX 6850M XT`, `RX 7600XT`), `DRI_PRIME=1` **only** when the dGPU is not `boot_vga` | Prevents `Failed to initialize redhanded (error=0xd9172371)` when DXVK accidentally picks the iGPU. |
| **NVIDIA (Single & Hybrid)** | `DXVK_FILTER_DEVICE_NAME=NVIDIA`, `WINEDLLOVERRIDES=d3d9=n;nvapi,nvapi64=d`, plus `__NV_PRIME_RENDER_OFFLOAD=1` + `__GLX_VENDOR_LIBRARY_NAME=nvidia` on hybrid laptops | Requires 32-bit NVIDIA Vulkan libraries (`xorg-x11-drv-nvidia-libs.i686` / `lib32-nvidia-utils`). |
| **Intel (Single & Hybrid)** | `DXVK_FILTER_DEVICE_NAME=Intel` (on hybrid), `WINEDLLOVERRIDES=d3d9=n` | Requires 32-bit Intel Vulkan (`mesa-vulkan-drivers.i686` / `lib32-vulkan-intel` / `mesa-vulkan-drivers:i386`). |
| **Debian / Ubuntu Multiarch** | Since **`v1.5.6`**, `_has_32bit_bare_library()` also detects single ICD JSON files with bare library names (`"library_path": "libvulkan_radeon.so"`, `libvulkan_intel.so`, `nvidia`) in `/usr/lib/i386-linux-gnu`, `/lib/i386-linux-gnu`, `/usr/lib32` & `/lib32` | Previously failed for AMD/Intel because only `vendor == "nvidia"` was checked. |

> [!IMPORTANT]
> Since **`v1.5.4`**, saved GPU/Vulkan settings in `ares35-local.json` (`VK_DRIVER_FILES`, `VK_ICD_FILENAMES`, `DXVK_FILTER_DEVICE_NAME`, `DRI_PRIME`, `__NV_PRIME_RENDER_OFFLOAD`, `__GLX_VENDOR_LIBRARY_NAME`) **override** stale inherited shell environment variables at launch – and `VK_ICD_FILENAMES` ↔ `VK_DRIVER_FILES` are mirrored automatically.

---

## 4. Steam Deck / SteamOS: Specifics & Workarounds

`ares35-linux.py` detects Steam Deck automatically (`dmi:Valve/Jupiter` / SteamOS) and gates all Steam Deck fixes strictly to Steam Deck hardware – Desktop Linux remains unchanged.

### Default Automated Setup (`v1.5.6`)
- **Runner:** Kron4ek **`wine-11.23-staging`** (pure 32-bit-capable Wine Staging **without** Proton patches and **without** `wow64`). Since `v1.5.4`, mistakenly installed `-rc` builds (like `wine-12.0-rc2` from `v1.5.2`) are detected and replaced automatically.
- **`winetricks` on read-only SteamOS:** Automatically uses **Protontricks Flatpak** (`com.github.Matoking.protontricks`), which bundles both `winetricks` and `cabextract`.
- **Launcher UI:** Because `WebKitGTK 6.0` is usually unavailable on SteamOS, the launcher automatically uses **browser app mode** (e.g., Firefox Flatpak).
- **Launch mode switching:**
  - **Desktop Mode:** `explorer /desktop=ARES35,1280x800` (avoids the portrait XWayland EDID `800x1280` and nested Gamescope/`libei` errors). Disable with `ARES35_STEAMDECK_DESKTOP=0`.
  - **Gaming Mode:** Launches directly inside Steam's native **Gamescope** (`1280x800`, no double nesting).
  - **Wine-Proton guard:** If `Wine-Proton (Kron4ek)` is selected on Steam Deck, the `explorer /desktop` wrapper is skipped automatically with a warning.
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
    Q1 -->|"No camera look / Alt+Tab freezes input (Steam Deck)"| F6["Set Borderless in game; see 'Testing / Experimental' below (wine-11.12-staging + GrabFullscreen/UseTakeFocus=Y)"]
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
| **In-game login: brief “Please wait”, then nothing happens** | Usually transient login/session state or missing `server.cer` in the Wine Root store. | Restart once; if it persists, verify `server.cer`, `.ares35-cert-reg-installed`, and `ares35-ca-bundle.pem`, or run with `--debug`. |
| **Squad member icons disappear on map** | Not a Linux/Wine/mod bug – server entity streaming range (~200–300 m) + client `EntityRules.lua`. | Workaround: Have the squad leader place a squad waypoint (always globally visible). |

---

## 6. Steam Deck: Camera Look (Mouse/Joystick) & Alt+Tab – *(Testing / Experimental)*

> [!WARNING]
> **Status: Testing / Experimental (not yet changed as default in `v1.5.6`).**  
> Findings come from disassembling `FirefallClient.exe` and comparing `wine-11.0 (Proton)` against `wine-11.19` / `12.0-rc2 (Staging)`. Live Steam Deck confirmation is still pending.

### Reported Symptoms
- Login, character creation, movement (`WASD`), fire (`LMB`), alt-fire (`RMB`), and UI cursor work.
- **Camera look / turning** does not respond to mouse or joystick (Desktop Mode & Gaming Mode).
- **Alt+Tab** out and back in (even in Borderless mode) stops **all** input permanently.

### Root Causes Identified
1. **Wine 11.13+ RawInput refactor (`wine-11.23-staging`):**
   - `FirefallClient.exe` reads camera look **exclusively** from `WM_INPUT` (`lLastX`/`lLastY`), with no fallback to `WM_MOUSEMOVE` or DirectInput.
   - From Wine 11.13+, `MotionNotify` passes `empty_raw = {0, 0}` in `wineserver`, and `update_relative_valuators()` strictly rejects `XIModeAbsolute` valuators. Under XWayland (KWin & Gamescope), the default `xwayland-pointer` uses `XIModeAbsolute` → `(0, 0)`.
2. **`GrabFullscreen="N"` (Desktop Mode / Virtual Desktop / Multi-monitor):**
   - Blocks `XGrabPointer` clipping in `win32u.so:clip_fullscreen_window()`, preventing XWayland from enabling pointer lock.
3. **`UseTakeFocus="N"` (Alt+Tab full input loss):**
   - Disables `WM_TAKE_FOCUS`, causing `X11DRV_FocusIn` to discard KWin's Alt+Tab `NotifyGrab`/`NotifyUngrab` events so `OnAppActivate` never fires.

### Workaround Under Test (Experimental)
1. **Test a pre-11.13 runner side-by-side:** Kron4ek **`wine-11.12-staging`** (`wine-11.12-staging-amd64.tar.xz`, **non-wow64!**) – or in Gaming Mode, test Steam's built-in Proton via Steam compatibility settings.
2. **Adjust Wine registry (reversible):**
   ```bash
   WINEPREFIX="<game-dir>/.wine32-prefix" \
     "$HOME/.local/share/ares35-linux/runners/wine-11.12-staging/bin/wine" \
     reg add 'HKCU\Software\Wine\X11 Driver' /v GrabFullscreen /t REG_SZ /d Y /f

   WINEPREFIX="<game-dir>/.wine32-prefix" \
     "$HOME/.local/share/ares35-linux/runners/wine-11.12-staging/bin/wine" \
     reg add 'HKCU\Software\Wine\X11 Driver' /v UseTakeFocus /t REG_SZ /d Y /f
   ```
3. **In game:** Test Borderless Window (`rd.videoMode "3"`); in Gaming Mode also compare exclusive fullscreen (`rd.videoMode "1"`).
4. **Diagnostic log (if issues persist):**
   ```bash
   WINEDEBUG=+rawinput,+cursor,+clipping,+event ARES35_STEAMDECK_DESKTOP=0 python3 ares35-linux.py play --dir "<game-dir>" 2>&1 \
     | grep -i -E "RawMotion|valuator|ClipCursor|clip_fullscreen|clipping|Grab|FocusIn|FocusOut|WM_TAKE_FOCUS|rawinput" \
     | head -n 200
   ```

---

## 7. Further Documentation
- [`README-EN.md`](../README-EN.md) | [`README-DE.md`](../README-DE.md)
- [`GRAPHICS-TROUBLESHOOTING-EN.md`](../GRAPHICS-TROUBLESHOOTING-EN.md) | [`GRAPHICS-TROUBLESHOOTING-DE.md`](../GRAPHICS-TROUBLESHOOTING-DE.md)
- [`QUICKSTART-DE-EN.txt`](../QUICKSTART-DE-EN.txt)
- [`mod-manager/README-EN.md`](../mod-manager/README-EN.md) | [`mod-manager/README-DE.md`](../mod-manager/README-DE.md)
- [`steamdeck/README.md`](../steamdeck/README.md)
