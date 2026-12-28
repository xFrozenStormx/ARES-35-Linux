# ARES-35 Linux – Community-Status-Report (`v1.5.8`)

**Stand:** 28.12.2026 | **Projekt:** ARES-35 Linux (Firefall Open Beta `v0.7.1688`)

> [!NOTE]
> Kurzübersicht über die aktuell getesteten Linux-Distributionen, die letzten Hotfixes (`v1.5.4`–`v1.5.8` inkl. `main` @ `e39e2ee`) und die nächsten offenen Tests.

---

## 1. Kompatibilitäts-Status nach Distribution

| Distribution / Plattform | Status | Aktueller Stand & Hinweise |
|---|---|---|
| **Ubuntu** | ✅ Funktioniert | Von Community-Membern erfolgreich betrieben; seit **`v1.5.6`** automatische Erkennung von 32-Bit-Multiarch-Vulkan-ICDs (AMD/Intel/NVIDIA). |
| **Debian** | ✅ Funktioniert | Von Community-Membern erfolgreich betrieben; seit **`v1.5.6`** automatische Erkennung von `libvulkan_radeon.so` / `libvulkan_intel.so` unter `/usr/lib/i386-linux-gnu/`. |
| **Bazzite** | ✅ Funktioniert | Von Community-Membern erfolgreich betrieben (u. a. Desktop & Hybrid-GPUs, `Wine-Proton (Kron4ek) Latest` + `DXVK v2.6.2`). |
| **Fedora** | ✅ Funktioniert | Von Community-Membern erfolgreich betrieben. |
| **SteamOS (Steam Deck)** | ✅ Funktioniert | Bestätigt im **Gaming Mode @ `60 FPS`** (DXVK `v2.6.2`). Seit **`v1.5.8`**: `wine-11.23-staging`, 32-Bit-`libXi.so.6` (`XInput2 2.2` / Raw Input für Kamera/Umschauen), `gamescope-explorer`, `[focus-helper]` (`STEAM + X`), erzwungenes `d3d9=n` & `UseTakeFocus="N"` / `GrabFullscreen="N"`. |
| **Pop!_OS** | 🟡 In Arbeit | **Aktueller Fokus** – Tests rund um **Vulkan-Treiber, Hybrid-GPU-Umschaltung und Wayland / COSMIC** (u. a. Skalierung `100 %`, `UseTakeFocus="N"`, Virtual Desktop & `gamescope`). |

---

## 2. Zusammenfassung der letzten Releases & Hotfixes (`v1.5.4` – `v1.5.8` + `main`)

- **`v1.5.8` – Verifizierter Steam-Deck-Gaming-Mode-Fix**
  - **Wahre Ursache für totes Umschauen auf SteamOS:** `/usr/lib32/libXi.so.6` fehlt. `ensure_steamdeck_libxi32()` kopiert 32-Bit-`libXi.so.6*` aus `SteamLinuxRuntime_4` (bzw. `SteamLinuxRuntime*`) nach `~/.local/share/ares35-linux/lib32/` und setzt `LD_LIBRARY_PATH` → `XInput2 2.2 available`, volle Kamerasteuerung (rechtes Trackpad & rechter Stick) @ `60 FPS`.
  - **Gaming Mode (`gamescope-explorer`):** Nutzt `explorer /desktop=ARES35,1280x800` mit `ENABLE_GAMESCOPE_WSI=0` / `DISABLE_GAMESCOPE_WSI=1` und `rd.videoMode "3"`, gepaart mit `_start_steamdeck_focus_helper()` (`xdotool windowfocus` auf das Firefall-Fenster für `STEAM + X`).
  - **Whitescreen-Fix:** Erzwingt gespeichertes `d3d9=n` auch dann, wenn Steam `WINEDLLOVERRIDES` vorab setzt.
  - **Rückkehr zu bewährten Defaults:** Empfohlener Runner wieder **`wine-11.23-staging`**, X11-Driver-Registry wieder **`UseTakeFocus="N"` & `GrabFullscreen="N"`** (automatische Migration von `v1.5.7`-Installationen).
- **`v1.5.7` *(durch `v1.5.8` ersetzt)* – Experimenteller Test (`wine-11.12-staging`, `Y/Y`)**
  - Führte auf dem echten Steam Deck zu fehlender Tastatureingabe bzw. nicht klickbarer UI; seit `v1.5.8` automatisch zurückmigriert.
- **`v1.5.4` – `v1.5.6` – Desktop-GPU-, Shader- & Multiarch-Fixes**
  - **`v1.5.4`:** Eindeutiger `DXVK_FILTER_DEVICE_NAME` für AMD-Laptop-GPUs (`RX 6600M`, `RX 6700S`, `RX 6850M XT`, `RX 7600XT`), `VK_DRIVER_FILES` parallel zu `VK_ICD_FILENAMES`, Auto-Repair für versehentliche `-rc`-Builds auf Steam Deck.
  - **`v1.5.5`:** Pre-Launch-Check & Auto-Repair für native DX9-Shader-DLLs (`d3dcompiler_43`, `d3dx9`) inkl. `WINEDLLOVERRIDES`-Rangfolge.
  - **`v1.5.6`:** Multiarch-32-Bit-Vulkan-ICD-Erkennung (reine Dateinamen wie `libvulkan_radeon.so`) für **AMD, Intel und NVIDIA** unter Debian/Ubuntu.
- **Aktueller `main`-Hotfix (`e39e2ee`, noch ohne neues Tag):**
  - Zweisprachige, nicht-blockierende DE/EN-Warnung bei Zahlen oder Sonderzeichen im Benutzernamen/Login (`ares35-linux.py` CLI `invite`, `ares35-setup-gui.py` GTK 4 / Tkinter / `--web`), da damit derzeit serverseitige Probleme auftreten können.

---

## 3. Nächste Schritte & Community-Feedback

- **Pop!_OS (aktueller Fokus):** Rückmeldungen & Logs zu Vulkan-Erkennung, Hybrid-GPU-Verhalten und Wayland/COSMIC sammeln (Skalierung `100 %`, `UseTakeFocus="N"`, `winecfg` Virtual Desktop, `gamescope`).
- **SteamOS (Steam Deck):** Läuft stabil im Gaming Mode – optionaler Kurztest im Desktop Mode mit `libXi.so.6` sowie Rücktasten-/Steam-Cloud-Persistenz.
- **Release-Planung:** Hotfix `e39e2ee` (Benutzernamen-Warnung) bei Bedarf in ein nächstes Tag (`v1.5.9`) übernehmen.
- **Dokumentation:** Ausführliche Schritt-für-Schritt-Anleitung mit echten GUI-Screenshots & Fehlerbaum siehe [`SETUP-GUIDE-DE.md`](SETUP-GUIDE-DE.md) / `ARES35-Linux-Setup-Guide-DE.pdf`.

> [!TIP]
> **Update auf `v1.5.8`:** In der Setup-GUI auf **„Updates prüfen“** klicken oder im Terminal `python3 ares35-linux.py self-update` ausführen. Spieldateien, Prefix, `ares35-local.json` und Mods bleiben unangetastet.
