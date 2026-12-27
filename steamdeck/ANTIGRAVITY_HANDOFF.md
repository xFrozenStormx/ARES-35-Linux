# Handoff-Anleitung für Antigravity (GitHub-Integration)

Dieses Paket enthält alle relevanten Dokumentations- und Konfigurationsdateien aus dem Steam-Deck-Projekt **`ares35-steamdeck`**, **bereinigt** für die Veröffentlichung oder Versionierung auf GitHub.

**Stand:** 27.12.2026 (Gaming Mode vollständig funktionsfähig inkl. DXVK-, Focus-Helper- und 32-Bit-`libXi.so.6`-Fix; verbose `WINEDEBUG`-Flags wieder entfernt).

---

## Prompt für Antigravity auf dem anderen Gerät

Du kannst Antigravity einfach schreiben:

> Bitte lies `ANTIGRAVITY_HANDOFF.md` in diesem entpackten Ordner und integriere die Dateien sauber in mein GitHub-Repository (inkl. sinnvoller Ordnerstruktur, `.gitignore`, Commit und Push-Vorbereitung). Prüfe vor dem Commit kurz auf verbliebene persönliche Daten.

---

## Inhalt dieses Pakets

```text
ares35-steamdeck-export/
├── ANTIGRAVITY_HANDOFF.md
├── README.md
├── .gitignore
└── configs/
    ├── ares35-linux.desktop
    ├── ares35-local.example.json
    ├── configset_controller_neptune.snippet.vdf
    ├── dxvk.conf
    ├── kwinrc-xwayland.snippet.ini
    ├── kwinrulesrc
    ├── settings.con
    ├── videosettings.ini
    ├── wine-steamdeck
    └── wine-x11-driver.reg
```

---

## Was bereits bereinigt wurde

- **`ares35-local.json` → `ares35-local.example.json`:** persönliche E-Mail-Adresse aus `last_login` entfernt.
- **`configset_controller_neptune.vdf` → `configset_controller_neptune.snippet.vdf`:** auf den relevanten `ares-35 (firefall)`-Eintrag gekürzt (keine komplette persönliche Steam-Spieleliste).
- **`kwinrc` → `kwinrc-xwayland.snippet.ini`:** auf den relevanten `[Xwayland]`-Abschnitt (`XwaylandEisNoPrompt=true`) gekürzt.
- **`README.md`:** Steam-User-ID durch `<STEAM_USER_ID>` ersetzt, keine persönlichen Hashes/AppIDs/E-Mails.
- **Keine Binärdateien / Logs / Backups:** `libXi.so.6.1.0`, `*.bak*` und `*.log` sind ausgeschlossen; `.gitignore` blockiert zusätzlich `lib32/`, `*.so` und `*.so.*`.

---

## Empfohlene Integration ins GitHub-Repo

1. **Variante A — eigenes Repo (`ares35-steamdeck`):**
   - Inhalt direkt ins Root des Repos übernehmen.
   - `chmod +x configs/wine-steamdeck configs/ares35-linux.desktop` (auf Linux/macOS, damit Ausführungsrechte in Git erhalten bleiben).
2. **Variante B — Unterordner in einem bestehenden Repo:**
   - Z. B. nach `steamdeck/` oder `docs/steamdeck/` kopieren und die `configs/`-Verweise beibehalten.
   - `.gitignore`-Einträge sinnvoll mit dem bestehenden `.gitignore` zusammenführen (nicht überschreiben).
3. **Vorschlag für Commit-Message:**
   ```text
   Update ARES-35 Steam Deck fixes (Gaming Mode, focus helper, libXi Raw Input)
   ```
4. **Vor dem Push prüfen:**
   - Falls das Repo öffentlich ist und `/home/deck/...` stört, optional durch `$HOME/...` ersetzen (in `ares35-local.example.json`, `ares35-linux.desktop`, `wine-steamdeck`, `README.md`).

---

## Aktueller Projektstatus (27.12.2026)

- **Funktioniert vollständig im Gaming Mode:**
  - `wine-11.23-staging` + `wine-steamdeck` (`gamescope-explorer`, `ENABLE_GAMESCOPE_WSI=0`, `DISABLE_GAMESCOPE_WSI=1`, `rd.videoMode "3"`).
  - DXVK `v2.6.2` (`d3d9=n` erzwungen, kein WineD3D-Whitescreen mehr).
  - Login & virtuelle Tastatur (`STEAM + X`) über `[focus-helper]` (`xdotool windowfocus`).
  - Kamera/Umschauen mit rechtem Trackpad & rechtem Stick via 32-Bit-`libXi.so.6` (`XInput2 2.2`, Raw Input `WM_INPUT`).
  - Steam-Deck-Controller (`controller_neptune_wasd.vdf`).
  - Verbose `WINEDEBUG`-Tracing-Flags wieder entfernt.
- **Optional offen:**
  1. Kurztest im Desktop Mode mit `libXi.so.6` (inkl. `WASD`-Verhalten der externen Tastatur).
  2. KDE-Taskleiste automatisch ausblenden prüfen (~44 px Überdeckung unten im Desktop Mode).
  3. Steam-Cloud-Persistenz von `configset_controller_neptune.vdf` nach Steam-Neustart prüfen.
  4. Optional: Rücktasten (`L4`/`R4`/`L5`/`R5`) im Steam-Input-Profil belegen.
