# ARES-35 Linux – Vollständige Setup-Übersicht & Fehlerhilfe (Stand: `v1.5.15`)

Diese Übersicht führt Schritt für Schritt durch die Einrichtung von **ARES-35 (Firefall Open Beta `v0.7.1688`)** unter **Desktop-Linux** und **Steam Deck / SteamOS** – inklusive echter GUI-Ansichten, Ablauf- & Fehlerdiagrammen, häufigen Problemen und dem verifizierten Steam-Deck-Setup.

> [!NOTE]
> Die englische Version findest du in [`SETUP-GUIDE-EN.md`](SETUP-GUIDE-EN.md).  
> Alle Befehle und Screenshots sind ohne persönliche Pfade oder E-Mail-Adressen erstellt.  
> **Aktueller Stand:** Release **`v1.5.15`** (01.01.2027) – automatischer X11-Fokus-Fix (`N/N`) & Staging-Hinweis auf **Bazzite (KDE Plasma Wayland)** + Warnung bei verschachteltem `drive_c`-Pfad, frei wählbarer **Addons Folder** (`v1.5.14`), Mod-Speicherort & Mod-ZIP-Ordner (`v1.5.13`), proaktive `gamescope`- & 32-Bit-Audio-Empfehlungen (`v1.5.12`), automatische COSMIC-/Pop!_OS-Erkennung (`v1.5.11`), AMD-PCI-Filter-Fix (`v1.5.10`) & Arch/KDE-Wayland-Fix (`v1.5.9`).

### Aktueller Community-Status (`v1.5.15`, Stand: 01.01.2027)

| Distribution / Plattform | Status | Hinweis |
|---|---|---|
| **Ubuntu** | ✅ Funktioniert | Community-bestätigt (Multiarch 32-Bit Vulkan-Fix ab `v1.5.6`) |
| **Debian** | ✅ Funktioniert | Community-bestätigt (Multiarch 32-Bit Vulkan-Fix ab `v1.5.6`) |
| **Bazzite** | ✅ Funktioniert | Community-bestätigt (AMD/NVIDIA/Hybrid-Setup, DXVK `v2.6.2`) |
| **Fedora** | ✅ Funktioniert | Community-bestätigt |
| **SteamOS (Steam Deck)** | ✅ Funktioniert | Bestätigt im Gaming Mode @ `60 FPS` (`v1.5.8+`: `wine-11.23-staging`, 32-Bit-`libXi.so.6`, `gamescope-explorer`, `[focus-helper]`, `d3d9=n`) |
| **Arch Linux (KDE Plasma Wayland)** | ✅ Funktioniert | Bestätigt ab `v1.5.9`: X11-Fokus-Fix (`UseTakeFocus="N"`/`GrabFullscreen="N"`), 32-Bit-`libXi.so.6`-Check (`lib32-libxi`) & `install-runner --staging` |
| **Pop!_OS** | ✅ Funktioniert | Bestätigt auf Pop!_OS 26.04 + COSMIC (Multi-Monitor): seit `v1.5.11` automatisch `gamescope`, Fokus-Fix `N/N`, `wine-11.23-staging` & 32-Bit-Audio-Check |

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
    I -->|"Steam Deck (Gaming Mode)"| L["gamescope-explorer (1280x800) + libXi.so.6 + focus-helper"]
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
2. **ARES-35 Account (optional / für Download & Update):** Login für Download/Patching; das Passwort wird **niemals gespeichert**. Im zugeklappten Bereich lässt sich bei Bedarf direkt ein Invite-Code einlösen. *(Seit `v1.5.9`: nicht-blockierende DE/EN-Warnung, falls Benutzername/Login Zahlen oder Sonderzeichen enthält.)*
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

- **Lossless-Bibliothek & frei wählbare Ordner:** Verwaltet `.zip`-Archive standardmäßig in `<spielordner>/.ares35-mods/` inkl. Aktivieren/Deaktivieren ohne Datenverlust. **Mods Storage** (`--mods-dir`, inkl. Umzugsassistent), **Mod ZIPs Folder** (`--zips-dir`, Standard `~/Downloads`) und **Addons Folder** (`--addons-dir`, Standard `<spielordner>/system/gui/components/MainUI/Addons`, z. B. `~/Documents/Firefall/Addons` im Home-Verzeichnis inkl. Symlink-Unterstützung) lassen sich direkt im Mod-Manager frei wählen und werden in `~/.config/ares35-linux/mod-manager.json` gespeichert (das Spielverzeichnis kommt aus der Setup-GUI bzw. `--dir`).
- **Erkennt automatisch:** `melder_info.ini`, Ordner- und flache Archive, Windows-Backslashes sowie `Quick Guide.txt` / `README.txt`.
- **Update-Schutz:** Bei jedem `install`/`update` wendet `ares35-linux.py` aktive Mods automatisch wieder an (`reapply`).
- **Manuelle Addons übernehmen:** Über den Button **„Scannen“** bzw. `python3 ares35-linux.py mods --dir <ordner> scan --adopt`.

---

## 3. Desktop-Linux: Hardware, Vulkan & DXVK (`v1.5.10`)

Der Konfigurator (`ares35-configure-hardware.py`) läuft bei `install` automatisch mit – oder einzeln über:
```bash
python3 ares35-linux.py configure-hardware --dir ~/ARES35-Online
```

| System / GPU-Typ | Was `ares35-configure-hardware.py` einstellt | Wichtige Hinweise |
|---|---|---|
| **AMD (Single-GPU)** | `VK_DRIVER_FILES` + `VK_ICD_FILENAMES` (`radeon_icd...`), `WINEDLLOVERRIDES=d3d9=n`, `DXVK v2.6.2` | **Keine NVIDIA-Variablen** (`__NV_PRIME_RENDER_OFFLOAD`, `nvidia_icd...`) in `ares35-local.json` stehen lassen! 32-Bit-RADV muss installiert sein (`mesa-vulkan-drivers.i686` / `lib32-vulkan-radeon` / `mesa-vulkan-drivers:i386`). |
| **AMD Hybrid / Laptop (iGPU + dGPU)** | Spezifischer `DXVK_FILTER_DEVICE_NAME` (seit `v1.5.10`: bei geteilten PCI-Namen wie `RX 7700 XT / 7800 XT` exaktes `vulkaninfo`-Modell bzw. **`Radeon RX`** statt falschem Ersttreffer `RX 7700`), `DRI_PRIME=1` **nur** wenn dGPU nicht `boot_vga` ist | Beugt `DXVK: No adapters found` und `redhanded (error=0xd9172371)` durch falsche/zu enge Filter vor. |
| **NVIDIA (Single & Hybrid)** | `DXVK_FILTER_DEVICE_NAME=NVIDIA`, `WINEDLLOVERRIDES=d3d9=n;nvapi,nvapi64=d`, bei Hybrid-Laptop zusätzlich `__NV_PRIME_RENDER_OFFLOAD=1` + `__GLX_VENDOR_LIBRARY_NAME=nvidia` | 32-Bit-Vulkan-Treiber erforderlich (`xorg-x11-drv-nvidia-libs.i686` / `lib32-nvidia-utils`). |
| **Intel (Single & Hybrid)** | `DXVK_FILTER_DEVICE_NAME=Intel` (bei Hybrid), `WINEDLLOVERRIDES=d3d9=n` | 32-Bit-Intel-Vulkan (`mesa-vulkan-drivers.i686` / `lib32-vulkan-intel` / `mesa-vulkan-drivers:i386`). |
| **Debian / Ubuntu Multiarch** | Seit **`v1.5.6`** erkennt `_has_32bit_bare_library()` auch einzelne ICD-JSONs mit reinem Dateinamen (`"library_path": "libvulkan_radeon.so"`, `libvulkan_intel.so`, `nvidia`) in `/usr/lib/i386-linux-gnu`, `/lib/i386-linux-gnu`, `/usr/lib32` & `/lib32` | Vorher schlug die Erkennung fehl, weil nur `vendor == "nvidia"` geprüft wurde. |

> [!IMPORTANT]
> Seit **`v1.5.4`** werden gespeicherte GPU-/Vulkan-Werte aus `ares35-local.json` (`VK_DRIVER_FILES`, `VK_ICD_FILENAMES`, `DXVK_FILTER_DEVICE_NAME`, `DRI_PRIME`, `__NV_PRIME_RENDER_OFFLOAD`, `__GLX_VENDOR_LIBRARY_NAME`) beim Spielstart **vorrangig** gegenüber veralteten Shell-Umgebungsvariablen gesetzt – und `VK_ICD_FILENAMES` ↔ `VK_DRIVER_FILES` automatisch gespiegelt.

---

## 4. Steam Deck / SteamOS: Besonderheiten & verifiziertes Setup (`v1.5.8`)

`ares35-linux.py` erkennt das Steam Deck automatisch (`dmi:Valve/Jupiter` / SteamOS) und schaltet nur dort die Steam-Deck-Logik ein – Desktop-Linux bleibt davon unberührt.

### Automatisches Standard-Setup (`v1.5.8`)
- **Runner:** Kron4ek **`wine-11.23-staging`** (reines 32-Bit-fähiges Wine Staging **ohne** Proton-Patches und **ohne** `wow64`). Seit `v1.5.4` werden versehentlich installierte `-rc`-Builds (wie `wine-12.0-rc2` aus `v1.5.2`) automatisch erkannt und ersetzt; seit **`v1.5.8`** wird auch der fehlerhaft getestete `wine-11.12-staging` aus `v1.5.7` automatisch zurück auf `wine-11.23-staging` migriert.
- **32-Bit `libXi.so.6` (Pflicht für Kamera/Umschauen):** Auf SteamOS fehlt `/usr/lib32/libXi.so.6`. Seit **`v1.5.8`** kopiert `ensure_steamdeck_libxi32()` die 32-Bit-Bibliothek automatisch aus `SteamLinuxRuntime_4` (bzw. `SteamLinuxRuntime*`) nach `~/.local/share/ares35-linux/lib32/` und setzt `LD_LIBRARY_PATH` → `XInput2 2.2 available`, volle Kamerasteuerung (rechtes Trackpad & rechter Stick) @ `60 FPS`.
- **`winetricks` auf read-only SteamOS:** Nutzt automatisch das **Protontricks-Flatpak** (`com.github.Matoking.protontricks`), da es `winetricks` + `cabextract` mitbringt.
- **Launcher-UI:** Da `WebKitGTK 6.0` auf SteamOS meist fehlt, startet automatisch der **Browser-App-Mode** (z. B. Firefox Flatpak).
- **Startmodus-Umschaltung:**
  - **Desktop Mode (`desktop-explorer`):** `explorer /desktop=ARES35,1280x800` (umgeht das gedrehte XWayland-EDID `800x1280` und verschachteltes Gamescope/`libei`). Abschaltbar per `ARES35_STEAMDECK_DESKTOP=0`.
  - **Gaming Mode (`gamescope-explorer`, seit `v1.5.8`):** `explorer /desktop=ARES35,1280x800` mit `ENABLE_GAMESCOPE_WSI=0` / `DISABLE_GAMESCOPE_WSI=1` und `rd.videoMode "3"`, gepaart mit `_start_steamdeck_focus_helper()` (`xdotool windowfocus` auf das Firefall-Fenster für `STEAM + X`) sowie erzwungenem `d3d9=n` (auch wenn Steam `WINEDLLOVERRIDES` vorab setzt).
  - **Wine-Proton-Schutz:** Falls auf dem Steam Deck `Wine-Proton (Kron4ek)` gewählt ist, wird der `explorer /desktop`-Wrapper automatisch übersprungen und eine Warnung ausgegeben.
- **X11-Driver-Registry (`v1.5.8`):** Setzt **`UseTakeFocus="N"`** und **`GrabFullscreen="N"`** (migriert ältere `Y/Y`-Marker aus `v1.5.7` einmalig automatisch zurück auf `N/N`).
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
    Q1 -->|"Kein Umschauen / Whitescreen / STEAM+X (Steam Deck)"| F6["Auf v1.5.8+ aktualisieren: libXi.so.6, gamescope-explorer, focus-helper & d3d9=n (siehe Abschnitt 6)"]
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
| **In-Game-Login: kurzes „Please wait“, dann passiert nichts** | Meist temporärer Login-/Session-Zustand, fehlendes `server.cer` im Wine-Root-Store oder Zahlen/Sonderzeichen im Benutzernamen. | Einmal komplett neu starten; falls es bleibt, prüfen ob `server.cer`, `.ares35-cert-reg-installed` und `ares35-ca-bundle.pem` existieren. Bei Problemen mit dem Account möglichst nur Buchstaben (`A–Z`) verwenden (`v1.5.9+` warnt automatisch). |
| **Arch/KDE Wayland (oder COSMIC): Freeze bei `Options` / Tippen** | `Wine-Proton (Kron4ek)` unter Wayland/XWayland, fehlendes `UseTakeFocus="N"`/`GrabFullscreen="N"` oder fehlendes 32-Bit-`libXi.so.6`. | Auf **`v1.5.9+`** aktualisieren: `python3 ares35-linux.py install-runner --staging`, dann mit `wine-11.23-staging` testen (auf Arch+KDE Wayland greift der Fokus-Fix automatisch, sonst `ARES35_X11_FOCUS_FIX=1`). Auf Arch zudem `sudo pacman -S lib32-libxi`. |
| **`DXVK: No adapters found` trotz installiertem 32-Bit-Vulkan (AMD)** | Geteilter PCI-Name wie `Navi 32 [Radeon RX 7700 XT / 7800 XT]` erzeugte vor `v1.5.10` einen falschen `DXVK_FILTER_DEVICE_NAME` (`RX 7700` auf einer RX 7800 XT). | Auf **`v1.5.10+`** aktualisieren (`self-update`) und `python3 ares35-linux.py configure-hardware --dir <spielordner>` erneut ausführen. |
| **Pop!_OS / COSMIC (Multi-Monitor): kein Klicken oder EULA-Scrollen** | COSMIC/XWayland liefert bei Multi-Monitor-Setups falsche Maus-/Fokus-Zustände an Firefall. | Ab **`v1.5.11`** automatisch in **`gamescope`** (nur `sudo apt install gamescope` nötig; opt-in überall per `--gamescope`, abschaltbar per `--no-gamescope`, Auflösung per `ARES35_GAMESCOPE_RES=WxH`). |
| **Kein Ton unter Pop!_OS / Ubuntu / Debian (`mmdevapi:init_driver`)** | 32-Bit-Audio-Bibliotheken fehlen für 32-Bit-Wine. | `sudo apt install libpulse0:i386 libasound2-plugins:i386` installieren. |
| **Steam Deck (`v1.5.7`): keine Tastatureingabe / UI nicht klickbar** | Experimentelles `wine-11.12-staging` + `UseTakeFocus="Y"` / `GrabFullscreen="Y"` aus `v1.5.7`. | Auf **`v1.5.8+`** aktualisieren – migriert automatisch zurück auf **`wine-11.23-staging`** und **`N/N`**. |
| **Teammitglieder-Icons verschwinden auf der Karte** | Kein Linux-/Wine-/Mod-Bug – Server-Streaming-Reichweite (~200–300 m) + Client-`EntityRules.lua`. | Workaround: Squad-Leader setzt per Rechtsklick einen Squad-Waypoint. |

---

## 6. Steam Deck: Gelöste Ursachen & Verifizierung (`v1.5.8`)

> [!TIP]
> **Status: ✅ Im Gaming Mode verifiziert (`v1.5.8`, 27.12.2026).**  
> Mit **`wine-11.23-staging`**, lokal bereitgestellter **32-Bit-`libXi.so.6`**, **`gamescope-explorer`** und **`[focus-helper]`** laufen Login, virtuelle Tastatur (`STEAM + X`), Controller und Kamera/Umschauen stabil bei **`1280x800` / `60 FPS`**.

### Verifizierte Ursachen & Lösungen (`v1.5.8`)
1. **Kein Umschauen / tote Kamera-Drehung (Hauptursache):**
   - Auf SteamOS fehlt `/usr/lib32/libXi.so.6`. Ohne sie konnte `wine-11.23-staging` XInput 2.0 / `XI_RawMotion` nicht laden (0 relative `WM_INPUT`-Maus-Deltas). *(Die frühere Vermutung eines allgemeinen Wine-11.13+-RawInput-Bugs hat sich damit erledigt.)*
   - **Lösung (`ensure_steamdeck_libxi32()`):** Kopiert 32-Bit-`libXi.so.6*` aus `SteamLinuxRuntime_4` (bzw. `SteamLinuxRuntime*`) nach `~/.local/share/ares35-linux/lib32/` und setzt `LD_LIBRARY_PATH` → `XInput2 2.2 available` (verifiziert: `6.776` relative Maus-Deltas, `60 FPS`).
2. **Whitescreen / Blackscreen im Gaming Mode:**
   - WineD3D-Fallback (wenn Steam `WINEDLLOVERRIDES` vorab setzte) und Hänger bei `direct-gamescope` vor der Swapchain-Erstellung.
   - **Lösung:** Erzwingt `d3d9=n` in `build_runner_env()`, setzt `ENABLE_GAMESCOPE_WSI=0` / `DISABLE_GAMESCOPE_WSI=1` und startet über **`gamescope-explorer`** (`explorer /desktop=ARES35,1280x800` + `rd.videoMode "3"`).
3. **Keine Tastatureingabe im Passwortfeld (`STEAM + X`):**
   - Der virtuelle Desktop-Container (`explorer.exe`) behielt den X11-Fokus.
   - **Lösung:** `_start_steamdeck_focus_helper()` setzt per `xdotool windowfocus` den Fokus gezielt auf das `Firefall`-Fenster.
4. **Rückkehr von `v1.5.7` (`wine-11.12-staging` + `Y/Y`):**
   - `wine-11.12-staging` und `UseTakeFocus="Y"` / `GrabFullscreen="Y"` führten auf dem echten Steam Deck zu fehlender Tastatureingabe bzw. nicht klickbarer UI. `v1.5.8` migriert automatisch zurück auf **`wine-11.23-staging`** und **`UseTakeFocus="N"` / `GrabFullscreen="N"`**.

### Optionale Rest-Checks (Desktop Mode)
- Kurztest im **Desktop Mode** mit aktiver `libXi.so.6` (inkl. `WASD`-Verhalten der externen Tastatur und automatisch ausblendender Taskleiste).
- Optional: Rücktasten (`L4`/`R4`/`L5`/`R5`) im Steam-Input-Profil belegen; Steam-Cloud-Persistenz von `configset_controller_neptune.vdf` prüfen.

### Diagnose bei Bedarf
```bash
WINEDEBUG=+rawinput,+cursor,+clipping,+event python3 ares35-linux.py play --dir "<spielordner>" 2>&1 \
  | grep -i -E "libXi|XInput|RawMotion|valuator|ClipCursor|Grab|FocusIn|FocusOut|rawinput" \
  | head -n 200
```

---

## 7. Weiterführende Dokumentation
- [`README-DE.md`](../README-DE.md) | [`README-EN.md`](../README-EN.md)
- [`GRAPHICS-TROUBLESHOOTING-DE.md`](../GRAPHICS-TROUBLESHOOTING-DE.md) | [`GRAPHICS-TROUBLESHOOTING-EN.md`](../GRAPHICS-TROUBLESHOOTING-EN.md)
- [`QUICKSTART-DE-EN.txt`](../QUICKSTART-DE-EN.txt)
- [`mod-manager/README-DE.md`](../mod-manager/README-DE.md) | [`mod-manager/README-EN.md`](../mod-manager/README-EN.md)
- [`steamdeck/README.md`](../steamdeck/README.md)
