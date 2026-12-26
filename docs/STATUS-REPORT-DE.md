# ARES-35 Linux – Community-Status-Report (`v1.5.6`)

**Stand:** 26.12.2026 | **Projekt:** ARES-35 Linux (Firefall Open Beta `v0.7.1688`)

> [!NOTE]
> Kurzübersicht über die aktuell getesteten Linux-Distributionen, die letzten Hotfixes (`v1.5.4`–`v1.5.6`) und die nächsten offenen Tests.

---

## 1. Kompatibilitäts-Status nach Distribution

| Distribution / Plattform | Status | Aktueller Stand & Hinweise |
|---|---|---|
| **Ubuntu** | ✅ Funktioniert | Von Community-Membern erfolgreich betrieben; seit **`v1.5.6`** automatische Erkennung von 32-Bit-Multiarch-Vulkan-ICDs (AMD/Intel/NVIDIA). |
| **Debian** | ✅ Funktioniert | Von Community-Membern erfolgreich betrieben; seit **`v1.5.6`** automatische Erkennung von `libvulkan_radeon.so` / `libvulkan_intel.so` unter `/usr/lib/i386-linux-gnu/`. |
| **Bazzite** | ✅ Funktioniert | Von Community-Membern erfolgreich betrieben (u. a. Desktop & Hybrid-GPUs, `Wine-Proton (Kron4ek) Latest` + `DXVK v2.6.2`). |
| **Fedora** | ✅ Funktioniert | Von Community-Membern erfolgreich betrieben. |
| **SteamOS (Steam Deck)** | 🟡 In Arbeit | Spielstart, Login, Laufen & Feuern funktionieren mit **`v1.5.5+`** (und `ARES35_STEAMDECK_DESKTOP=0` + Borderless). **Noch offen:** Umschauen (Maus/Joystick) & Alt+Tab-Fokusverlust → Test mit `wine-11.12-staging` + `GrabFullscreen="Y"` / `UseTakeFocus="Y"` läuft. |
| **Pop!_OS** | 🟡 In Arbeit | Noch in Prüfung – u. a. mögliche Tests rund um **Vulkan-Treiber, Hybrid-GPU-Umschaltung und Wayland / COSMIC**. |

---

## 2. Zusammenfassung der letzten Hotfixes (`v1.5.4` – `v1.5.6`)

- **`v1.5.4` – Laptop-GPU-Filter, `VK_DRIVER_FILES` & Steam-Deck-Runner-Auto-Repair**
  - AMD-Laptop-GPUs mit Suffix (z. B. `RX 6600M`, `RX 6700S`, `RX 6850M XT`, `RX 7600XT`) erhalten nun einen eindeutigen `DXVK_FILTER_DEVICE_NAME` (verhindert `Failed to initialize redhanded (error=0xd9172371)` durch falsche GPU-Wahl).
  - Setzt zusätzlich zum älteren `VK_ICD_FILENAMES` das moderne `VK_DRIVER_FILES` und lässt gespeicherte GPU-/Vulkan-Werte aus `ares35-local.json` veraltete Shell-Variablen überschreiben.
  - Erkennt und ersetzt auf dem Steam Deck automatisch versehentlich installierte `-rc`-Builds (z. B. `wine-12.0-rc2` im `wine-11.23-staging`-Ordner) per `wine --version` & Metadaten-Check.
- **`v1.5.5` – Pre-Launch-Check für native DX9-Shader-DLLs (`d3dcompiler_43`, `d3dx9`)**
  - Prüft vor dem Spielstart, ob echte native Windows-PE-DLLs (`MZ`-Header) im 32-Bit-Prefix liegen, und installiert fehlende Pakete automatisch über `winetricks`/Protontricks nach (behebt Dumptruck-/OOM-Crashes durch Wines Builtin-`vkd3d-shader`).
  - Korrigiert `WINEDLLOVERRIDES` gezielt (`d3dcompiler_43=n,b`) unter Beachtung von Wines Rangfolge (`WINEDLLOVERRIDES` > `user.reg`).
- **`v1.5.6` – Debian/Ubuntu Multiarch 32-Bit Vulkan-ICDs (AMD & Intel)**
  - Erkennt einzelne ICD-JSON-Dateien mit reinem Dateinamen (`"library_path": "libvulkan_radeon.so"` usw.) nun für **AMD, Intel und NVIDIA** (vorher nur NVIDIA) inkl. Prüfung von `/usr/lib/i386-linux-gnu`, `/lib/i386-linux-gnu`, `/usr/lib32` & `/lib32`.

---

## 3. Nächste Schritte & Community-Feedback

- **SteamOS (Steam Deck):** Live-Test von Kron4ek **`wine-11.12-staging`** (vor dem Wine-11.13-RawInput-Umbau) zusammen mit `GrabFullscreen="Y"` und `UseTakeFocus="Y"` im Desktop Mode & Gaming Mode abschließen. Danach werden die Defaults in `ares35-linux.py` angepasst.
- **Pop!_OS:** Feedback und ggf. Logs zu Vulkan-Erkennung, Hybrid-GPU-Verhalten sowie Wayland/COSMIC einsammeln.
- **Dokumentation:** Ausführliche Schritt-für-Schritt-Anleitung mit echten GUI-Screenshots & Fehlerbaum siehe [`SETUP-GUIDE-DE.md`](SETUP-GUIDE-DE.md) / `ARES35-Linux-Setup-Guide-DE.pdf`.

> [!TIP]
> **Update auf `v1.5.6`:** In der Setup-GUI auf **„Updates prüfen“** klicken oder im Terminal `python3 ares35-linux.py self-update` ausführen. Spieldateien, Prefix, `ares35-local.json` und Mods bleiben unangetastet.
