# ARES-35 (Firefall) auf dem Steam Deck

**Stand:** 24.12.2026  
**Ziel:** ARES-35 (Firefall Open Beta `v0.7.1688`, 32-Bit DX9) soll auf dem Steam Deck sowohl im **Desktop Mode** als auch im **Gaming Mode** sauber mit Maus/Trackpad, Touchscreen, Eingabefeldern und virtueller Tastatur (`STEAM + X`) laufen.

---

## Aktuelle Konfiguration (aktiv)

| Komponente | Pfad / Wert |
|---|---|
| Spielordner | `/home/deck/Games/ARES-35 Game` |
| Linux-Launcher (`v1.5.0`) | `/home/deck/Games/ARES35-Linux/ares35-linux.py` |
| 32-Bit-Wine-Prefix | `/home/deck/Games/ARES-35 Game/.wine32-prefix` |
| Aktiver Wrapper (`ares35-local.json`) | `/home/deck/.local/share/ares35-linux/runners/Wine-Proton (Kron4ek) Latest/bin/wine-steamdeck` |
| Tatsächlicher Wine-Runner | `/home/deck/.local/share/ares35-linux/runners/wine-11.23-staging/bin/wine` (`wine-11.23 (Staging)`, ohne Proton-Patches) |
| DXVK | `v2.6.2` (32-Bit `d3d9.dll` im Prefix) |
| Anzeigemodus (`settings.con`) | `rd.videoMode "3"` (Borderless Window, `1280x800`) |
| Benutzerprofil (Wine-Staging) | `.wine32-prefix/drive_c/users/deck/AppData/Local/Red 5 Studios/ARES35-Online/` |
| Desktop-Verknüpfung | `/home/deck/.local/share/applications/ares35-linux.desktop` (Kopie in `configs/`) |
| Steam-Eintrag (Gaming Mode) | `ARES-35 (Firefall)` in `/home/deck/.local/share/Steam/userdata/<STEAM_USER_ID>/config/shortcuts.vdf` |

### Konfigurationsdateien in `configs/`
- `ares35-local.example.json` (bereinigte Vorlage ohne `last_login`)
- `wine-steamdeck`
- `settings.con`
- `videosettings.ini`
- `dxvk.conf`
- `ares35-linux.desktop`
- `wine-x11-driver.reg` (`UseTakeFocus="N"`, `GrabFullscreen="N"`)
- `kwinrulesrc` (verhindert Vollbild für `ARES35 - Wine Desktop`, Rahmen aus, `1280x800` auf `0,0`)
- `kwinrc-xwayland.snippet.ini` (`[Xwayland]` mit `XwaylandEisNoPrompt=true`, damit XWayland/Steam-Tastatur synthetische Eingaben via `libei`/EIS ohne Rückfrage/Blockade senden darf)
- `configset_controller_neptune.snippet.vdf` (Steam-Controller-Profil `ares-35 (firefall)` auf `"template" "controller_neptune_wasd.vdf"` umgestellt)

---

## Wie `wine-steamdeck` umschaltet
- **Desktop Mode** (`GAMESCOPE_WAYLAND_DISPLAY` leer): startet `FirefallClient.exe` in `explorer /desktop=ARES35,1280x800` (kein verschachteltes `gamescope`, keine `libei`-Fehler).
- **Gaming Mode** (`GAMESCOPE_WAYLAND_DISPLAY` gesetzt): startet `wine-11.23-staging` direkt in Steams nativem `gamescope` (kein doppeltes Nesting).
- **Alle anderen Wine-Befehle** (`reg`, `winecfg`, `winetricks`): werden direkt an `wine-11.23-staging` durchgereicht.

---

## Gefundene Ursachen
1. **Hochformat-XWayland im Desktop Mode:** `xrandr` meldet `eDP-1` im Desktop Mode mit `800x1280` (gedreht). Dadurch crasht exklusives Vollbild (`rd.videoMode "1"`), Borderless (`"3"`) wird verzerrt und Windowed (`"0"`) auf `800x720` beschnitten.
2. **X11-Input-Fokus (`WM_HINTS`):** Ohne `UseTakeFocus="N"` stand `Client accepts input or input focus: False` (KDE Plasma Wayland / XWayland Fokus-Problem). Mit `UseTakeFocus="N"` und `GrabFullscreen="N"` steht es auf `True`.
3. **Nested `gamescope` (`3.16.30.2`) mit `libei`:** Im Desktop Mode erzeugte das verschachtelte `gamescope` den Fehler `[xwayland ei] Unhandled event EI_EVENT_SYNC (91)` / `[gamescope] [Error] gamescope_ei: Unhandled libei event!`.
4. **Raw Input (`WM_INPUT`):** `FirefallClient.exe` nutzt neben Win32-Messages `WM_INPUT` (auf einem eigenen Fenster/Thread) sowie `DINPUT8.dll` und `XINPUT1_3.dll`. Synthetische `xdotool`-Eingaben reichen daher nicht als endgültiger Eingabe-Test.
5. **Profil-Ordner bei Non-Proton Wine:** `wine-11.23-staging` nutzt `drive_c/users/deck/...` statt `drive_c/users/steamuser/...`. `settings.con` und `videosettings.ini` wurden dorthin kopiert.
6. **Steam-Deck-Controller (`controller_neptune`):**
   - Das bisherige Steam-Input-Profil `ares-35 (firefall)/controller_neptune.vdf` war auf die reine XInput-Vorlage *Gamepad With Joystick Trackpad* eingestellt.
   - Firefall `v0.7.1688` bietet im UI jedoch keine vollständige Gamepad-Belegung (`keybinds.json` enthält keine Gamepad-Bindings; `Options -> Gameplay` bietet nur `INVERT_GAMEPAD` und `AIM_SENSITIVITY_GAMEPAD`).
   - Zusätzlich fehlt im System die 32-Bit-`libSDL2-2.0.so.0` (`/usr/lib32/libSDL2*`), obwohl `winebus.sys` im 32-Bit-Prefix `Enable SDL=1` und `DisableHidraw=1` gesetzt hat (`winebus.so` kann SDL daher nicht laden).
   - **Lösung ohne Beeinträchtigung von externer Maus/Tastatur:** `configset_controller_neptune.vdf` stellt `ares-35 (firefall)` auf Steam Inputs Vorlage `controller_neptune_wasd.vdf` (*Tastatur (WASD) und Maus*) um. Steam übersetzt dabei ausschließlich den integrierten Steam-Deck-Controller in Tastatur-/Mauseingaben (WASD linker Stick, Click = `LEFT_SHIFT`, Maus rechter Stick/rechtes Trackpad, L2/R2 Rechts-/Linksklick, `1`–`4` linkes Trackpad, `A`/`B`/`X`/`Y` = `SPACE`/`E`/`R`/`F`, `L1`/`R1` Mausrad, `Menu`/`View` = `TAB`/`ESC`), während physische USB-/Bluetooth-Maus und -Tastatur sowie `STEAM + X` unverändert funktionieren. Keine `EVIOCGRAB`-Hacks und kein riskantes Aktivieren von `DisableHidraw=0` an den rohen HID-Interfaces (`28de:1205`). Die vier Rücktasten (`L4`/`R4`/`L5`/`R5`) sind in der Standard-Vorlage noch unbelegt.
   - **Wichtig — Start über Steam erforderlich:** Laut `/home/deck/Games/ARES-35 Game/wine-steamdeck.log` waren frühere Starts über die Desktop-Verknüpfung (`ares35-linux.desktop`) mit leerem `SteamGameId=` erfolgt. Das Per-Game-Profil `controller_neptune_wasd.vdf` greift **nur**, wenn `ARES-35 (Firefall)` über Steam gestartet wird, sonst gilt Steams globales Desktop-Layout.
   - **Steam-Cloud-Hinweis (`remotecache.vdf`):** Nach manueller Änderung an `configset_controller_neptune.vdf` kann Steam die Datei über die Cloud zurücksetzen. Falls nötig, in Steam einmalig **Controller-Einstellungen → Vorlage → *Tastatur (WASD) und Maus*** wählen (oder Steam vor der Änderung komplett beenden).

---

## Testergebnisse im Überblick

| Test / Runner | Ergebnis |
|---|---|
| `Kron4ek wine-proton-11.0-3` (Standard) | Rendert `1280x800` scharf, aber Eingaben/Buttons reagieren in Desktop & Gaming Mode nicht zuverlässig; `Options` fror ein |
| `Kron4ek wine-proton-11.0-3` + `DISABLE_GAMESCOPE_WSI=1` | Behob das Einfrieren/Eingabeproblem nicht |
| `Kron4ek wine-proton-11.0-3` + `PROTON_NO_NTSYNC=1` | Behob das Eingabeproblem nicht |
| `winewayland.drv` (nativ) | Scheitert an fehlenden 32-Bit-Bibliotheken (`libxkbcommon.so.0`, `libxkbregistry.so.0`) |
| `GE-Proton10-27` (`wine-10.0 Staging`) | Crash mit `winex11.drv/xvidmode.c:164: xf86vm_free_modes: Assertion` (auch in `gamescope`) |
| `UMU-Proton-9.0-4e` (`wine-9.0`) | Startet ohne Steam Linux Runtime nicht (`nodrv_CreateWindow`) |
| `Wine-GE 8-26` (`wine-8.0 Staging`) | Hängt beim Anlegen eines frischen 32-Bit-Prefixes (`nodrv_CreateWindow` / `wineserver`); wieder entfernt |
| **`Kron4ek wine-11.23-staging`** (aktiv) | **Startet stabil @ `1280x800`, `60 FPS`, lieferte erstmals sauberes `GUI Requested application shutdown` (`no error`)** |

---

## Offene Prüfung / Stand (24.12.2026)
### Bereits erfolgreich bestätigt (über Steam-Start)
- **Virtuelle Tastatur (`STEAM + X`):** funktioniert mit `XwaylandEisNoPrompt=true` in `~/.config/kwinrc` (nach `qdbus6 org.kde.KWin /KWin reconfigure`) in **Kate**, im **Hauptmenü / Login** und im **Ingame-Chat**.
- **Steam-Deck-Controller (`controller_neptune_wasd.vdf`):** funktioniert beim Start über Steam einwandfrei; der linke Stick (`WASD`) bewegt den Charakter durchgehend wie erwartet.
- **Externe Tastatur & Maus:** funktionieren für Login, UI und Ingame-Chat parallel zum Steam-Deck-Controller.
- **Bildschirm-Ausschnitt (Screenshot `1280x800`):** Ursache erkannt — die KDE-Taskleiste unten überdeckt ~44 px (wegen `fullscreen=false` in `kwinrulesrc` für `STEAM + X`), zusätzlich liegt oben eine ~22 px hohe Firefall-Titelleiste (`Firefall Open Beta - Stage 1 (v0.7.1688)`).

### Noch offen
1. **Externe Tastatur `WASD` (nur kurzer Impuls):**
   - Auf der physischen externen Tastatur wirken `WASD` beim Gedrückthalten nur wie eine kurze positive Flanke (Charakter bewegt sich nur kurz).
   - Mit dem **linken Stick des Steam Decks** (`WASD` über Steam Input) tritt das Problem **nicht** auf.
   - Mögliche Ansätze zum Prüfen: Key-Repeat/Release-Verhalten zwischen XWayland/Wine (`WINEDEBUG=+key,+rawinput`), `controller_neptune_wasd.vdf`/Steam-Input-Wechselwirkung (synthetische Key-Up-Events?) oder `explorer /desktop` vs. direktes Fenster.
2. **Taskleiste automatisch ausblenden:** Test abschließen, ob das untere HUD/Fähigkeitsleiste dadurch vollständig sichtbar ist (und entscheiden, ob die ~22 px Titelleiste oben stört).
3. **Steam-Cloud-Check (`remotecache.vdf`):** Nach dem Beenden von Steam prüfen, ob `configset_controller_neptune.vdf` weiterhin `"template" "controller_neptune_wasd.vdf"` enthält.
4. **Optional:** Rücktasten (`L4`/`R4`/`L5`/`R5`) im Steam-Input-Profil belegen; **Gaming Mode** über `ARES-35 (Firefall)` testen und `/home/deck/Games/ARES-35 Game/wine-steamdeck.log` prüfen.

## Nächste Schritte (Rollback)
- **Rollback auf Original-Runner (`wine-proton-11.0-3`):** In `ares35-local.json` den Eintrag `"runner"` wieder auf `/home/deck/.local/share/ares35-linux/runners/Wine-Proton (Kron4ek) Latest/bin/wine` setzen.
- **Rollback Steam-Controller-Profil:** Backup von `configset_controller_neptune.vdf` bei geschlossenem Steam zurückkopieren.
