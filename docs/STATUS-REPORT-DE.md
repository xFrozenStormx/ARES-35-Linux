# ARES-35 Linux – Community-Status-Report (`v1.5.10`)

**Stand:** 28.12.2026 | **Projekt:** ARES-35 Linux (Firefall Open Beta `v0.7.1688`)

> [!NOTE]
> Alle 7 getesteten Linux-Distributionen laufen inzwischen **✅ bestätigt** – inklusive Steam Deck (SteamOS), Arch Linux (KDE Plasma Wayland) und Pop!_OS 26.04 (COSMIC, Multi-Monitor).

---

## 1. Kompatibilitäts-Status nach Distribution

| Distribution / Plattform | Status | Aktueller Stand & Hinweise |
|---|---|---|
| **Ubuntu** | ✅ Funktioniert | Von Community-Membern erfolgreich betrieben; seit **`v1.5.6`** automatische Erkennung von 32-Bit-Multiarch-Vulkan-ICDs (AMD/Intel/NVIDIA). |
| **Debian** | ✅ Funktioniert | Von Community-Membern erfolgreich betrieben; seit **`v1.5.6`** automatische Erkennung von `libvulkan_radeon.so` / `libvulkan_intel.so` unter `/usr/lib/i386-linux-gnu/`. |
| **Bazzite** | ✅ Funktioniert | Von Community-Membern erfolgreich betrieben (u. a. Desktop & Hybrid-GPUs, `Wine-Proton (Kron4ek) Latest` + `DXVK v2.6.2`). |
| **Fedora** | ✅ Funktioniert | Von Community-Membern erfolgreich betrieben. |
| **SteamOS (Steam Deck)** | ✅ Funktioniert | Bestätigt im **Gaming Mode @ `60 FPS`** (DXVK `v2.6.2`). Seit **`v1.5.8`**: `wine-11.23-staging`, 32-Bit-`libXi.so.6` (`XInput2 2.2` / Raw Input für Kamera/Umschauen), `gamescope-explorer`, `[focus-helper]` (`STEAM + X`), erzwungenes `d3d9=n` & `UseTakeFocus="N"` / `GrabFullscreen="N"`. |
| **Arch Linux (KDE Plasma Wayland)** | ✅ Funktioniert | Bestätigt mit **`v1.5.9+`**: automatischer X11-Fokus-Fix (`UseTakeFocus="N"` / `GrabFullscreen="N"`), distro-übergreifender 32-Bit-`libXi.so.6`-Check (`lib32-libxi`) & `install-runner --staging` (`wine-11.23-staging`). |
| **Pop!_OS** | ✅ Funktioniert | Bestätigt auf Pop!_OS 26.04 + COSMIC (3 Monitore, RX 7800 XT + Raphael-iGPU): **`v1.5.10`** behebt `DXVK: No adapters found`, **`gamescope`** löst Klick-/Scroll-Probleme unter Multi-Monitor-COSMIC/XWayland; für 32-Bit-Audio ggf. `libpulse0:i386 libasound2-plugins:i386`. |

---

## 2. Zusammenfassung der letzten Releases (`v1.5.4` – `v1.5.10`)

- **`v1.5.10` – Fix für geteilte AMD-PCI-Namen (`RX 7700 XT / 7800 XT` → `DXVK: No adapters found`)**
  - Bei kombinierten AMD-PCI-Strings wie `Navi 32 [Radeon RX 7700 XT / 7800 XT]` wählte `ares35-configure-hardware.py` bisher blind das erste Modell (`DXVK_FILTER_DEVICE_NAME="RX 7700"`), wodurch eine verbaute RX 7800 XT komplett ausgefiltert wurde.
  - Ab **`v1.5.10`**: Nutzt `vulkaninfo --summary` (falls vorhanden) für den exakten Modellnamen (`RX 7800`) und fällt bei mehreren Modellen per `/` neben einer iGPU sicher auf **`"Radeon RX"`** zurück (kompatibel mit allen RADV-/Mesa-/AMDVLK-Versionen, schließt die iGPU zuverlässig aus).
- **`v1.5.9` – Arch/KDE-Wayland-Fokus-Fix, `libXi.so.6`-Check, `--staging` & Benutzernamen-Warnung**
  - Distro-übergreifendes `ensure_libxi32()` (Fallback aus `SteamLinuxRuntime*` oder Warnung mit `pacman`/`apt`/`dnf`), X11-Fokus-Fix (`UseTakeFocus="N"`/`GrabFullscreen="N"`) auf Arch+KDE Wayland (`ARES35_X11_FOCUS_FIX=1` für Tests überall), `install-runner --staging` (`wine-11.23-staging`) & DE/EN-Benutzernamen-Warnung.
- **`v1.5.8` – Verifizierter Steam-Deck-Gaming-Mode-Fix**
  - 32-Bit-`libXi.so.6` aus `SteamLinuxRuntime_4` (`XInput2 2.2`, Kamera/Umschauen @ `60 FPS`), `gamescope-explorer`, `[focus-helper]` (`STEAM + X`), erzwungenes `d3d9=n` & `wine-11.23-staging` (`N/N`).
- **`v1.5.4` – `v1.5.6` – Desktop-GPU-, Shader- & Multiarch-Fixes**
  - `DXVK_FILTER_DEVICE_NAME` für AMD-Laptop-GPUs & `VK_DRIVER_FILES` (`v1.5.4`), Pre-Launch-Check für native DX9-Shader-DLLs (`v1.5.5`), Multiarch-32-Bit-Vulkan-ICD-Erkennung für AMD/Intel/NVIDIA unter Debian/Ubuntu (`v1.5.6`).

---

## 3. Verifizierte Tipps für Arch & Pop!_OS (COSMIC)

- **Arch Linux (KDE Plasma Wayland):** `self-update` auf **`v1.5.9+`** → `python3 ares35-linux.py install-runner --staging` → mit `wine-11.23-staging` starten (X11-Fokus-Fix `N/N` greift automatisch; ggf. `sudo pacman -S lib32-libxi`).
- **Pop!_OS 26.04 + COSMIC (Multi-Monitor):** `self-update` auf **`v1.5.10+`** → `configure-hardware` neu ausführen → bei Klick-/Scroll-Problemen in **`gamescope`** starten (`gamescope -w 1920 -h 1080 -W 1920 -H 1080 -- python3 ares35-linux.py play --dir <spielordner> --runner ...`). Falls Audio fehlt: `sudo apt install libpulse0:i386 libasound2-plugins:i386`.
- **SteamOS (Steam Deck):** Läuft stabil im Gaming Mode – optionaler Kurztest im Desktop Mode mit `libXi.so.6` sowie Rücktasten-/Steam-Cloud-Persistenz.
- **Dokumentation:** Ausführliche Schritt-für-Schritt-Anleitung mit echten GUI-Screenshots & Fehlerbaum siehe [`SETUP-GUIDE-DE.md`](SETUP-GUIDE-DE.md) / `ARES35-Linux-Setup-Guide-DE.pdf`.

> [!TIP]
> **Update auf `v1.5.10`:** In der Setup-GUI auf **„Updates prüfen“** klicken oder im Terminal `python3 ares35-linux.py self-update` ausführen. Spieldateien, Prefix, `ares35-local.json` und Mods bleiben unangetastet.
