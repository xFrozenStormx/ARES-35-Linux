# ARES-35 (Firefall) auf dem Steam Deck

**Stand:** 27.12.2026  
**Ziel:** ARES-35 (Firefall Open Beta `v0.7.1688`, 32-Bit DX9) soll auf dem Steam Deck sowohl im **Desktop Mode** als auch im **Gaming Mode** sauber mit Maus/Trackpad, Touchscreen, Eingabefeldern und virtueller Tastatur (`STEAM + X`) laufen.

> **Status:** Im **Gaming Mode** läuft das Spiel jetzt vollständig (`60 FPS`, DXVK `v2.6.2`, Login & Tastatur via `STEAM + X`, Kamera/Umschauen mit rechtem Trackpad & rechtem Stick via 32-Bit-`libXi.so.6` / XInput 2.2 Raw Input, sauberes Beenden).

---

## Aktuelle Konfiguration (aktiv)

| Komponente | Pfad / Wert |
|---|---|
| Spielordner | `/home/deck/Games/ARES-35 Game` |
| Linux-Launcher (`v1.5.0`) | `/home/deck/Games/ARES35-Linux/ares35-linux.py` |
| 32-Bit-Wine-Prefix | `/home/deck/Games/ARES-35 Game/.wine32-prefix` |
| Aktiver Wrapper (`ares35-local.json`) | `/home/deck/.local/share/ares35-linux/runners/Wine-Proton (Kron4ek) Latest/bin/wine-steamdeck` |
| Tatsächlicher Wine-Runner | `/home/deck/.local/share/ares35-linux/runners/wine-11.23-staging/bin/wine` (`wine-11.23 (Staging)`, ohne Proton-Patches) |
| DXVK | `v2.6.2` (32-Bit `d3d9.dll` im Prefix + `HKCU\Software\Wine\DllOverrides`: `"d3d9"="native"`) |
| 32-Bit `libXi.so.6` (Raw Input / XInput 2) | `/home/deck/.local/share/ares35-linux/lib32/libXi.so.6` → `libXi.so.6.1.0` (aus `SteamLinuxRuntime_4`) |
| Anzeigemodus (`settings.con`) | `rd.videoMode "3"` (Borderless Window, `1280x800`) |
| Benutzerprofil (Wine-Staging) | `.wine32-prefix/drive_c/users/deck/AppData/Local/Red 5 Studios/ARES35-Online/` |
| Desktop-Verknüpfung | `/home/deck/.local/share/applications/ares35-linux.desktop` (Kopie in `configs/`) |
| Steam-Eintrag (Gaming Mode) | `ARES-35 (Firefall)` in `/home/deck/.local/share/Steam/userdata/<STEAM_USER_ID>/config/shortcuts.vdf` |

### Konfigurationsdateien in `configs/`
- `ares35-local.example.json` (bereinigte Vorlage ohne `last_login`)
- `wine-steamdeck` (Dual-Mode-Wrapper mit DXVK-Fix, `ENABLE_GAMESCOPE_WSI=0`, `libXi.so.6`-`LD_LIBRARY_PATH`, `gamescope-explorer` & `[focus-helper]`)
- `settings.con`
- `videosettings.ini`
- `dxvk.conf`
- `ares35-linux.desktop`
- `wine-x11-driver.reg` (`UseTakeFocus="N"`, `GrabFullscreen="N"`)
- `kwinrulesrc` (verhindert Vollbild für `ARES35 - Wine Desktop`, Rahmen aus, `1280x800` auf `0,0`)
- `kwinrc-xwayland.snippet.ini` (`[Xwayland]` mit `XwaylandEisNoPrompt=true`, damit XWayland/Steam-Tastatur synthetische Eingaben via `libei`/EIS ohne Rückfrage/Blockade senden darf)
- `configset_controller_neptune.snippet.vdf` (Steam-Controller-Profil `ares-35 (firefall)` auf `"template" "controller_neptune_wasd.vdf"` umgestellt)

---

## Wie `wine-steamdeck` arbeitet
- **Desktop Mode** (`GAMESCOPE_WAYLAND_DISPLAY` leer, `mode=desktop-explorer`): startet `FirefallClient.exe` in `explorer /desktop=ARES35,1280x800` mit `rd.videoMode "3"` (kein verschachteltes `gamescope`, keine `libei`-Fehler).
- **Gaming Mode** (`GAMESCOPE_WAYLAND_DISPLAY` gesetzt, `mode=gamescope-explorer`):
  - setzt `ENABLE_GAMESCOPE_WSI=0` / `DISABLE_GAMESCOPE_WSI=1`,
  - startet `FirefallClient.exe` ebenfalls in `explorer /desktop=ARES35,1280x800` mit `rd.videoMode "3"` (einziger Gaming-Mode-Pfad ohne Whitescreen/Blackscreen vor Swapchain-Erstellung),
  - führt den schlanken X11-`[focus-helper]` im Hintergrund aus (stellt `LD_PRELOAD` / `LD_LIBRARY_PATH` in der Helfer-Subshell wieder her, sucht das echte `Firefall`-Fenster und führt `xdotool windowfocus` aus, damit `STEAM + X`-Tasten nicht im `explorer.exe`-Container hängen bleiben).
- **Für beide Modi (`FirefallClient.exe`):**
  - erzwingt `d3d9=n` in `WINEDLLOVERRIDES` (plus `DXVK_CONFIG_FILE` / `VK_ICD_FILENAMES` Fallback),
  - stellt `/home/deck/.local/share/ares35-linux/lib32` vor `LD_LIBRARY_PATH` (für 32-Bit-`libXi.so.6`),
  - setzt `HKCU\Software\Wine\X11 Driver\UseTakeFocus="N"`.
- **Alle anderen Wine-Befehle** (`reg`, `winecfg`, `winetricks`): werden direkt an `wine-11.23-staging` durchgereicht.

---

## 32-Bit `libXi.so.6` einrichten (Pflicht für Kamera/Umschauen)
Auf SteamOS fehlt `/usr/lib32/libXi.so.6` (nur 64-Bit ist installiert). Ohne diese Datei kann Wine kein XInput 2.0 (`XI_RawMotion`) laden und liefert **0 relative `WM_INPUT`-Maus-Deltas**.

Da keine Binärdatei ins Git-Repository gehört, wird die 32-Bit-Bibliothek lokal aus `SteamLinuxRuntime_4` bereitgestellt (kein Eingriff in SteamOS `/usr/lib32/`):

```bash
mkdir -p "$HOME/.local/share/ares35-linux/lib32"
cp "$HOME/.local/share/Steam/steamapps/common/SteamLinuxRuntime_4/steamrt4_platform_4.0.20261110.268882/files/lib/i386-linux-gnu/libXi.so.6.1.0" \
   "$HOME/.local/share/ares35-linux/lib32/libXi.so.6.1.0"
chmod 755 "$HOME/.local/share/ares35-linux/lib32/libXi.so.6.1.0"
ln -sf libXi.so.6.1.0 "$HOME/.local/share/ares35-linux/lib32/libXi.so.6"
```

---

## Gefundene Ursachen & Lösungen

### Desktop Mode & Grundlagen
1. **Hochformat-XWayland im Desktop Mode:** `xrandr` meldet `eDP-1` im Desktop Mode mit `800x1280` (gedreht). Dadurch crasht exklusives Vollbild (`rd.videoMode "1"`), Borderless (`"3"`) wird verzerrt und Windowed (`"0"`) auf `800x720` beschnitten. Lösung: `explorer /desktop=ARES35,1280x800`.
2. **X11-Input-Fokus (`WM_HINTS`):** Ohne `UseTakeFocus="N"` stand `Client accepts input or input focus: False` (KDE Plasma Wayland / XWayland Fokus-Problem). Mit `UseTakeFocus="N"` und `GrabFullscreen="N"` steht es auf `True`.
3. **Nested `gamescope` (`3.16.30.2`) mit `libei`:** Im Desktop Mode erzeugte das verschachtelte `gamescope` Fehler (`EI_EVENT_SYNC` / `Unhandled libei event!`).
4. **Profil-Ordner bei Non-Proton Wine:** `wine-11.23-staging` nutzt `drive_c/users/deck/...` statt `drive_c/users/steamuser/...`.
5. **Steam-Deck-Controller (`controller_neptune`):** Firefall `v0.7.1688` hat keine vollständige Gamepad-Belegung im UI und im System fehlt 32-Bit-`libSDL2-2.0.so.0`. Lösung: Per-Game-Vorlage `controller_neptune_wasd.vdf` (*Tastatur (WASD) und Maus*) in `configset_controller_neptune.vdf` (greift **nur** beim Start über Steam).

### Gaming Mode (`gamescope`)
6. **Whitescreen durch WineD3D-Fallback:** Im Gaming Mode wurde `d3d9=n` übersprungen, weil in `user.reg` `"d3d9"="native"` fehlte und `ares35-linux.py` `env.setdefault` nutzt. Lösung: dauerhafter Registry-Eintrag + Erzwingen von `d3d9=n` in `wine-steamdeck`.
7. **Whitescreen / Blackscreen bei `direct-gamescope`:** Alle 4 getesteten `direct-gamescope`-Kombinationen (`WineD3D+WSI+mode 3`, `DXVK+WSI+mode 3`, `DXVK+noWSI+mode 3`, `DXVK+noWSI+mode 0`) hingen vor `Presenter: Actual swapchain properties:`. Lösung: `gamescope-explorer` (`explorer /desktop=ARES35,1280x800` + `rd.videoMode "3"`) + `ENABLE_GAMESCOPE_WSI=0` / `DISABLE_GAMESCOPE_WSI=1` → startet sauber mit `60 FPS`.
8. **Keine Tastatureingabe im Passwortfeld (`STEAM + X`):** `STEAM + X` erreichte Wine zwar, aber der virtuelle Desktop-Container (`explorer.exe`) behielt den X11-Fokus (`FocusIn` erreichte `FirefallClient.exe` nicht). Lösung: `[focus-helper]` in `wine-steamdeck`, der nach dem Mapping `xdotool windowfocus` auf das `FirefallClient.exe`-Fenster setzt.
9. **Kein Umschauen / keine Kamera-Drehung:** Auf SteamOS fehlte `/usr/lib32/libXi.so.6`. Ohne sie meldete Wine `couldn't load libXi.so.6` / `XInput 2.0 not available` und erzeugte **0 relative `WM_INPUT`-Maus-Deltas**. Mit lokal bereitgestellter 32-Bit-`libXi.so.6` meldet Wine `XInput2 2.2 available`, liefert im verifizierten Gaming-Mode-Lauf **6.776** relative Maus-Deltas (`NtUserGetRawInputData`: `7.231` vs. `455` Tastatur-/Button-Events), und die Kamera funktioniert einwandfrei.

---

## Testergebnisse im Überblick

| Test / Runner | Ergebnis |
|---|---|
| `Kron4ek wine-proton-11.0-3` (Standard / `DISABLE_GAMESCOPE_WSI=1` / `PROTON_NO_NTSYNC=1`) | Rendert `1280x800` scharf, aber Eingaben/Buttons reagieren nicht zuverlässig; `Options` fror ein |
| `winewayland.drv` (nativ) | Scheitert an fehlenden 32-Bit-Bibliotheken (`libxkbcommon.so.0`, `libxkbregistry.so.0`) |
| `GE-Proton10-27` (`wine-10.0 Staging`) | Crash mit `winex11.drv/xvidmode.c:164: xf86vm_free_modes: Assertion` |
| `UMU-Proton-9.0-4e` (`wine-9.0`) | Startet ohne Steam Linux Runtime nicht (`nodrv_CreateWindow`) |
| `Wine-GE 8-26` (`wine-8.0 Staging`) | Hängt beim Anlegen eines frischen 32-Bit-Prefixes; wieder entfernt |
| `wine-11.12-staging` + `GrabFullscreen=N` / `Y` | Keine Tastatureingabe bzw. UI gar nicht anklickbar (Desktop Mode) |
| **`Kron4ek wine-11.23-staging` + `wine-steamdeck` + `libXi.so.6`** | **Gaming Mode & Login, Tastatur (`STEAM + X`), Controller und Kamera laufen stabil @ `1280x800`, `60 FPS`** |

---

## Verifizierter Stand (27.12.2026)
- **Gaming Mode (`gamescope-explorer`):**
  - Whitescreen gelöst (`Presenter: Actual swapchain properties:` @ `1280x800`, DXVK `v2.6.2`).
  - Login & virtuelle Tastatur (`STEAM + X`) funktionieren via `[focus-helper]`.
  - Kamera/Umschauen funktioniert via 32-Bit-`libXi.so.6` (`XInput2 2.2 available`, `0` Ladefehler, `6.776` relative `WM_INPUT`-Maus-Deltas im Testlauf).
  - Ausführliche `WINEDEBUG`-Tracing-Flags (`+key,+event,+cursor,+rawinput,+dinput`) wurden nach erfolgreicher Verifikation wieder aus `wine-steamdeck` entfernt.
- **Desktop Mode (`desktop-explorer`):**
  - Grundsätzlich bereits bestätigt (virtuelle Tastatur `STEAM + X`, Steam-Deck-Controller, Login/UI/Chat).
  - **Noch optional zu prüfen:** erneuter Kurztest im Desktop Mode mit `libXi.so.6` (inkl. `WASD`-Verhalten der externen Tastatur und automatisch ausblendender Taskleiste).
  - **Optional:** Rücktasten (`L4`/`R4`/`L5`/`R5`) im Steam-Input-Profil belegen; Steam-Cloud-Persistenz von `configset_controller_neptune.vdf` prüfen.

## Rollback
- **Runner:** In `ares35-local.json` den Eintrag `"runner"` wieder auf `/home/deck/.local/share/ares35-linux/runners/Wine-Proton (Kron4ek) Latest/bin/wine` setzen.
- **`libXi.so.6`:** `ARES_LIB32_DIR`/`LD_LIBRARY_PATH`-Block in `wine-steamdeck` entfernen und optional `~/.local/share/ares35-linux/lib32` löschen.
- **Steam-Controller-Profil:** Backup von `configset_controller_neptune.vdf` bei geschlossenem Steam zurückkopieren.
