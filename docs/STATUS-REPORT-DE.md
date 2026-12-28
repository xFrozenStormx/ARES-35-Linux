# ARES-35 Linux – Community-Status-Report (`v1.5.9`)

**Stand:** 28.12.2026 | **Projekt:** ARES-35 Linux (Firefall Open Beta `v0.7.1688`)

> [!NOTE]
> Kurzübersicht über die aktuell getesteten Linux-Distributionen, die letzten Releases (`v1.5.4`–`v1.5.9`) und die nächsten offenen Tests.

---

## 1. Kompatibilitäts-Status nach Distribution

| Distribution / Plattform | Status | Aktueller Stand & Hinweise |
|---|---|---|
| **Ubuntu** | ✅ Funktioniert | Von Community-Membern erfolgreich betrieben; seit **`v1.5.6`** automatische Erkennung von 32-Bit-Multiarch-Vulkan-ICDs (AMD/Intel/NVIDIA). |
| **Debian** | ✅ Funktioniert | Von Community-Membern erfolgreich betrieben; seit **`v1.5.6`** automatische Erkennung von `libvulkan_radeon.so` / `libvulkan_intel.so` unter `/usr/lib/i386-linux-gnu/`. |
| **Bazzite** | ✅ Funktioniert | Von Community-Membern erfolgreich betrieben (u. a. Desktop & Hybrid-GPUs, `Wine-Proton (Kron4ek) Latest` + `DXVK v2.6.2`). |
| **Fedora** | ✅ Funktioniert | Von Community-Membern erfolgreich betrieben. |
| **SteamOS (Steam Deck)** | ✅ Funktioniert | Bestätigt im **Gaming Mode @ `60 FPS`** (DXVK `v2.6.2`). Seit **`v1.5.8`**: `wine-11.23-staging`, 32-Bit-`libXi.so.6` (`XInput2 2.2` / Raw Input für Kamera/Umschauen), `gamescope-explorer`, `[focus-helper]` (`STEAM + X`), erzwungenes `d3d9=n` & `UseTakeFocus="N"` / `GrabFullscreen="N"`. |
| **Arch Linux (KDE Plasma Wayland)** | 🟡 Im Test | Seit **`v1.5.9`**: automatischer X11-Fokus-Fix (`UseTakeFocus="N"` / `GrabFullscreen="N"`), distro-übergreifender 32-Bit-`libXi.so.6`-Check (`lib32-libxi`) & `install-runner --staging` (`wine-11.23-staging`). |
| **Pop!_OS** | 🟡 In Arbeit | **Aktueller Fokus** – Tests rund um **Vulkan-Treiber, Hybrid-GPU-Umschaltung und Wayland / COSMIC** (u. a. `wine-11.23-staging`, `ARES35_X11_FOCUS_FIX=1`, Skalierung `100 %`, Virtual Desktop & `gamescope`). |

---

## 2. Zusammenfassung der letzten Releases (`v1.5.4` – `v1.5.9`)

- **`v1.5.9` – Arch/KDE-Wayland-Fokus-Fix, `libXi.so.6`-Check, `--staging` & Benutzernamen-Warnung**
  - **Distro-übergreifender `libXi.so.6`-Check (`ensure_libxi32()`):** Prüft auf allen Distributionen auf 32-Bit-`libXi.so.6`; bei Fehlen automatischer Fallback aus `SteamLinuxRuntime*` oder klare Warnung (`sudo pacman -S lib32-libxi` / `apt install libxi6:i386` / `dnf install libXi.i686`).
  - **X11-Driver-Fokus-Fix (`should_apply_x11_focus_fix()`):** Setzt `UseTakeFocus="N"` & `GrabFullscreen="N"` jetzt auch auf **Arch-basierten Systemen unter KDE Plasma Wayland** (bzw. opt-in per `ARES35_X11_FOCUS_FIX=1`).
  - **`install-runner --staging` & Hinweis:** Neuer Schalter installiert Kron4ek `wine-11.23-staging` direkt (ohne Proton-Patches) + Warnung, falls unter Arch/KDE/Wayland noch `Wine-Proton (Kron4ek)` läuft (`Options`-Freeze).
  - **Benutzernamen-Warnung (`e39e2ee`):** Zweisprachige, nicht-blockierende DE/EN-Warnung bei Zahlen oder Sonderzeichen im Benutzernamen/Login (`ares35-linux.py` CLI `invite`, `ares35-setup-gui.py` GTK 4 / Tkinter / `--web`).
- **`v1.5.8` – Verifizierter Steam-Deck-Gaming-Mode-Fix**
  - **Wahre Ursache für totes Umschauen auf SteamOS:** `/usr/lib32/libXi.so.6` fehlte → lokale Kopie aus `SteamLinuxRuntime_4` (`XInput2 2.2 available`, volle Kamerasteuerung @ `60 FPS`).
  - **Gaming Mode (`gamescope-explorer`):** `explorer /desktop=ARES35,1280x800`, `ENABLE_GAMESCOPE_WSI=0` / `DISABLE_GAMESCOPE_WSI=1`, `rd.videoMode "3"`, `[focus-helper]` (`STEAM + X`) & erzwungenes `d3d9=n`.
  - **Rückkehr zu bewährten Defaults:** **`wine-11.23-staging`** & **`UseTakeFocus="N"` / `GrabFullscreen="N"`** (auto-migriert `v1.5.7`).
- **`v1.5.4` – `v1.5.6` – Desktop-GPU-, Shader- & Multiarch-Fixes**
  - **`v1.5.4`:** Eindeutiger `DXVK_FILTER_DEVICE_NAME` für AMD-Laptop-GPUs, `VK_DRIVER_FILES` parallel zu `VK_ICD_FILENAMES`, Auto-Repair für `-rc`-Builds auf Steam Deck.
  - **`v1.5.5`:** Pre-Launch-Check & Auto-Repair für native DX9-Shader-DLLs (`d3dcompiler_43`, `d3dx9`) inkl. `WINEDLLOVERRIDES`-Rangfolge.
  - **`v1.5.6`:** Multiarch-32-Bit-Vulkan-ICD-Erkennung für **AMD, Intel und NVIDIA** unter Debian/Ubuntu.

---

## 3. Nächste Schritte & Community-Feedback

- **Arch Linux (KDE Plasma Wayland):** Live-Test von **`v1.5.9`** (`self-update` → `install-runner --staging` → `wine-11.23-staging` + automatischer X11-Fokus-Fix `N/N` & `lib32-libxi`).
- **Pop!_OS (aktueller Fokus):** Rückmeldungen & Logs zu Vulkan, Hybrid-GPU und Wayland/COSMIC sammeln (inkl. `install-runner --staging` + `ARES35_X11_FOCUS_FIX=1`, Skalierung `100 %`, Virtual Desktop, `gamescope`).
- **SteamOS (Steam Deck):** Läuft stabil im Gaming Mode – optionaler Kurztest im Desktop Mode mit `libXi.so.6` sowie Rücktasten-/Steam-Cloud-Persistenz.
- **Dokumentation:** Ausführliche Schritt-für-Schritt-Anleitung mit echten GUI-Screenshots & Fehlerbaum siehe [`SETUP-GUIDE-DE.md`](SETUP-GUIDE-DE.md) / `ARES35-Linux-Setup-Guide-DE.pdf`.

> [!TIP]
> **Update auf `v1.5.9`:** In der Setup-GUI auf **„Updates prüfen“** klicken oder im Terminal `python3 ares35-linux.py self-update` ausführen. Spieldateien, Prefix, `ares35-local.json` und Mods bleiben unangetastet.
