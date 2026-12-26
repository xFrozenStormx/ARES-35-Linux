# ARES-35 Linux – Vollständige Setup-Übersicht & Fehlerhilfe (Stand: `v1.5.6`)

Diese Übersicht führt Schritt für Schritt durch die Einrichtung von **ARES-35 (Firefall Open Beta `v0.7.1688`)** unter **Desktop-Linux** und **Steam Deck / SteamOS** – inklusive echter GUI-Ansichten, Ablauf- & Fehlerdiagrammen, häufigen Problemen und Steam-Deck-Workarounds.

> [!NOTE]
> Die englische Version findest du in [`SETUP-GUIDE-EN.md`](SETUP-GUIDE-EN.md).  
> Alle Befehle und Screenshots sind ohne persönliche Pfade oder E-Mail-Adressen erstellt.

### Aktueller Community-Status (`v1.5.6`)

| Distribution / Plattform | Status | Hinweis |
|---|---|---|
| **Ubuntu** | ✅ Funktioniert | Community-bestätigt (Multiarch 32-Bit Vulkan-Fix ab `v1.5.6`) |
| **Debian** | ✅ Funktioniert | Community-bestätigt (Multiarch 32-Bit Vulkan-Fix ab `v1.5.6`) |
| **Bazzite** | ✅ Funktioniert | Community-bestätigt (AMD/NVIDIA/Hybrid-Setup, DXVK `v2.6.2`) |
| **Fedora** | ✅ Funktioniert | Community-bestätigt |
| **SteamOS (Steam Deck)** | 🟡 In Arbeit | Login, Laufen & Feuern laufen; Umschauen (Maus/Joystick) & Alt+Tab in Prüfung (`wine-11.12-staging`, `GrabFullscreen`/`UseTakeFocus=Y`) |
| **Pop!_OS** | 🟡 In Arbeit | In Prüfung (u. a. mögliche Vulkan-/Hybrid-GPU-/Wayland-/COSMIC-Tests) |

*(Kompakter 1–2-Seiten-Report für Discord: [`STATUS-REPORT-DE.md`](STATUS-REPORT-DE.md) / `ARES35-Linux-Status-Report-DE.pdf`.)*

---

## 1. Setup-Ablauf im Überblick

```mermaid
flowchart TD
    A["ARES35-Linux.zip entpacken & ARES35-Launcher.ps1 bereitstellen"] --> B["Setup-GUI starten: python3 ares35-setup-gui.py"]
    B --> C{"Plattform erkannt?"}
    C -->|"Desktop-Linux"| D["Auto-Runner: Wine-Proton (Kron4ek) Latest"]
    C -->|"Steam Deck / SteamOS"| E["Auto-Runner: Kron4ek wine-11.23-staging (non-Proton)"]
    D --> F["32-Bit-Prefix erstellen + d3dcompiler_43, d3dx9, vcrun2008 + server.cer"]
    E --> F
    F --> G["Hardware-Erkennung: GPU, 32-Bit-Vulkan-ICD, VK_DRIVER_FILES, DXVK v2.6.2"]
    G --> H["ares35-local.json + dxvk.conf schreiben"]
    H --> I{"Startmodus"}
    I -->|"Desktop-Linux"| J["WebKitGTK-Launcher -> FirefallClient.exe"]
    I -->|"Steam Deck (Desktop Mode)"| K["Browser-App-Mode -> explorer /desktop=ARES35,1280x800"]
    I -->|"Steam Deck (Gaming Mode)"| L["Direkt in Steams nativem Gamescope (1280x800)"]
```

### Schnellstart
```bash
unzip ARES35-Linux.zip -d ARES35-Linux
cd ARES35-Linux
python3 ares35-setup-gui.py
```
Oder direkt über die CLI:
```bash
python3 ares35-linux.py install --dir ~/ARES35-Online --launcher /pfad/zu/ARES35-Launcher.ps1
python3 ares35-linux.py gui --dir ~/ARES35-Online
```

> [!TIP]
> **Updates mit 1 Klick:** Oben links in der Setup-GUI auf **„Updates prüfen“** klicken – oder im Terminal `python3 ares35-linux.py self-update`. Spieldateien, `.wine32-prefix`, `ares35-local.json` und installierte Mods bleiben dabei unangetastet.

---

## 2. Wie die Oberflächen aussehen

### Setup-Assistent (`ares35-setup-gui.py`)
Auf **Desktop-Linux** öffnet sich die native GTK-4-Oberfläche (mit Tkinter-Fallback). Auf **SteamOS / Steam Deck** (ohne WebKitGTK 6.0) steht zusätzlich der Browser-App-Mode (`--web`) bereit.

![ARES-35 Setup-GUI auf Deutsch](images/setup-gui-de.png)

Die **6 Bereiche** im Überblick:
1. **Ordner & Launcher-Paket:** Spielordner (~12 GB, **Warnung bei Pfadlänge > 45 Zeichen**) und `ARES35-Launcher.ps1` wählen.
2. **ARES-35 Account (optional / für Download & Update):** Login für Download/Patching; das Passwort wird **niemals gespeichert**. Im zugeklappten Bereich lässt sich bei Bedarf direkt ein Invite-Code einlösen.
3. **Wine-Runner (32-Bit-fähig):** Automatische Auswahl & Installation (Desktop: `Wine-Proton (Kron4ek) Latest`; Steam Deck: `Kron4ek wine-11.23-staging`, non-Proton, **ohne `wow64`**).
4. **Grafik, Hardware & DXVK v2.6.2:** Automatische GPU-/Vulkan-Erkennung inkl. Modus-Wahl (`DXVK` vs. `WineD3D`) und optionalem `DXVK_HUD`.
5. **Verknüpfung (`.desktop`):** Erstellt Desktop- und Anwendungsmenü-Starter.
6. **Live-Fortschritt & Protokoll:** Ausklappbares Log für Installation, Runner-, Hardware- und DXVK-Meldungen.

![Setup-GUI: Hardware-, DXVK- und ausgeklapptes Log](images/setup-gui-hardware-log-de.png)

*(Tipp: Oben rechts lässt sich die Sprache live zwischen **Deutsch** und **Englisch** umschalten; Community-Übersetzungen in `locales/*.json` werden automatisch erkannt.)*

### Original ARES-35 Launcher (`ares35-linux.py gui`)
Auf Desktop-Linux öffnet sich der originale ARES-35-Launcher in **WebKitGTK 6.0** (auf SteamOS automatisch im **Browser-App-Mode**, z. B. Firefox Flatpak). Unten links integriert sich der **„MODS (N)“**-Button direkt in das Launcher-Fenster.

![Original ARES-35 Launcher-Fenster unter Linux](images/launcher-ui.png)

### Nativer Linux-Mod-Manager (`mod-manager/ares35-mods.py`)
100 % nativ unter Linux (GTK 4 + CLI) – **kein Wine, kein .NET und kein Meldii** nötig.

![Nativer ARES-35 Linux-Mod-Manager](images/mod-manager.png)

- **Lossless-Bibliothek:** Verwaltet `.zip`-Archive in `<spielordner>/.ares35-mods/` inkl. Aktivieren/Deaktivieren ohne Datenverlust.
- **Erkennt automatisch:** `melder_info.ini`, Ordner- und flache Archive, Windows-Backslashes sowie `Quick Guide.txt` / `README.txt`.
- **Update-Schutz:** Bei jedem `install`/`update` wendet `ares35-linux.py` aktive Mods automatisch wieder an (`reapply`).
- **Manuelle Addons übernehmen:** Über den Button **„Scannen“** bzw. `python3 ares35-linux.py mods --dir <ordner> scan --adopt`.

---

## 3. Desktop-Linux: Hardware, Vulkan & DXVK (`v1.5.6`)

Der Konfigurator (`ares35-configure-hardware.py`) läuft bei `install` automatisch mit – oder einzeln über:
```bash
python3 ares35-linux.py configure-hardware --dir ~/ARES35-Online
```

| System / GPU-Typ | Was `ares35-configure-hardware.py` einstellt | Wichtige Hinweise |
|---|---|---|
| **AMD (Single-GPU)** | `VK_DRIVER_FILES` + `VK_ICD_FILENAMES` (`radeon_icd...`), `WINEDLLOVERRIDES=d3d9=n`, `DXVK v2.6.2` | **Keine NVIDIA-Variablen** (`__NV_PRIME_RENDER_OFFLOAD`, `nvidia_icd...`) in `ares35-local.json` stehen lassen! 32-Bit-RADV muss installiert sein (`mesa-vulkan-drivers.i686` / `lib32-vulkan-radeon` / `mesa-vulkan-drivers:i386`). |
| **AMD Hybrid / Laptop (iGPU + dGPU)** | Spezifischer `DXVK_FILTER_DEVICE_NAME` (seit `v1.5.4` inkl. Laptop-Suffixen wie `RX 6600M`, `RX 6700S`, `RX 6850M XT`, `RX 7600XT`), `DRI_PRIME=1` **nur** wenn dGPU nicht `boot_vga` ist | Beugt dem Fehler `Failed to initialize redhanded (error=0xd9172371)` vor, wenn DXVK versehentlich die iGPU wählt. |
| **NVIDIA (Single & Hybrid)** | `DXVK_FILTER_DEVICE_NAME=NVIDIA`, `WINEDLLOVERRIDES=d3d9=n;nvapi,nvapi64=d`, bei Hybrid-Laptop zusätzlich `__NV_PRIME_RENDER_OFFLOAD=1` + `__GLX_VENDOR_LIBRARY_NAME=nvidia` | 32-Bit-Vulkan-Treiber erforderlich (`xorg-x11-drv-nvidia-libs.i686` / `lib32-nvidia-utils`). |
| **Intel (Single & Hybrid)** | `DXVK_FILTER_DEVICE_NAME=Intel` (bei Hybrid), `WINEDLLOVERRIDES=d3d9=n` | 32-Bit-Intel-Vulkan (`mesa-vulkan-drivers.i686` / `lib32-vulkan-intel` / `mesa-vulkan-drivers:i386`). |
| **Debian / Ubuntu Multiarch** | Seit **`v1.5.6`** erkennt `_has_32bit_bare_library()` auch einzelne ICD-JSONs mit reinem Dateinamen (`"library_path": "libvulkan_radeon.so"`, `libvulkan_intel.so`, `nvidia`) in `/usr/lib/i386-linux-gnu`, `/lib/i386-linux-gnu`, `/usr/lib32` & `/lib32` | Vorher schlug die Erkennung fehl, weil nur `vendor == "nvidia"` geprüft wurde. |

> [!IMPORTANT]
> Seit **`v1.5.4`** werden gespeicherte GPU-/Vulkan-Werte aus `ares35-local.json` (`VK_DRIVER_FILES`, `VK_ICD_FILENAMES`, `DXVK_FILTER_DEVICE_NAME`, `DRI_PRIME`, `__NV_PRIME_RENDER_OFFLOAD`, `__GLX_VENDOR_LIBRARY_NAME`) beim Spielstart **vorrangig** gegenüber veralteten Shell-Umgebungsvariablen gesetzt – und `VK_ICD_FILENAMES` ↔ `VK_DRIVER_FILES` automatisch gespiegelt.

---

## 4. Steam Deck / SteamOS: Besonderheiten & Workarounds

`ares35-linux.py` erkennt das Steam Deck automatisch (`dmi:Valve/Jupiter` / SteamOS) und schaltet nur dort die Steam-Deck-Logik ein – Desktop-Linux bleibt davon unberührt.

### Automatisches Standard-Setup (`v1.5.6`)
- **Runner:** Kron4ek **`wine-11.23-staging`** (reines 32-Bit-fähiges Wine Staging **ohne** Proton-Patches und **ohne** `wow64`). Seit `v1.5.4` werden versehentlich installierte `-rc`-Builds (wie `wine-12.0-rc2` aus `v1.5.2`) automatisch erkannt und ersetzt.
- **`winetricks` auf read-only SteamOS:** Nutzt automatisch das **Protontricks-Flatpak** (`com.github.Matoking.protontricks`), da es `winetricks` + `cabextract` mitbringt.
- **Launcher-UI:** Da `WebKitGTK 6.0` auf SteamOS meist fehlt, startet automatisch der **Browser-App-Mode** (z. B. Firefox Flatpak).
- **Startmodus-Umschaltung:**
  - **Desktop Mode:** `explorer /desktop=ARES35,1280x800` (umgeht das gedrehte XWayland-EDID `800x1280` und verschachteltes Gamescope/`libei`). Abschaltbar per `ARES35_STEAMDECK_DESKTOP=0`.
  - **Gaming Mode:** Direkter Start in Steams nativem **Gamescope** (`1280x800`, kein doppeltes Nesting).
  - **Wine-Proton-Schutz:** Falls auf dem Steam Deck `Wine-Proton (Kron4ek)` gewählt ist, wird der `explorer /desktop`-Wrapper automatisch übersprungen und eine Warnung ausgegeben.
- **Empfohlene KWin-Konfiguration (Desktop Mode):**
  - **Bildschirmtastatur (`STEAM + X`):** In `~/.config/kwinrc` unter `[Xwayland]` den Eintrag `XwaylandEisNoPrompt=true` ergänzen (Vorlage: `steamdeck/configs/kwinrc-xwayland.snippet.ini`), dann `qdbus6 org.kde.KWin /KWin reconfigure`.
  - **Sauberes `1280x800`-Fenster:** Optionale Fensterregel aus `steamdeck/configs/kwinrulesrc` nutzen.
- **Steam-Deck-Controller:** Firefall `v0.7.1688` hat keine vollständige native Gamepad-Belegung, und auf SteamOS fehlt die 32-Bit-`libSDL2-2.0.so.0`. Deshalb das Spiel **über Steam** starten (`ARES-35 (Firefall)`) und die Controller-Vorlage **`controller_neptune_wasd.vdf`** (*Tastatur (WASD) und Maus*) aktivieren – mit **Rechter Stick / Rechtes Trackpad = „Als Maus“** (nicht *Mausbereich* und nicht *Joystick*).

---

## 5. Fehler-Entscheidungsbaum & Troubleshooting

```mermaid
flowchart TD
    S["Problem beim Start oder im Spiel"] --> Q1{"Welches Symptom?"}
    Q1 -->|"X Error: BadWindow (X_CreateWindow)"| F1["v1.5.4+ prüfen (wine-12.0-rc2 Auto-Repair). Falls weiter da: ARES35_STEAMDECK_DESKTOP=0 testen"]
    Q1 -->|"Dumptruck / vkd3d OOM / pdh.dll"| F2["v1.5.5+: [DX9 Shader Check] prüft native d3dcompiler_43 & d3dx9; sonst setup-prefix neu ausführen"]
    Q1 -->|"Failed to initialize redhanded (0xd9172371)"| F3["Falsche GPU auf Hybrid-Laptop: v1.5.4+ configure-hardware ausführen & DXVK_FILTER_DEVICE_NAME prüfen"]
    Q1 -->|"32-bit Vulkan not found (Debian/Ubuntu AMD/Intel)"| F4["v1.5.6+ nutzen (Multiarch Bare-Lib-Erkennung) & libvulkan_*.so unter i386-linux-gnu prüfen"]
    Q1 -->|"Kurzes 'Please wait' beim Login"| F5["server.cer / CA-Bundle prüfen, einmal neu starten oder --debug Log aufnehmen"]
    Q1 -->|"Kein Umschauen / Alt+Tab friert Eingaben ein (Steam Deck)"| F6["Im Spiel Borderless aktivieren; siehe 'Experimentell / In Prüfung' unten (wine-11.12-staging + GrabFullscreen/UseTakeFocus=Y)"]
```

### Häufige Fehler im Detail

| Fehler / Symptom | Ursache | Lösung |
|---|---|---|
| **`Failed to initialize redhanded (error=0xd9172371)`** | Auf Hybrid-Laptops wählte DXVK die iGPU statt der dGPU (oder fehlender/zu allgemeiner `DXVK_FILTER_DEVICE_NAME` bei AMD-Laptop-Suffixen wie `RX 6600M`). | `v1.5.4+`: `python3 ares35-linux.py configure-hardware --dir <spielordner>` ausführen. Prüfen, dass `VK_DRIVER_FILES`, `VK_ICD_FILENAMES` und `DXVK_FILTER_DEVICE_NAME` in `ares35-local.json` auf die dGPU zeigen. |
| **„Cannot find 32-bit Vulkan“ (Debian/Ubuntu, AMD/Intel)** | Einzelne `radeon_icd.json` / `intel_icd.json` mit reinem Dateinamen (`libvulkan_radeon.so`) wurde vor `v1.5.6` nicht erkannt. | Auf **`v1.5.6+`** aktualisieren und `configure-hardware` erneut starten. Prüfen, dass `libvulkan_radeon.so` unter `/usr/lib/i386-linux-gnu/` vorhanden ist (`mesa-vulkan-drivers:i386`). |
| **Schwarze Partikel-Vierecke / schlechte Performance** | DXVK nicht aktiv (stiller Fallback auf WineD3D) oder falscher Vulkan-Treiber/NVIDIA-Variablen auf AMD-System. | `ares35-configure-hardware.py` ausführen, `--hud` kurz aktivieren (muss `DXVK v2.6.2` + richtige GPU zeigen). |
| **Steam Deck: Blauer leerer Wine-Desktop** | `Wine-Proton (Kron4ek)` wurde in `explorer /desktop` gestartet. | Auf `Kron4ek wine-11.23-staging` wechseln (`python3 ares35-linux.py install-runner`). |
| **Steam Deck: `X Error: BadWindow (X_CreateWindow)`** | **Fall 1 (`v1.5.2`):** `wine-12.0-rc2-staging` wurde fälschlich in den Ordner `wine-11.23-staging` geladen.<br>**Fall 2 (auch auf `v1.5.4+`):** `explorer /desktop=ARES35,1280x800` scheitert auf manchen SteamOS/XWayland-Ständen. | **Fall 1:** `v1.5.4+` repariert automatisch (`install-runner --force` erzwingt Neuinstallation).<br>**Fall 2:** Mit **`ARES35_STEAMDECK_DESKTOP=0`** starten und im Spiel auf **Borderless Window** stellen. |
| **Dumptruck-Crash: `vkd3d_realloc Out of memory` / `d3dbc_operand_from_vsir` / `pdh.dll`** | Wine nutzt Builtin-`vkd3d-shader` statt nativer `d3dcompiler_43.dll` / `d3dx9_43.dll` (oder fehlendem `d3dcompiler_43=n,b`-Override). `pdh.dll` ist meist ein Folgefehler des Crash-Reporters. | **`v1.5.5+`** prüft beide DLLs (inkl. `MZ`-PE-Header) vor dem Start automatisch, versucht Nachinstallation über `winetricks`/Protontricks und korrigiert `WINEDLLOVERRIDES`. Manuell: `rm -f <prefix>/.ares35-winetricks-done && python3 ares35-linux.py setup-prefix --dir <spielordner>`. *(Abschaltbar mit `ARES35_SKIP_DX9_AUTOFIX=1`.)* |
| **In-Game-Login: kurzes „Please wait“, dann passiert nichts** | Meist temporärer Login-/Session-Zustand oder fehlendes `server.cer` im Wine-Root-Store. | Einmal komplett neu starten; falls es bleibt, prüfen ob `server.cer`, `.ares35-cert-reg-installed` und `ares35-ca-bundle.pem` existieren, oder mit `--debug` starten. |
| **Teammitglieder-Icons verschwinden auf der Karte** | Kein Linux-/Wine-/Mod-Bug – Server-Streaming-Reichweite (~200–300 m) + Client-`EntityRules.lua`. | Workaround: Squad-Leader setzt per Rechtsklick einen Squad-Waypoint. |

---

## 6. Steam Deck: Umschauen (Maus/Joystick) & Alt+Tab – *(In Prüfung / Experimentell)*

> [!WARNING]
> **Status: In Prüfung / Experimentell (noch nicht als neuer Standard in `v1.5.6` übernommen).**  
> Die Analyse basiert auf der Disassemblierung von `FirefallClient.exe` und dem Binärvergleich zwischen `wine-11.0 (Proton)` und `wine-11.19` / `12.0-rc2 (Staging)`. Der Live-Test auf echter Steam-Deck-Hardware läuft noch.

### Beobachtete Symptome
- Login, Charaktererstellung, Laufen (`WASD`), Feuern (`LMB`), Alt-Fire (`RMB`) und UI-Cursor funktionieren.
- **Umschauen / Kamerabewegung** reagiert weder mit Maus noch mit Joystick (im Desktop Mode und Gaming Mode).
- **Alt+Tab** raus und wieder rein (auch bei Borderless) legt **alle** Eingaben dauerhaft lahm.

### Analysierte Ursachen
1. **Wine-11.13+-RawInput-Umbau (`wine-11.23-staging`):**
   - `FirefallClient.exe` liest Kamera-Drehung **ausschließlich** aus `WM_INPUT` (`lLastX`/`lLastY`), ohne Fallback auf `WM_MOUSEMOVE` oder DirectInput.
   - Ab Wine 11.13+ liefert `MotionNotify` im `wineserver` nur noch `empty_raw = {0, 0}`, und `update_relative_valuators()` verwirft strikt `XIModeAbsolute`-Valuatoren. Unter XWayland (KWin & Gamescope) nutzt der Standard-Pointer `xwayland-pointer` jedoch `XIModeAbsolute` → `(0, 0)`.
2. **`GrabFullscreen="N"` (Desktop Mode / Virtual Desktop / Multi-Monitor):**
   - Blockiert in `win32u.so:clip_fullscreen_window()` das `XGrabPointer`-Clipping, sodass XWayland keinen Pointer-Lock aktiviert.
3. **`UseTakeFocus="N"` (Alt+Tab-Totalausfall):**
   - Deaktiviert `WM_TAKE_FOCUS`, sodass `X11DRV_FocusIn` die von KWins Alt+Tab-Umschalter gesendeten `NotifyGrab`/`NotifyUngrab`-Events verwirft – `OnAppActivate` feuert nicht wieder.

### Zu testender Workaround (noch experimentell)
1. **Runner vor Wine 11.13 parallel testen:** Kron4ek **`wine-11.12-staging`** (`wine-11.12-staging-amd64.tar.xz`, **non-wow64!**) – alternativ im Gaming Mode Steams eingebautes Proton über die Steam-Kompatibilitätseinstellungen.
2. **Wine-Registry anpassen (reversibel):**
   ```bash
   WINEPREFIX="<spielordner>/.wine32-prefix" \
     "$HOME/.local/share/ares35-linux/runners/wine-11.12-staging/bin/wine" \
     reg add 'HKCU\Software\Wine\X11 Driver' /v GrabFullscreen /t REG_SZ /d Y /f

   WINEPREFIX="<spielordner>/.wine32-prefix" \
     "$HOME/.local/share/ares35-linux/runners/wine-11.12-staging/bin/wine" \
     reg add 'HKCU\Software\Wine\X11 Driver' /v UseTakeFocus /t REG_SZ /d Y /f
   ```
3. **Im Spiel:** Borderless Window (`rd.videoMode "3"`) testen; im Gaming Mode zusätzlich exklusives Vollbild (`rd.videoMode "1"`) gegenprüfen.
4. **Diagnoselog (falls es noch klemmt):**
   ```bash
   WINEDEBUG=+rawinput,+cursor,+clipping,+event ARES35_STEAMDECK_DESKTOP=0 python3 ares35-linux.py play --dir "<spielordner>" 2>&1 \
     | grep -i -E "RawMotion|valuator|ClipCursor|clip_fullscreen|clipping|Grab|FocusIn|FocusOut|WM_TAKE_FOCUS|rawinput" \
     | head -n 200
   ```

---

## 7. Weiterführende Dokumentation
- [`README-DE.md`](../README-DE.md) | [`README-EN.md`](../README-EN.md)
- [`GRAPHICS-TROUBLESHOOTING-DE.md`](../GRAPHICS-TROUBLESHOOTING-DE.md) | [`GRAPHICS-TROUBLESHOOTING-EN.md`](../GRAPHICS-TROUBLESHOOTING-EN.md)
- [`QUICKSTART-DE-EN.txt`](../QUICKSTART-DE-EN.txt)
- [`mod-manager/README-DE.md`](../mod-manager/README-DE.md) | [`mod-manager/README-EN.md`](../mod-manager/README-EN.md)
- [`steamdeck/README.md`](../steamdeck/README.md)
