# ARES-35 Native Linux Mod-Manager (Standalone)

Ein 100 % nativer, abhängigkeitsfreier **Linux-Mod-Manager** (Python 3 + GTK 4 GUI + CLI) für **ARES-35** (Firefall Open Beta `v0.7.1688`) — komplett ohne Wine, ohne zweites 64-Bit-Prefix und ohne .NET/WPF.

Kann **eigenständig** (nur dieser Ordner `mod-manager/`) oder direkt integriert im [ARES-35 Linux Launcher](../README-DE.md) genutzt werden.

---

## Funktionen

- **Automatische Mod-Erkennung für `.zip`-Archive:**
  - Liest `melder_info.ini` (`TITLE`, `AUTHOR`, `VERSION`, `COMPATIBLE`, `DEST`, `DESC`)
  - Unterstützt sowohl Ordner-Archive (z. B. `Cartographer.zip`, `DeployableHelper.zip`, `Medic!.zip`) als auch flache Archive ohne Unterordner (z. B. `PrintLink1.0.5.zip`)
  - Normalisiert Windows-Backslashes (z. B. `HammerData.zip`) automatisch
  - Speichert beiliegende `Quick Guide.txt` / `README.txt` sauber in der Bibliothek (statt lose im `Addons`-Ordner) und zeigt sie direkt in der GUI an
- **Verlustfreies Aktivieren / Deaktivieren & freie Ordnerwahl:** Alle importierten Mods bleiben standardmäßig in `<spielordner>/.ares35-mods/library/` gespeichert. Sowohl der **Mod-Speicherort (`Mods Storage`)**, der Standard-**Mod-ZIPs-Ordner (`Mod ZIPs Folder`, Standard `~/Downloads`)** als auch der **Addons-Zielordner (`Addons Folder`, Standard `<spielordner>/system/gui/components/MainUI/Addons`, z. B. `~/Documents/Firefall/Addons` im Home-Verzeichnis inkl. Symlink-Unterstützung)** lassen sich direkt im Mod-Manager (oder per `--mods-dir` / `--zips-dir` / `--addons-dir`) frei wählen und werden dauerhaft unter `~/.config/ares35-linux/mod-manager.json` gespeichert (inkl. Umzugsassistent für bestehende Mods/aktive Addons).
- **Backup & Konflikt-Schutz:** Überschreibt eine Mod eine bestehende Originaldatei unter `system/`, wird diese automatisch gesichert und beim Deaktivieren/Entfernen wiederhergestellt. Dateikonflikte zwischen aktiven Mods werden sofort erkannt und angezeigt.
- **Update-Schutz:** Nach Spiel-Updates / Verify prüft `reapply` (bzw. der Button **„Scannen“**), ob aktivierte Mods noch vollständig sind, aktualisiert ggf. gesicherte Originaldateien und stellt aktive Mods wieder her.
- **Erkennung manueller Addons:** Bereits manuell in `system/gui/components/MainUI/Addons/` abgelegte Ordner werden erkannt und können per Klick in den Mod-Manager übernommen werden.

---

## Voraussetzungen

- **Python 3** (für CLI keine weiteren Pakete nötig)
- Für die grafische Oberfläche (`--gui`): **GTK 4** (`python3-gobject` + `gtk4`, auf Bazzite/Fedora/Ubuntu/Arch meist vorinstalliert)

---

## Nutzung

### Grafische Oberfläche (GTK 4)
```bash
python3 ares35-mods.py --dir "$HOME/ARES35-Online" --gui
```
*(Falls du im Hauptpaket arbeitest, geht auch `python3 ares35-linux.py mods --dir "$HOME/ARES35-Online" --gui` oder direkt der **„MODS“**-Button unten links im Launcher-Fenster. Ohne `--dir` liest der Mod-Manager automatisch das zuletzt in der Setup-GUI gewählte Spielverzeichnis aus `~/.config/ares35-linux/setup-gui.json` bzw. sucht nach `ARES35-Online`.)*

### Kommandozeile (CLI)
```bash
# Optional: eigenen Mod-Speicherort, Mod-ZIP-Ordner & Addons-Zielordner (z. B. im Home-Ordner) angeben
python3 ares35-mods.py --dir "$HOME/ARES35-Online" --mods-dir "$HOME/ARES35-Mods" --zips-dir "$HOME/Mods" --addons-dir "$HOME/Documents/Firefall/Addons" --gui

# Alle installierten & manuellen Mods anzeigen
python3 ares35-mods.py --dir "$HOME/ARES35-Online" list

# Eine oder mehrere Mod-ZIPs importieren & direkt aktivieren
python3 ares35-mods.py --dir "$HOME/ARES35-Online" add ~/Downloads/Cartographer.zip ~/Downloads/PrintLink1.0.5.zip

# Nur importieren (ohne direkt zu aktivieren)
python3 ares35-mods.py --dir "$HOME/ARES35-Online" add ~/Downloads/Medic!.zip --no-enable

# Aktivieren / Deaktivieren / Entfernen
python3 ares35-mods.py --dir "$HOME/ARES35-Online" disable cartographer
python3 ares35-mods.py --dir "$HOME/ARES35-Online" enable cartographer
python3 ares35-mods.py --dir "$HOME/ARES35-Online" remove cartographer

# Quick-Guide / README einer Mod anzeigen
python3 ares35-mods.py --dir "$HOME/ARES35-Online" guide cartographer

# Manuell installierte Addons suchen (und optional übernehmen)
python3 ares35-mods.py --dir "$HOME/ARES35-Online" scan
python3 ares35-mods.py --dir "$HOME/ARES35-Online" scan --adopt

# Nach Spiel-Update alle aktiven Mods prüfen & wiederherstellen
python3 ares35-mods.py --dir "$HOME/ARES35-Online" reapply
```

> **Tipp im Spiel:** Nach dem Aktivieren oder Deaktivieren von UI-Addons im laufenden Spiel einfach `/reloadui` im Chat eingeben.
