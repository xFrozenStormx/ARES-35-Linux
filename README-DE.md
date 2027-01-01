# ARES-35 unter Linux installieren & spielen (Community-Anleitung)

Diese Anleitung beschreibt Schritt für Schritt, wie du **ARES-35** (Firefall Open Beta `v0.7.1688`) auf **Linux** (z. B. Bazzite, SteamOS, Fedora, Ubuntu, Arch) mit **60 FPS und ohne Grafikfehler** installierst, konfigurierst und spielst — mithilfe des abhängigkeitsfreien Python-3-Skripts [ares35-linux.py](./ares35-linux.py).

> **Sicherheit & Datenschutz:** Dieses Paket enthält **keine** Server-IPs, Zertifikate, Schlüssel, Upload-Tokens oder Tester-IDs. Das Skript liest die Verbindungsparameter direkt aus deiner persönlichen `ARES35-Launcher.ps1` vom ARES-35-Host. Gib deine `ARES35-Launcher.ps1` **niemals** an Dritte weiter!

### Enthaltene Dateien (zum Teilen geeignet)
- `ares35-setup-gui.py` — **Grafischer Setup- & Verwaltungs-Assistent** (GTK 4 mit nativen KDE/GNOME-Dialogen + Tkinter-Fallback, DE/EN + erweiterbar über `locales/*.json`)
- `ares35-linux.py` — Installer, Updater & Launcher (CLI + originale ARES-35 Launcher-Oberfläche via `--gui` / `gui`)
- `ares35-configure-hardware.py` — Automatische Hardware- & 32-Bit-Vulkan-Erkennung zum Einrichten von `ares35-local.json`
- `mod-manager/ares35-mods.py` — Nativer Linux-Mod-Manager (CLI + GTK-4-GUI, auch eigenständig nutzbar — siehe [mod-manager/README-DE.md](./mod-manager/README-DE.md))
- `dxvk.conf` — Empfohlene DXVK-Konfiguration für ARES-35
- `ares35-local.example.json` — Beispiel-Konfiguration für DXVK + Hybrid-Laptops
- `README-DE.md` / `README-EN.md` — Installations- & Konfigurationsanleitung (DE / EN)
- `GRAPHICS-TROUBLESHOOTING-DE.md` / `GRAPHICS-TROUBLESHOOTING-EN.md` — Ausführliche Grafik- & DXVK-Fehlerbehebung (DE / EN)

---

## Warum 32-Bit-Wine statt 64-Bit-Proton?

`FirefallClient.exe` ist eine 32-Bit-Direct3D-9-Anwendung mit integriertem Watchdog/Debugger (`RedHanded.exe`):
- Unter **64-Bit-Proton** (WoW64) startet das Spiel `64\RedHanded.exe`, was beim 64-Bit-auf-32-Bit-Debugging unter Wine/Proton mit `Failed to initialize redhanded (error=0x2d024f78)` abbricht.
- In einem **32-Bit-Wine-Prefix (`WINEARCH=win32`)** nutzt Firefall automatisch die **32-Bit-`RedHanded.exe`** — damit startet das Spiel sauber.

---

## Voraussetzungen

1. **Python 3** (auf fast allen Linux-Distributionen vorinstalliert)
2. **32-Bit-fähiges Wine** — empfohlen: **Wine-Proton (Kron4ek) Latest** (wird von `ares35-linux.py install` bzw. `install-runner` **automatisch** heruntergeladen und installiert; alternativ z. B. Wine-Staging Kron4ek oder Wine-GE 8-26) — *kein reines 64-Bit-Proton*
3. **`winetricks`** — installiert automatisch `d3dcompiler_43`, `d3dx9` und **`vcrun2008`** (wichtig gegen Shader-Abstürze und verschwindende Figuren/NPCs/Gegner!)
4. **Dein persönliches ARES-35-Launcher-Paket** vom Host (enthält `ARES35-Launcher.ps1`)
5. **~12 GB freier Speicherplatz** in einem möglichst **kurzen Pfad** (z. B. `~/ARES35-Online` oder `/mnt/games/ARES35-Online` — Firefalls Audio-Loader mag Pfade über ~45 Zeichen nicht)

---

## Schritt-für-Schritt-Installation

### Schnellstart mit grafischer Oberfläche (empfohlen)
```bash
python3 ares35-setup-gui.py
# oder:
python3 ares35-linux.py setup-gui
```
Der grafische Setup-Assistent nutzt native KDE-Plasma-/GNOME-Datei- und Ordnerdialoge und führt dich komplett durch Spielordner-Auswahl (inkl. 45-Zeichen-Prüfung), `ARES35-Launcher.ps1`, Login / Invite-Code, automatische Runner-Installation (`Wine-Proton (Kron4ek) Latest`), Hardware-Erkennung, DXVK v2.6.2 sowie das Erstellen einer Desktop-Verknüpfung. Über den Sprach-Umschalter oben rechts kannst du zwischen Deutsch und Englisch wechseln (weitere Sprachen lassen sich einfach als `locales/<code >.json` ergänzen).

---

### Alternativ per Terminal (CLI)

### 1. Ordner vorbereiten
Lege alle Dateien aus diesem Paket (`ares35-linux.py`, `dxvk.conf` usw.) in einen beliebigen Ordner.

### 2. (Optional) Wine-Runner prüfen oder vorab installieren
```bash
python3 ares35-linux.py runners
# Empfohlenen Runner 'Wine-Proton (Kron4ek) Latest' manuell installieren/aktualisieren:
python3 ares35-linux.py install-runner
```
Das Skript erkennt Lutris-/System-Wine-Runner automatisch und bevorzugt **Wine-Proton (Kron4ek) Latest**. Falls dieser noch nicht installiert ist, lädt `install` ihn **automatisch** herunter (mit `--no-auto-runner` abschaltbar).

### 3. (Falls noch kein Account vorhanden) Invite-Code einlösen
```bash
python3 ares35-linux.py invite --launcher "/pfad/zu/ARES35-Launcher.ps1"
```

### 4. Spiel installieren & 32-Bit-Prefix einrichten
```bash
python3 ares35-linux.py install \
  --launcher "/pfad/zu/ARES35-Launcher.ps1" \
  --dir "$HOME/ARES35-Online" \
  --save-config
```

Was dabei automatisch passiert:
1. Anmeldung am ARES-35-Server (TLS-Certificate-Pinning + HMAC-SHA1-Signatur)
2. RSA-Signaturprüfung des Manifests & paralleler, fortsetzbarer Download (~11 GB) mit SHA-256-Verifikation jeder Datei
3. Erstellen von `lan-client.json`
4. Prüfen / **automatisches Installieren von `Wine-Proton (Kron4ek) Latest`** (32-Bit-fähig, ohne WoW64 — nach `~/.local/share/lutris/runners/wine/` falls Lutris existiert, sonst Lutris-unabhängig nach `~/.local/share/ares35-linux/runners/`)
5. Anlegen des 32-Bit-Wine-Prefixes (`<dir>/.wine32-prefix`, `WINEARCH=win32`)
6. Import von `server.cer` in die Wine-Registry (`CurrentUser\Root`) per `regedit.exe` (notwendig für WinHTTP)
7. Installation von **`d3dcompiler_43`**, **`d3dx9`** und **`vcrun2008`** per `winetricks`:
   - `d3dcompiler_43` + `d3dx9` beheben den DX9-Shader-Startfehler (`tex2Dlod is not defined`)
   - **`vcrun2008`** (native `msvcr90`, `msvcp90`, `vcomp90`/OpenMP) behebt das blickwinkelabhängige Verschwinden von Charakteren, NPCs, Gegnern, Thumpern und Plakaten
8. **Automatische Hardware-Konfiguration** (erkennt NVIDIA/AMD/Intel, Hybrid-GPUs & 32-Bit-Vulkan-ICD, kopiert `dxvk.conf` und schreibt `<dir>/ares35-local.json`)
9. **Automatische DXVK-v2.6.2-Installation** (sofern 32-Bit-Vulkan erkannt wurde): kopiert `x32/d3d9.dll` ins Prefix, benennt den lokalen Shim `system/bin/d3d9.dll` in `.gatefix.bak` um und leert ggf. alten `shaders.shdpak`-Cache

*(Für spätere Updates einfach erneut `install` mit demselben `--dir` ausführen — unveränderte Dateien werden per SHA-256 übersprungen. Mit `--no-auto-runner` bzw. `--no-auto-dxvk` lassen sich die automatischen Downloads bei Bedarf deaktivieren.)*

---

## Grafik-Setup (DXVK v2.6.2 — 60 FPS, saubere Partikel/Wasser/Modelle)

Mit WineD3D OpenGL laufen Partikel oft als schwarze Vierecke, Wasser bleibt untexturiert und die FPS liegen meist unter 20. Mit **DXVK v2.6.2** läuft ARES-35 mit stabilen **60 FPS** und sauberer Grafik.

> **Automatisch erledigt:** Bei einer Installation über `ares35-linux.py install` werden Hardware-Erkennung, `ares35-local.json`, `dxvk.conf`, **DXVK v2.6.2 (`x32/d3d9.dll`)** und das Umbenennen des lokalen `d3d9.dll`-Shims bereits **vollautomatisch** eingerichtet! Die folgenden Befehle brauchst du nur für nachträgliche Änderungen (z. B. nach GPU-/Treiberwechsel).

### Nachträglich / einzeln ausführen (empfohlen)
```bash
# Hardware-Konfiguration + automatische DXVK-v2.6.2-Installation in einem Schritt:
python3 ares35-linux.py configure-hardware --dir "$HOME/ARES35-Online"
# Oder direkt über den Hardware-Konfigurator (inkl. Auto-DXVK, --dry-run, --hud, --mode wined3d):
python3 ares35-configure-hardware.py --dir "$HOME/ARES35-Online"
# Nur DXVK v2.6.2 installieren / neu installieren:
python3 ares35-linux.py install-dxvk --dir "$HOME/ARES35-Online"
```

### Manuelles Setup (falls gewünscht)
1. [DXVK v2.6.2](https://github.com/doitsujin/dxvk/releases/tag/v2.6.2) herunterladen und `x32/d3d9.dll` nach `$HOME/ARES35-Online/.wine32-prefix/drive_c/windows/system32/d3d9.dll` kopieren.
2. Lokalen Shim `system/bin/d3d9.dll` in `d3d9.dll.gatefix.bak` umbenennen (macht `ares35-linux.py` auch automatisch beim Start).
3. [dxvk.conf](./dxvk.conf) in den Spielordner kopieren und `env`-Variablen analog zu [ares35-local.example.json](./ares35-local.example.json) in `$HOME/ARES35-Online/ares35-local.json` eintragen:

```json
"env": {
  "WINEARCH": "win32",
  "WINEDLLOVERRIDES": "d3d9=n;nvapi,nvapi64=d",
  "DXVK_CONFIG_FILE": "/pfad/zu/ARES35-Online/dxvk.conf",
  "LC_ALL": "C"
}
```
Für **AMD-GPUs** (keine NVIDIA-Variablen eintragen! 32-Bit-RADV-Treiber erforderlich: Fedora/Bazzite `mesa-vulkan-drivers.i686`, Arch/SteamOS `lib32-vulkan-radeon`, Ubuntu/Debian `mesa-vulkan-drivers:i386`):
```json
"env": {
  "WINEARCH": "win32",
  "WINEDLLOVERRIDES": "d3d9=n",
  "DXVK_CONFIG_FILE": "/pfad/zu/ARES35-Online/dxvk.conf",
  "VK_ICD_FILENAMES": "/usr/share/vulkan/icd.d/radeon_icd.i686.json",
  "LC_ALL": "C"
}
```
*(Nur bei Hybrid-Laptops mit dedizierter AMD-GPU zusätzlich `"DRI_PRIME": "1"`.)*

Für **Hybrid-Laptops (Intel + NVIDIA)** zusätzlich ergänzen (ICD-Pfad ggf. an deine Distro anpassen):
```json
  "DXVK_FILTER_DEVICE_NAME": "NVIDIA",
  "VK_ICD_FILENAMES": "/usr/share/vulkan/icd.d/nvidia_icd.i686.json",
  "__NV_PRIME_RENDER_OFFLOAD": "1",
  "__GLX_VENDOR_LIBRARY_NAME": "nvidia"
```

> **2-Sekunden-Check, ob DXVK wirklich aktiv ist:** Starte einmalig mit `--hud` (`python3 ares35-configure-hardware.py --dir "$HOME/ARES35-Online" --hud`). Erscheint oben links im Spiel das DXVK-Overlay (z. B. `RADV ...` oder `NVIDIA ...` + FPS), ist DXVK aktiv. Fehlt es, läuft noch WineD3D OpenGL (meist fehlt `x32/d3d9.dll` im Prefix, der 32-Bit-Vulkan-Treiber oder es stehen falsche GPU-Variablen in `ares35-local.json`).

### 4. Shader-Cache leeren (falls zuvor mit WineD3D gestartet)
```bash
rm -f "$HOME/ARES35-Online/.wine32-prefix/drive_c/users/"*/"AppData/Local/Red 5 Studios/ARES35-Online/cache/shaders.shdpak"
```

---

## Spielen & Originaler ARES-35 Launcher (GUI)

### Originale Launcher-Oberfläche (empfohlen & ideal für Desktop-Verknüpfungen)
Wenn auf deinem System **GTK 4 + WebKitGTK 6.0** (`python3-gobject` + `webkitgtk6.0` — z. B. auf Bazzite/Fedora vorinstalliert) vorhanden ist und der Ordner `a35-launcher/ui/` neben deiner `ARES35-Launcher.ps1` liegt, öffnet `--gui` (oder der Befehl `gui`) die **originale ARES-35 HTML/WebGL-Oberfläche** inkl. animiertem Thumper, Login/Remember-Me, Account-Erstellung, Update/Verify-Fortschritt, Linux-„Check my PC“ und Website-/Donate-Links:
```bash
python3 ares35-linux.py play --dir "$HOME/ARES35-Online" --gui
# oder direkt:
python3 ares35-linux.py gui --dir "$HOME/ARES35-Online"
```
*(Optional: mit `--ui-dir /pfad/zu/a35-launcher/ui` lässt sich der UI-Ordner manuell angeben. Falls WebKitGTK oder der UI-Ordner fehlen — oder mit `--simple-gui` — fällt der Launcher automatisch auf Tkinter, `kdialog` oder `zenity` zurück.)*

### Direkt per Terminal (CLI)
```bash
python3 ares35-linux.py play --dir "$HOME/ARES35-Online"
```

---

## Mods & Addons unter Linux verwalten (nativer Mod-Manager)

Über den integrierten **ARES-35 Linux Mod-Manager** ([mod-manager/ares35-mods.py](./mod-manager/ares35-mods.py)) kannst du Firefall/ARES-35-Mods (`.zip`-Archive mit oder ohne `melder_info.ini`) direkt unter Linux verwalten — ganz ohne Meldii/Wine/.NET:

- **Im Launcher:** Klicke unten links im ARES-35 Launcher-Fenster auf den Button **„MODS“**.
- **Als eigenes GTK-4-Fenster:**
  ```bash
  python3 ares35-linux.py mods --dir "$HOME/ARES35-Online" --gui
  ```
- **Per Terminal (CLI):**
  ```bash
  python3 ares35-linux.py mods --dir "$HOME/ARES35-Online" add ~/Downloads/Cartographer.zip
  python3 ares35-linux.py mods --dir "$HOME/ARES35-Online" list
  python3 ares35-linux.py mods --dir "$HOME/ARES35-Online" guide cartographer
  # Optional eigener Mod-Speicherort, Mod-ZIP-Ordner & Addons-Zielordner (z. B. im Home-Verzeichnis):
  python3 ares35-linux.py mods --dir "$HOME/ARES35-Online" --mods-dir "$HOME/ARES35-Mods" --zips-dir "$HOME/Mods" --addons-dir "$HOME/Documents/Firefall/Addons" --gui
  ```

Funktionen im Überblick: verlustfreies Aktivieren/Deaktivieren über `<dir>/.ares35-mods/` (standardmäßig; **Mods Storage**, **Mod ZIPs Folder** (`~/Downloads`) und **Addons Folder** (z. B. `~/Documents/Firefall/Addons` statt `<dir>/system/gui/components/MainUI/Addons`, inkl. Symlink-Unterstützung) sind im Mod-Manager frei wählbar und werden in `~/.config/ares35-linux/mod-manager.json` gespeichert, inkl. Umzugsassistent), automatisches Backup & Konflikt-Erkennung, automatischer Update-Schutz nach `install`/Verify, Quick-Guide-Anzeige sowie Erkennung manuell installierter Addons. Das Spielverzeichnis wird aus der Setup-GUI (`--dir` / `setup-gui.json`) übernommen. Der Unterordner `mod-manager/` kann auch komplett eigenständig geteilt und ausgeführt werden (Details in [mod-manager/README-DE.md](./mod-manager/README-DE.md)).

---

## Kurz-FAQ & Fehlerbehebung

Ausführliche Grafik-Details stehen in [GRAPHICS-TROUBLESHOOTING-DE.md](./GRAPHICS-TROUBLESHOOTING-DE.md).

| Problem | Ursache | Lösung |
|---|---|---|
| `Failed to initialize redhanded (error=0x2d024f78)` | 64-Bit-Prefix / Proton (WoW64) | 32-Bit-Wine-Runner mit `WINEARCH=win32` und frischem `.wine32-prefix` nutzen |
| Absturz nach 1 Sek. Blackscreen (`tex2Dlod is not defined`) | Wine-Builtin-`d3dcompiler` | `winetricks -q d3dcompiler_43 d3dx9` ausführen (erledigt `setup-prefix` automatisch) |
| Sofort-Crash mit DXVK (`0xc0000005` bei `0x00000000`) | Lokale `system/bin/d3d9.dll` (`gatefix`) kollidiert mit DXVK | `system/bin/d3d9.dll` in `d3d9.dll.gatefix.bak` umbenennen |
| Schwarze Partikel, fehlende Wassertexturen, kaputte Meshes, <20 FPS | WineD3D OpenGL oder alter Shader-Cache | DXVK v2.6.2 nutzen, `LC_ALL=C` setzen und `shaders.shdpak` löschen |
| Charakter, NPCs, Gegner, Thumper & Plakate verschwinden je nach Kamerawinkel | Wine-Builtin `msvcr90`/`msvcp90`/`vcomp90` statt nativer VC++ 2008 Runtime | `winetricks -q vcrun2008` im `.wine32-prefix` installieren (erledigt `setup-prefix` jetzt automatisch) |
| Login meldet `unable to issue login request` (`WinHTTP err=0x2f7d`) | `server.cer` fehlt in der Wine-Registry | `python3 ares35-linux.py setup-prefix --dir <dir>` ausführen |
| Diagnose-Log erstellen | — | `--debug` an `play` anhängen → schreibt `<dir>/ares35-debug.log` |

---

## Was geteilt werden darf (und was nicht)

- **Darf geteilt werden:** `ares35-setup-gui.py`, `ares35-linux.py`, `ares35-configure-hardware.py`, `mod-manager/` (`ares35-mods.py`, `README-DE.md`, `README-EN.md`), `dxvk.conf`, `ares35-local.example.json`, `README-DE.md`, `README-EN.md`, `GRAPHICS-TROUBLESHOOTING-DE.md`, `GRAPHICS-TROUBLESHOOTING-EN.md`
- **Niemals teilen:** deine persönliche `ARES35-Launcher.ps1`, `lan-client.json`, `server.cer`, `ares35-local.json`, `.ares35-launcher/linux-session.json` oder Zugangsdaten.
