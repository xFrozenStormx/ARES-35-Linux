# ARES-35 (Firefall) on Linux – Graphics & DXVK Troubleshooting Guide

This guide documents how to get **ARES-35** (Firefall Open Beta `v0.7.1688`, 32-bit Direct3D 9) running smoothly at **60 FPS** with **DXVK** on Linux — and how to fix all known Linux graphics issues:
- Immediate DXVK startup crashes (`0xc0000005` / `Read failure at 0x00000000`)
- Black square particles, missing water textures, mangled character models & low FPS (<20 FPS)
- Angle-dependent disappearing entities (player, NPCs, enemies, Thumpers, LED billboards, terminals)

---

## 1. Recommended Working Setup (60 FPS, Clean Visuals, No Pop-Out)

- **Wine Prefix:** 32-bit (`WINEARCH=win32`) — required so Firefall launches 32-bit `RedHanded.exe` instead of 64-bit WoW64 `64\RedHanded.exe`.
- **Wine Runner:** **Wine-Proton (Kron4ek) Latest** (non-wow64; **automatically** downloaded by `ares35-setup-gui.py` or `ares35-linux.py install` / `install-runner` — Lutris is not required).
- **Required Runtimes (in prefix):**
  ```bash
  winetricks -q d3dcompiler_43 d3dx9 vcrun2008
  ```
- **DXVK:** **DXVK v2.6.2** (32-bit `x32/d3d9.dll` in `<prefix>/drive_c/windows/system32/d3d9.dll` — automatically installed right after hardware configuration, or manually via `python3 ares35-linux.py install-dxvk --dir "<game_dir>"`).
- **Local Shim:** `<game_dir>/system/bin/d3d9.dll` is automatically renamed to `d3d9.dll.gatefix.bak` (see Section 2).

### Required Environment Variables
*(Tip: `python3 ares35-setup-gui.py` or `python3 ares35-configure-hardware.py --dir "/path/to/ARES35-Online"` automatically detects NVIDIA/AMD/Intel GPUs and 32-bit Vulkan ICDs, writes `ares35-local.json`, and installs DXVK v2.6.2 right after.)*
```bash
WINEARCH=win32
WINEDLLOVERRIDES="d3d9=n;nvapi,nvapi64=d"   # "d3d9=n" is sufficient on AMD/Intel
DXVK_CONFIG_FILE="/path/to/ARES35-Online/dxvk.conf"
LC_ALL=C

# For AMD GPUs (32-bit RADV required, do NOT set NVIDIA variables!):
VK_ICD_FILENAMES=/usr/share/vulkan/icd.d/radeon_icd.i686.json
# Only on hybrid laptops with a discrete AMD GPU, also add: DRI_PRIME=1

# For hybrid Intel + NVIDIA laptops (adjust ICD path for your distro):
DXVK_FILTER_DEVICE_NAME=NVIDIA
VK_ICD_FILENAMES=/usr/share/vulkan/icd.d/nvidia_icd.i686.json
__NV_PRIME_RENDER_OFFLOAD=1
__GLX_VENDOR_LIBRARY_NAME=nvidia
```

### Recommended `dxvk.conf`
Also included in this package as [dxvk.conf](./dxvk.conf). Place it in your `ARES35-Online` folder and point `DXVK_CONFIG_FILE` to it:
```ini
# DXVK config for ARES-35 (Firefall DX9 32-bit)
d3d9.maxAvailableMemory = 2048
d3d9.floatEmulation = Strict
d3d9.invariantPosition = True
```

---

## 2. Fixing the Immediate DXVK Startup Crash (`0xc0000005` / `Read failure at 0x00000000`)

### Symptom
When enabling DXVK (`WINEDLLOVERRIDES="d3d9=n"`), `FirefallClient.exe` crashes immediately after creating its initial dummy D3D9 device (before `console.log` is even created), with RedHanded reporting:
```text
Terminating on 2nd-chance exception with code 0xc0000005
Read failure at 0x00000000
```

### Root Cause
ARES-35 ships a small (~18 KB) local `d3d9.dll` wrapper (`d3d9shim v5` / `mode=gatefix`, controlled by `a35-gatefix.txt`) inside `system/bin/`. When `d3d9=native` is set, Wine loads `system/bin/d3d9.dll` first; the shim then loads `system32/d3d9.dll` (DXVK) and patches DXVK's `IDirect3D9` / `IDirect3DDevice9` vtables, causing the crash.

### Fix
Rename the local shim so Wine loads DXVK directly (keep it as a `.bak` so you can restore it anytime):
```bash
mv /path/to/ARES35-Online/system/bin/d3d9.dll /path/to/ARES35-Online/system/bin/d3d9.dll.gatefix.bak
```
*(Note: Applying an ARES-35 patch may recreate `system/bin/d3d9.dll`; if DXVK starts crashing again after an update, rename it again.)*

---

## 3. Fixing Black Square Particles, Missing Water Textures & Mangled Character Models

### Symptoms
- Particles (muzzle flash, explosions, thruster flames, smoke) render as **solid black squares/blobs**.
- Water surfaces render as **flat, untextured blue/grey planes**.
- Character/NPC meshes have **spiky/corrupted triangles** (and `err:d3d_shader:shader_glsl_load_sampler_handles No uniform location at 1, vs_sampler1` in Wine logs).
- Framerate stays **under 20 FPS** even on dedicated GPUs.

### Root Cause
1. **WineD3D OpenGL** struggles with Firefall's 16-bit Vertex Texture Fetch (VTF) skinning (`vs_sampler1`), depth-texture sampling (`TEXFMT_INTZ`), and D3D9 render targets.
2. Very old **DXVK v1.10.3** or a **stale `shaders.shdpak` shader cache** compiled under WineD3D can carry over broken shaders.

### Fix
1. Switch from WineD3D to **DXVK v2.6.2** (after disabling `system/bin/d3d9.dll` as described in Section 2).
   - **Important for AMD GPUs:** Do **not** leave NVIDIA variables (`DXVK_FILTER_DEVICE_NAME=NVIDIA`, `nvidia_icd...`, `__NV_PRIME_RENDER_OFFLOAD`) in `ares35-local.json` — otherwise DXVK finds no Vulkan GPU and silently falls back to WineD3D! Also ensure the **32-bit RADV driver** is installed (`mesa-vulkan-drivers.i686` / `lib32-vulkan-radeon` / `mesa-vulkan-drivers:i386`).
   - Run `python3 ares35-configure-hardware.py --dir "<game_dir>" --hud` to generate the right config automatically and verify via the top-left HUD (`RADV ...` / `NVIDIA ...`) that DXVK is actually active.
2. **Clear Firefall's shader cache** so all shaders recompile cleanly under DXVK:
   ```bash
   rm -f "<prefix>/drive_c/users/"*/"AppData/Local/Red 5 Studios/ARES35-Online/cache/shaders.shdpak"
   ```
3. Set `LC_ALL=C` (avoids locale decimal-comma issues on non-English Linux systems).

> **Tip:** If you ever get **missing building or ground textures** after experimenting with render CVars, clear `shaders.shdpak` again and restart.

---

## 4. Fixing Angle-Dependent Disappearing Entities (SOLVED)

### Symptom
At certain camera angles, **all dynamic entities in the viewport disappear simultaneously** (player character, NPCs, enemies, Thumpers, glowing LED billboards, kiosks/terminals) while static terrain and buildings (`static.vgeo`) remain visible.

This occurs identically across **all GPUs** (Intel & NVIDIA), **all renderers** (WineD3D OpenGL, DXVK 1.10.3, DXVK 2.6.2, DXVK Latest), **all Wine runners**, and even with culling CVars disabled (`rd.hwOcclusion "0"`, `rd.cullOOBBs "0"`, `rd.noCull "1"`).

### Root Cause
`FirefallClient.exe` imports the **Visual C++ 2008 Runtime** (`MSVCR90.dll`, `MSVCP90.dll`) and **Visual C++ 2008 OpenMP** (`VCOMP90.DLL`). Without `vcrun2008` installed in the prefix, Wine uses its built-in implementations, which breaks dynamic entity/model visibility/render-list processing at specific camera angles.

### Fix
Install the native Visual C++ 2008 runtime into your 32-bit Wine prefix:
```bash
WINE="/path/to/your/wine" WINEARCH=win32 WINEPREFIX="/path/to/ARES35-Online/.wine32-prefix" winetricks -q vcrun2008
```
This installs Microsoft's native DLLs and automatically sets `native,builtin` overrides for `*msvcr90`, `*msvcp90`, and `*vcomp90`. *(New installations using the updated `ares35-linux.py` do this automatically during `setup-prefix`.)*

---

## 5. Known Pitfalls (What Does *Not* Help)

- **`rd.skinningMethod "3"` (Matrix Palette Skinning):** Not implemented in Firefall `v0.7.1688` — falls back to `CPU Reference Skinning Path` and crashes as soon as characters spawn.
- **`rd.deferredLighting "0"` / `rd.postProcess "0"`:** Causes missing/unshaded world textures and writes broken shaders into `shaders.shdpak`.
- **WineD3D Vulkan (`WINE_D3D_CONFIG=renderer=vulkan`):** Fails on `TEXFMT_INTZ` / `TEXFMT_L8` and produces worse visuals than OpenGL.
- **Note on Wine-Proton user paths:** `Wine-Proton` runners store configs/logs under `drive_c/users/steamuser/...`, while regular `Wine` / `Wine-GE` uses `drive_c/users/<your-linux-user>/...`.

---

## 6. Useful Log & Config Locations

- **Game log:** `<prefix>/drive_c/users/<user>/AppData/Local/Red 5 Studios/ARES35-Online/console.log`
- **Engine CVars:** `<prefix>/drive_c/users/<user>/AppData/Local/Red 5 Studios/ARES35-Online/settings.con`
- **Video presets:** `<prefix>/drive_c/users/<user>/AppData/Local/Red 5 Studios/ARES35-Online/videosettings.ini`
- **Shader cache:** `<prefix>/drive_c/users/<user>/AppData/Local/Red 5 Studios/ARES35-Online/cache/shaders.shdpak`
