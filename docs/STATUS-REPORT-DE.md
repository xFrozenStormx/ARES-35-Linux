# ARES-35 Linux – Community-Status-Report (`v1.5.15`)

**Stand:** 01.01.2027 | **Projekt:** ARES-35 Linux (Firefall Open Beta `v0.7.1688`)

> [!NOTE]
> Alle 7 getesteten Linux-Distributionen laufen inzwischen **✅ bestätigt** – inklusive Steam Deck (SteamOS), Arch Linux (KDE Plasma Wayland) und Pop!_OS 26.04 (COSMIC, Multi-Monitor).

---

## 1. Kompatibilitäts-Status nach Distribution

| Distribution / Plattform | Status | Aktueller Stand & Hinweise |
|---|---|---|
| **Ubuntu** | ✅ Funktioniert | Von Community-Membern erfolgreich betrieben; seit **`v1.5.6`** automatische Erkennung von 32-Bit-Multiarch-Vulkan-ICDs (AMD/Intel/NVIDIA). |
| **Debian** | ✅ Funktioniert | Von Community-Membern erfolgreich betrieben; seit **`v1.5.6`** automatische Erkennung von `libvulkan_radeon.so` / `libvulkan_intel.so` unter `/usr/lib/i386-linux-gnu/`. |
| **Bazzite** | ✅ Funktioniert | Community-bestätigt (Desktop & Hybrid-GPUs). Seit **`v1.5.15`**: automatischer X11-Fokus-Fix (`UseTakeFocus="N"` / `GrabFullscreen="N"`) & Staging-Hinweis (`wine-11.23-staging`) unter **KDE Plasma Wayland** sowie Warnung vor verschachtelten `drive_c`-Pfaden. |
| **Fedora** | ✅ Funktioniert | Von Community-Membern erfolgreich betrieben. |
| **SteamOS (Steam Deck)** | ✅ Funktioniert | Bestätigt im **Gaming Mode @ `60 FPS`** (DXVK `v2.6.2`). Seit **`v1.5.8`**: `wine-11.23-staging`, 32-Bit-`libXi.so.6` (`XInput2 2.2` / Raw Input für Kamera/Umschauen), `gamescope-explorer`, `[focus-helper]` (`STEAM + X`), erzwungenes `d3d9=n` & `UseTakeFocus="N"` / `GrabFullscreen="N"`. |
| **Arch Linux (KDE Plasma Wayland)** | ✅ Funktioniert | Bestätigt mit **`v1.5.9+`**: automatischer X11-Fokus-Fix (`UseTakeFocus="N"` / `GrabFullscreen="N"`), distro-übergreifender 32-Bit-`libXi.so.6`-Check (`lib32-libxi`) & `install-runner --staging` (`wine-11.23-staging`). |
| **Pop!_OS** | ✅ Funktioniert | Bestätigt auf Pop!_OS 26.04 + COSMIC (3 Monitore, RX 7800 XT + Raphael-iGPU): **`v1.5.11`** aktiviert **`gamescope`**, X11-Fokus-Fix (`N/N`), `wine-11.23-staging`-Empfehlung & 32-Bit-Audio-Check automatisch. |

---

## 2. Zusammenfassung der letzten Releases (`v1.5.4` – `v1.5.15`)

- **`v1.5.15` – Bazzite KDE Wayland Fokus-Fix & Warnung bei verschachteltem `drive_c`-Pfad**
  - `should_apply_x11_focus_fix()` greift jetzt auch automatisch auf **Bazzite + KDE Plasma Wayland** (`UseTakeFocus="N"` / `GrabFullscreen="N"` + Hinweis auf `install-runner --staging` / `wine-11.23-staging` bei Nutzung von `Wine-Proton`).
  - Neue nicht-blockierende Warnung `check_nested_wine_prefix_path()`, wenn der Spielordner versehentlich innerhalb eines anderen Wine-Prefix-`drive_c`-Ordners liegt.

- **`v1.5.14` – Frei wählbarer Addons-Zielordner (z. B. `~/Documents/Firefall/Addons`) & Symlink-Unterstützung**
  - Im GTK-4-Mod-Manager und per CLI (`--addons-dir`) lässt sich jetzt auch der **Addons Folder** frei wählen (z. B. `~/Documents/Firefall/Addons` im Home-Verzeichnis, den Firefall vor `system/gui/components/MainUI/Addons/` lädt) und dauerhaft in `~/.config/ares35-linux/mod-manager.json` speichern (inkl. Umzugs-Dialog für aktive UI-Addons).
  - `_safe_game_target()` sichert UI-Addons gezielt innerhalb des konfigurierten `addons_dir` ab (unterstützt auch Symlinks von `Addons/` nach außen), während Path-Traversal (`..`) und Symlink-Ausbrüche weiterhin blockiert bleiben.
- **`v1.5.13` – Frei wählbarer Mod-Speicherort & Mod-ZIP-Ordner im Mod-Manager**
  - Im GTK-4-Mod-Manager lassen sich **Mods Storage** (Standard `<game_dir>/.ares35-mods`, inkl. Umzugsassistent für bestehende Mods/Backups) und **Mod ZIPs Folder** (Standard `~/Downloads`) frei wählen und dauerhaft in `~/.config/ares35-linux/mod-manager.json` speichern (CLI: `--mods-dir`, `--zips-dir`).
  - Launcher (`ares35-linux.py`) berücksichtigt den benutzerdefinierten Mod-Speicherort bei Update-Schutz (`reapply`) und `MODS`-Zähler; im Standalone-Betrieb nutzt der Mod-Manager den in `setup-gui.json` gespeicherten Spielordner als Fallback.
- **`v1.5.12` – Proaktive `gamescope`- & 32-Bit-Audio-Empfehlung schon im Setup**
  - `check_gamescope_recommendation()` & `check_32bit_audio_libs()` erscheinen jetzt bereits beim Öffnen der Setup-GUI (GTK 4 / Tkinter), bei `configure-hardware` und bei `install` – nicht erst beim Spielstart.
  - `SetupController.default_runner_install_target()` zeigt unter COSMIC Wayland (Pop!_OS) konsistent `wine-11.23-staging` an.
- **`v1.5.11` – Automatische COSMIC-/Pop!_OS-Erkennung, `--gamescope` & 32-Bit-Audio-Check**
  - Auto-Gamescope (`xrandr`-Auflösung; `--gamescope` / `--no-gamescope` / `ARES35_GAMESCOPE_RES`), X11-Fokus-Fix `N/N` unter COSMIC Wayland, `wine-11.23-staging` für Neuinstallationen & 32-Bit-Audio-Check (`libpulse0:i386 libasound2-plugins:i386`).
- **`v1.5.10` – Fix für geteilte AMD-PCI-Namen (`RX 7700 XT / 7800 XT` → `DXVK: No adapters found`)**
  - Nutzt `vulkaninfo --summary` für den exakten Modellnamen (`RX 7800`) und fällt bei mehreren `/`-Modellen neben einer iGPU sicher auf `"Radeon RX"` zurück.
- **`v1.5.9` – Arch/KDE-Wayland-Fokus-Fix, `libXi.so.6`-Check, `--staging` & Benutzernamen-Warnung**
  - Distro-übergreifendes `ensure_libxi32()` (Fallback aus `SteamLinuxRuntime*` oder Warnung mit `pacman`/`apt`/`dnf`), X11-Fokus-Fix (`UseTakeFocus="N"`/`GrabFullscreen="N"`) auf Arch+KDE Wayland (`ARES35_X11_FOCUS_FIX=1` für Tests überall), `install-runner --staging` (`wine-11.23-staging`) & DE/EN-Benutzernamen-Warnung.
- **`v1.5.8` – Verifizierter Steam-Deck-Gaming-Mode-Fix**
  - 32-Bit-`libXi.so.6` aus `SteamLinuxRuntime_4` (`XInput2 2.2`, Kamera/Umschauen @ `60 FPS`), `gamescope-explorer`, `[focus-helper]` (`STEAM + X`), erzwungenes `d3d9=n` & `wine-11.23-staging` (`N/N`).
- **`v1.5.4` – `v1.5.6` – Desktop-GPU-, Shader- & Multiarch-Fixes**
  - `DXVK_FILTER_DEVICE_NAME` für AMD-Laptop-GPUs & `VK_DRIVER_FILES` (`v1.5.4`), Pre-Launch-Check für native DX9-Shader-DLLs (`v1.5.5`), Multiarch-32-Bit-Vulkan-ICD-Erkennung für AMD/Intel/NVIDIA unter Debian/Ubuntu (`v1.5.6`).

---

## 3. Verifizierte Tipps für Arch & Pop!_OS (COSMIC)

- **Arch Linux (KDE Plasma Wayland):** `self-update` auf **`v1.5.9+`** → `python3 ares35-linux.py install-runner --staging` → mit `wine-11.23-staging` starten (X11-Fokus-Fix `N/N` greift automatisch; ggf. `sudo pacman -S lib32-libxi`).
- **Pop!_OS 26.04 + COSMIC (Multi-Monitor):** Mit **`v1.5.11`** einfach `self-update` → `configure-hardware` → normal starten (Gamescope, Fokus-Fix `N/N`, Runner & Audio-Check laufen automatisch; abschaltbar per `--no-gamescope`).
- **SteamOS (Steam Deck):** Läuft stabil im Gaming Mode – optionaler Kurztest im Desktop Mode mit `libXi.so.6` sowie Rücktasten-/Steam-Cloud-Persistenz.
- **Dokumentation:** Ausführliche Schritt-für-Schritt-Anleitung mit echten GUI-Screenshots & Fehlerbaum siehe [`SETUP-GUIDE-DE.md`](SETUP-GUIDE-DE.md) / `ARES35-Linux-Setup-Guide-DE.pdf`.

> [!TIP]
> **Update auf `v1.5.15`:** In der Setup-GUI auf **„Updates prüfen“** klicken oder im Terminal `python3 ares35-linux.py self-update` ausführen. Spieldateien, Prefix, `ares35-local.json` und Mods bleiben unangetastet.
