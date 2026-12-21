# ARES-35 (Firefall) unter Linux – Grafik- & DXVK-Fehlerbehebung

Diese Anleitung dokumentiert, wie **ARES-35** (Firefall Open Beta `v0.7.1688`, 32-Bit Direct3D 9) unter Linux mit **DXVK** und konstanten **60 FPS** sauber läuft — und wie alle bekannten Linux-Grafikfehler behoben werden:
- Sofortiger DXVK-Startcrash (`0xc0000005` / `Read failure at 0x00000000`)
- Schwarze Partikel-Vierecke, fehlende Wassertexturen, zerrissene Charaktermodelle & niedrige FPS (<20 FPS)
- Blickwinkelabhängiges Verschwinden von dynamischen Objekten (Spieler, NPCs, Gegner, Thumper, LED-Plakate, Terminals)

---

## 1. Empfohlene funktionierende Konfiguration (60 FPS, saubere Grafik, kein Pop-Out)

- **Wine-Prefix:** 32-Bit (`WINEARCH=win32`) — nötig, damit Firefall die 32-Bit-`RedHanded.exe` statt der 64-Bit-WoW64-`64\RedHanded.exe` startet.
- **Wine-Runner:** **Wine-Proton (Kron4ek) Latest** (non-wow64; wird von `ares35-setup-gui.py` bzw. `ares35-linux.py install` / `install-runner` **automatisch** heruntergeladen — Lutris ist dafür nicht erforderlich).
- **Erforderliche Runtimes (im Prefix):**
  ```bash
  winetricks -q d3dcompiler_43 d3dx9 vcrun2008
  ```
- **DXVK:** **DXVK v2.6.2** (32-Bit `x32/d3d9.dll` im Prefix unter `<prefix>/drive_c/windows/system32/d3d9.dll` — wird nach der Hardware-Konfiguration automatisch installiert, oder manuell per `python3 ares35-linux.py install-dxvk --dir "<spielordner>"`).
- **Lokaler Shim:** `<spielordner>/system/bin/d3d9.dll` wird automatisch in `d3d9.dll.gatefix.bak` umbenannt (siehe Abschnitt 2).

### Erforderliche Umgebungsvariablen
*(Tipp: `python3 ares35-setup-gui.py` oder `python3 ares35-configure-hardware.py --dir "/pfad/zu/ARES35-Online"` erkennt NVIDIA/AMD/Intel sowie 32-Bit-Vulkan-ICDs automatisch, schreibt `ares35-local.json` und installiert DXVK v2.6.2 direkt im Anschluss.)*
```bash
WINEARCH=win32
WINEDLLOVERRIDES="d3d9=n;nvapi,nvapi64=d"   # bei AMD/Intel reicht "d3d9=n"
DXVK_CONFIG_FILE="/pfad/zu/ARES35-Online/dxvk.conf"
LC_ALL=C

# Für AMD-GPUs (RADV 32-Bit erforderlich, KEINE NVIDIA-Variablen setzen!):
VK_ICD_FILENAMES=/usr/share/vulkan/icd.d/radeon_icd.i686.json
# Nur bei Hybrid-Laptop mit dedizierter AMD-GPU zusätzlich: DRI_PRIME=1

# Für Hybrid-Laptops (Intel + NVIDIA, ICD-Pfad ggf. an Distro anpassen):
DXVK_FILTER_DEVICE_NAME=NVIDIA
VK_ICD_FILENAMES=/usr/share/vulkan/icd.d/nvidia_icd.i686.json
__NV_PRIME_RENDER_OFFLOAD=1
__GLX_VENDOR_LIBRARY_NAME=nvidia
```

### Empfohlene `dxvk.conf`
Liegt diesem Paket auch als [dxvk.conf](./dxvk.conf) bei. In den `ARES35-Online`-Ordner kopieren und per `DXVK_CONFIG_FILE` einbinden:
```ini
# DXVK config for ARES-35 (Firefall DX9 32-bit)
d3d9.maxAvailableMemory = 2048
d3d9.floatEmulation = Strict
d3d9.invariantPosition = True
```

---

## 2. Sofort-Crash mit DXVK beheben (`0xc0000005` / `Read failure at 0x00000000`)

### Symptom
Sobald DXVK aktiviert ist (`WINEDLLOVERRIDES="d3d9=n"`), stürzt `FirefallClient.exe` sofort nach dem Erstellen des ersten Dummy-D3D9-Devices ab (noch bevor `console.log` angelegt wird). RedHanded meldet:
```text
Terminating on 2nd-chance exception with code 0xc0000005
Read failure at 0x00000000
```

### Ursache
ARES-35 liefert im Ordner `system/bin/` einen kleinen (~18 KB) lokalen `d3d9.dll`-Wrapper mit (`d3d9shim v5` / `mode=gatefix`, gesteuert über `a35-gatefix.txt`). Mit `d3d9=native` lädt Wine zuerst `system/bin/d3d9.dll`; dieser Shim lädt danach `system32/d3d9.dll` (DXVK) und patcht dessen `IDirect3D9`/`IDirect3DDevice9`-Vtables, was zum Absturz führt.

### Lösung
Den lokalen Shim umbenennen, damit Wine DXVK direkt lädt (als `.bak` behalten, um ihn jederzeit wiederherstellen zu können):
```bash
mv /pfad/zu/ARES35-Online/system/bin/d3d9.dll /pfad/zu/ARES35-Online/system/bin/d3d9.dll.gatefix.bak
```
*(Hinweis: Ein ARES-35-Patch kann `system/bin/d3d9.dll` neu anlegen — falls DXVK nach einem Update wieder abstürzt, einfach erneut umbenennen.)*

---

## 3. Schwarze Partikel, fehlende Wassertexturen & zerrissene Modelle beheben

### Symptome
- Partikel (Mündungsfeuer, Explosionen, Düsenflammen, Rauch) erscheinen als **schwarze Vierecke/Klötze**.
- Wasseroberflächen sind **einfarbige, untexturierte blau/graue Flächen**.
- Charakter-/NPC-Meshes zeigen **zerrissene/spitze Dreiecke** (im Wine-Log: `err:d3d_shader:shader_glsl_load_sampler_handles No uniform location at 1, vs_sampler1`).
- Framerate bleibt selbst auf dedizierten GPUs **unter 20 FPS**.

### Ursache
1. **WineD3D OpenGL** hat Probleme mit Firefalls 16-Bit-Vertex-Texture-Fetch-Skinning (`vs_sampler1`), Depth-Texture-Sampling (`TEXFMT_INTZ`) und D3D9-Render-Targets.
2. Sehr altes **DXVK v1.10.3** oder ein **veralteter `shaders.shdpak`-Shader-Cache** von einem früheren WineD3D-Start kann kaputte Shader mitnehmen.

### Lösung
1. Von WineD3D auf **DXVK v2.6.2** wechseln (nach dem Umbenennen von `system/bin/d3d9.dll` aus Abschnitt 2).
   - **Wichtig bei AMD-GPUs:** Keine NVIDIA-Variablen (`DXVK_FILTER_DEVICE_NAME=NVIDIA`, `nvidia_icd...`, `__NV_PRIME_RENDER_OFFLOAD`) in `ares35-local.json` lassen — sonst findet DXVK keine Vulkan-GPU und fällt still auf WineD3D zurück! Außerdem muss der **32-Bit-RADV-Treiber** installiert sein (`mesa-vulkan-drivers.i686` / `lib32-vulkan-radeon` / `mesa-vulkan-drivers:i386`).
   - Mit `python3 ares35-configure-hardware.py --dir "<spielordner>" --hud` lässt sich die Config automatisch korrekt erstellen und per HUD-Overlay (`RADV ...` / `NVIDIA ...`) sofort prüfen, ob DXVK wirklich geladen wird.
2. **Shader-Cache löschen**, damit alle Shader unter DXVK sauber neu kompiliert werden:
   ```bash
   rm -f "<prefix>/drive_c/users/"*/"AppData/Local/Red 5 Studios/ARES35-Online/cache/shaders.shdpak"
   ```
3. `LC_ALL=C` setzen (verhindert Dezimalkomma-Probleme auf deutschsprachigen Linux-Systemen).

> **Tipp:** Falls nach Experimenten mit Render-CVars einmal **Gebäude- oder Bodentexturen fehlen**, einfach `shaders.shdpak` erneut löschen und das Spiel neu starten.

---

## 4. Blickwinkelabhängiges Verschwinden von Entitäten beheben (GELÖST)

### Symptom
Bei bestimmten Kamerawinkeln verschwinden **alle dynamischen Objekte im Bild gleichzeitig** (eigener Charakter, NPCs, Gegner, Thumper, leuchtende LED-Plakate, Kiosks/Terminals), während statisches Terrain und Gebäude (`static.vgeo`) sichtbar bleiben.

Das Problem tritt identisch auf **allen GPUs** (Intel & NVIDIA), **allen Renderern** (WineD3D OpenGL, DXVK 1.10.3, DXVK 2.6.2, DXVK Latest), **allen Wine-Runnern** und sogar mit deaktiviertem Culling (`rd.hwOcclusion "0"`, `rd.cullOOBBs "0"`, `rd.noCull "1"`) auf.

### Ursache
`FirefallClient.exe` importiert die **Visual C++ 2008 Runtime** (`MSVCR90.dll`, `MSVCP90.dll`) sowie **Visual C++ 2008 OpenMP** (`VCOMP90.DLL`). Ohne installiertes `vcrun2008` nutzt Wine seine Builtin-Implementierungen, wodurch die dynamische Sichtbarkeits-/Render-Listen-Verarbeitung bei bestimmten Kamerawinkeln wegbricht.

### Lösung
Die native Visual C++ 2008 Runtime im 32-Bit-Wine-Prefix installieren:
```bash
WINE="/pfad/zu/deinem/wine" WINEARCH=win32 WINEPREFIX="/pfad/zu/ARES35-Online/.wine32-prefix" winetricks -q vcrun2008
```
Dadurch werden Microsofts native DLLs installiert und automatisch `native,builtin`-Overrides für `*msvcr90`, `*msvcp90` und `*vcomp90` gesetzt. *(Bei Neuinstallationen mit dem aktualisierten `ares35-linux.py` passiert das automatisch während `setup-prefix`.)*

---

## 5. Bekannte Sackgassen (Was *nicht* hilft)

- **`rd.skinningMethod "3"` (Matrix Palette Skinning):** In Firefall `v0.7.1688` nicht implementiert — fällt auf `CPU Reference Skinning Path` zurück und stürzt ab, sobald Charaktere spawnen.
- **`rd.deferredLighting "0"` / `rd.postProcess "0"`:** Führt zu fehlenden/unbeleuchteten Welttexturen und schreibt kaputte Shader in `shaders.shdpak`.
- **WineD3D Vulkan (`WINE_D3D_CONFIG=renderer=vulkan`):** Scheitert an `TEXFMT_INTZ` / `TEXFMT_L8` und liefert schlechtere Ergebnisse als OpenGL.
- **Hinweis zu Wine-Proton-Benutzerordnern:** `Wine-Proton`-Runner speichern Configs/Logs unter `drive_c/users/steamuser/...`, während reguläres `Wine` / `Wine-GE` `drive_c/users/<dein-linux-user>/...` verwendet.

---

## 6. Nützliche Log- & Konfigurationspfade

- **Spiel-Log:** `<prefix>/drive_c/users/<user>/AppData/Local/Red 5 Studios/ARES35-Online/console.log`
- **Engine-CVars:** `<prefix>/drive_c/users/<user>/AppData/Local/Red 5 Studios/ARES35-Online/settings.con`
- **Video-Presets:** `<prefix>/drive_c/users/<user>/AppData/Local/Red 5 Studios/ARES35-Online/videosettings.ini`
- **Shader-Cache:** `<prefix>/drive_c/users/<user>/AppData/Local/Red 5 Studios/ARES35-Online/cache/shaders.shdpak`
