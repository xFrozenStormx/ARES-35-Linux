#!/usr/bin/env python3
"""
DE: ARES-35 (Firefall) Linux – Hardware-Erkennung & automatische ares35-local.json-Konfiguration.
    Erkennt GPUs (Single & Hybrid: NVIDIA, AMD, Intel), 32-Bit-Vulkan-ICDs,
    DXVK-Status im Wine-Prefix sowie Runner/Launcher/Prefix und schreibt eine
    saubere, auf die Hardware abgestimmte <dir>/ares35-local.json (ohne
    bestehende Einstellungen wie 'last_login' zu überschreiben).

EN: ARES-35 (Firefall) Linux - Hardware detection & automatic ares35-local.json configuration.
    Detects GPUs (single & hybrid: NVIDIA, AMD, Intel), 32-bit Vulkan ICDs,
    DXVK status in the Wine prefix, and runner/launcher/prefix paths, then writes a
    clean hardware-tailored <dir>/ares35-local.json (without overwriting existing
    settings such as 'last_login').
"""

from __future__ import annotations

import argparse
import importlib.util
import json
import os
import pathlib
import re
import shutil
import subprocess
import sys
from dataclasses import dataclass
from typing import Dict, List, Optional, Tuple


VENDOR_MAP = {
    "0x10de": "nvidia",
    "0x1002": "amd",
    "0x8086": "intel",
}

# DE: Vom Hardware-Konfigurator verwaltete Umgebungsvariablen (beim GPU-/Modus-Wechsel bereinigt; eigene Keys bleiben erhalten).
# EN: Environment keys managed by this hardware configurator (stale keys cleaned on GPU/mode switch; user keys preserved).
MANAGED_ENV_KEYS = {
    "WINEARCH",
    "WINEDLLOVERRIDES",
    "DXVK_CONFIG_FILE",
    "LC_ALL",
    "DXVK_FILTER_DEVICE_NAME",
    "VK_ICD_FILENAMES",
    "VK_DRIVER_FILES",
    "__NV_PRIME_RENDER_OFFLOAD",
    "__GLX_VENDOR_LIBRARY_NAME",
    "DRI_PRIME",
}

ICD_SEARCH_DIRS = [
    pathlib.Path("/usr/share/vulkan/icd.d"),
    pathlib.Path("/etc/vulkan/icd.d"),
    pathlib.Path("/usr/local/share/vulkan/icd.d"),
    pathlib.Path("/run/opengl-driver-32/share/vulkan/icd.d"),
]


@dataclass
class GPUInfo:
    card: str
    vendor: str  # "nvidia", "amd", "intel", "unknown"
    vendor_id: str
    device_id: str
    pci_slot: str
    name: str
    boot_vga: bool
    is_igpu: bool = False


@dataclass
class VulkanICD:
    path: pathlib.Path
    vendor: str  # "nvidia", "amd", "intel", "software", "other"
    library_path: str
    api_version: str
    is_32bit: bool
    library_exists: bool


def _read_text_safe(path: pathlib.Path) -> str:
    try:
        return path.read_text(encoding="utf-8", errors="ignore").strip()
    except OSError:
        return ""


def _get_lspci_gpu_names() -> Dict[str, str]:
    """
    DE: Gibt ein Mapping PCI-Slot (z. B. '01:00.0') -> lesbarer GPU-Name zurück.
    EN: Return mapping of PCI slot (e.g. '01:00.0') -> human-readable GPU name.
    """
    result: Dict[str, str] = {}
    lspci_bin = shutil.which("lspci")
    if not lspci_bin:
        return result
    try:
        proc = subprocess.run(
            [lspci_bin, "-nn"],
            capture_output=True,
            text=True,
            timeout=5,
        )
        if proc.returncode != 0:
            return result
        for line in proc.stdout.splitlines():
            m = re.match(r"^([0-9a-fA-F:.]+)\s+([^:]+):\s+(.*)$", line.strip())
            if not m:
                continue
            slot, cls, desc = m.group(1), m.group(2), m.group(3)
            if any(k in cls.lower() for k in ("vga", "3d", "display")):
                # Normalize slot without domain prefix (e.g. 0000:01:00.0 -> 01:00.0)
                short_slot = slot.split(":", 1)[1] if slot.count(":") == 2 else slot
                result[short_slot.lower()] = desc.strip()
                result[slot.lower()] = desc.strip()
    except Exception:
        pass
    return result


def detect_gpus() -> List[GPUInfo]:
    """
    DE: Erkennt GPUs über /sys/class/drm/card* und ergänzt lesbare Namen per lspci.
    EN: Detect GPUs via /sys/class/drm/card* enriched with lspci names.
    """
    drm_root = pathlib.Path("/sys/class/drm")
    lspci_names = _get_lspci_gpu_names()
    gpus: List[GPUInfo] = []

    if not drm_root.is_dir():
        return gpus

    cards = sorted(
        [p for p in drm_root.iterdir() if re.fullmatch(r"card\d+", p.name)],
        key=lambda p: int(p.name[4:]),
    )
    for card_dir in cards:
        dev_dir = card_dir / "device"
        if not dev_dir.is_dir():
            continue
        vendor_id = _read_text_safe(dev_dir / "vendor").lower()
        device_id = _read_text_safe(dev_dir / "device").lower()
        if not vendor_id:
            continue
        vendor = VENDOR_MAP.get(vendor_id, "unknown")
        boot_vga = _read_text_safe(dev_dir / "boot_vga") == "1"

        try:
            pci_full = dev_dir.resolve().name.lower()
        except OSError:
            pci_full = ""
        pci_short = pci_full.split(":", 1)[1] if pci_full.count(":") == 2 else pci_full
        name = lspci_names.get(pci_short) or lspci_names.get(pci_full) or f"{vendor.upper()} ({vendor_id}:{device_id})"

        gpus.append(
            GPUInfo(
                card=card_dir.name,
                vendor=vendor,
                vendor_id=vendor_id,
                device_id=device_id,
                pci_slot=pci_short or pci_full,
                name=name,
                boot_vga=boot_vga,
                is_igpu=_classify_is_igpu(vendor, name),
            )
        )
    return gpus


def _classify_is_igpu(vendor: str, name: str) -> bool:
    """
    DE: Erkennt anhand des GPU-Namens, ob es sich um eine integrierte GPU (iGPU) handelt
        (wichtig für Desktop-PCs mit Ryzen-iGPU wie 'Raphael [Radeon 610M]' + RX-dGPU).
    EN: Classify whether a GPU is an integrated GPU (iGPU) based on its PCI name
        (important for desktops with a Ryzen iGPU such as 'Raphael [Radeon 610M]' + RX dGPU).
    """
    low = name.lower()
    if vendor == "nvidia":
        return False
    if vendor == "amd":
        # Discrete AMD indicators (e.g. Navi, Radeon RX, Polaris, Vega 56/64)
        # DE: Auch Laptop-Suffixe wie RX 6600M / RX 6700S / RX 7600XT erkennen.
        # EN: Also recognize laptop suffixes like RX 6600M / RX 6700S / RX 7600XT.
        if re.search(r"\b(navi|radeon\s+rx|rx\s+\d{3,4}[a-z]{0,3}|polaris|ellesmere|baffin|vega\s+(56|64)|radeon\s+vii|radeon\s+pro)\b", low):
            return False
        # Integrated AMD APU/Ryzen iGPU indicators
        if re.search(r"\b(raphael|phoenix|rembrandt|cezanne|renoir|picasso|raven|van\s+gogh|hawk\s+point|strix|granite\s+ridge|mendocino|610m|660m|680m|740m|760m|780m|880m|890m|vega\s+[3678]|vega\s+1[01]|radeon\s+graphics)\b", low):
            return True
        return False
    if vendor == "intel":
        # Discrete Intel Arc A/B series vs integrated UHD/HD/Iris/Xe
        if re.search(r"\b(arc\s+[ab]\d|dg[12])\b", low):
            return False
        return True
    return False


def _detect_amd_vulkan_device_names() -> List[str]:
    """
    DE: Liest echte AMD-Vulkan-Gerätenamen aus `vulkaninfo --summary` (falls vorhanden),
        damit z. B. bei 'RX 7700 XT / 7800 XT' das tatsächlich verbaute Modell gewählt wird.
    EN: Reads real AMD Vulkan deviceNames from `vulkaninfo --summary` (if available) so
        multi-model PCI strings like 'RX 7700 XT / 7800 XT' resolve to the installed GPU.
    """
    vinfo = shutil.which("vulkaninfo")
    if not vinfo:
        return []
    try:
        proc = subprocess.run([vinfo, "--summary"], capture_output=True, text=True, timeout=4)
        if proc.returncode != 0:
            return []
    except Exception:
        return []
    names: List[str] = []
    for line in proc.stdout.splitlines():
        m = re.search(r"deviceName\s*=\s*(.+)", line)
        if not m:
            continue
        dev = m.group(1).strip()
        low = dev.lower()
        if ("amd" in low or "radeon" in low) and "llvmpipe" not in low and "lavapipe" not in low:
            names.append(dev)
    return names


def _extract_dxvk_filter_name(
    target_gpu: GPUInfo,
    all_gpus: List[GPUInfo],
    vulkan_names: Optional[List[str]] = None,
) -> Optional[str]:
    """
    DE: Bestimmt einen eindeutigen DXVK_FILTER_DEVICE_NAME-Substring, wenn mehrere GPUs vorhanden sind.
        Vermeidet Fehlmatches bei geteilten PCI-Namen wie 'Navi 32 [Radeon RX 7700 XT / 7800 XT]':
        1) Bei vorhandenem `vulkaninfo` exaktes RX-Modell verwenden (z. B. 'RX 7800').
        2) Bei eindeutiger RX-Nummer (z. B. 'RX 6600M' oder 'RX 7900 XT/7900 XTX') diese wählen.
        3) Bei mehreren Modellen per '/' + iGPU als zweiter GPU: 'Radeon RX' (passt auf alle
           RADV-/Mesa-/AMDVLK-Versionen, schließt die iGPU sicher aus).
    EN: Pick a specific DXVK_FILTER_DEVICE_NAME substring when multiple GPUs are present.
        Avoids false mismatches on shared PCI names like 'Navi 32 [Radeon RX 7700 XT / 7800 XT]':
        1) If `vulkaninfo` is available, pick the exact installed RX model (e.g. 'RX 7800').
        2) If all RX tokens share a single model number (e.g. 'RX 6600M' or 'RX 7900 XT/7900 XTX'), use it.
        3) If multiple slash-separated models exist alongside an iGPU: use 'Radeon RX' (works across
           all RADV/Mesa/AMDVLK versions while reliably excluding the iGPU).
    """
    same_vendor = [g for g in all_gpus if g.vendor == target_gpu.vendor]
    if target_gpu.vendor == "nvidia":
        return "NVIDIA"
    if target_gpu.vendor == "amd":
        if len(same_vendor) >= 2:
            # DE: Zuerst echte Vulkan-Gerätenamen prüfen (falls vulkaninfo vorhanden oder im Test übergeben).
            # EN: Prefer real Vulkan device names first (when vulkaninfo exists or injected by tests).
            vk_list = _detect_amd_vulkan_device_names() if vulkan_names is None else vulkan_names
            if vk_list:
                # Filter out obvious iGPU names (Radeon Graphics / 610M / 680M / 780M / RAPHAEL etc.)
                vk_discrete = [
                    d for d in vk_list
                    if re.search(r"\bRX\s+\d{3,4}[MS]?\b", d, re.IGNORECASE)
                ]
                if len(vk_discrete) == 1:
                    mv = re.search(r"\bRX\s+(\d{3,4}[MS]?)(?![0-9])", vk_discrete[0], re.IGNORECASE)
                    if mv:
                        return f"RX {mv.group(1).upper()}"

            # DE: Alle RX-Modellnummern im PCI-Namen einsammeln (auch hinter '/' ohne wiederholtes 'RX').
            # EN: Collect all RX model numbers in the PCI string (including slash-separated variants without repeated 'RX').
            distinct_models: List[str] = []
            bracket_m = re.search(r"\[([^\]]*Radeon\s+RX[^\]]*)\]", target_gpu.name, re.IGNORECASE)
            if bracket_m:
                for tok in re.findall(r"(?<![A-Za-z0-9])(\d{3,4}[MS]?)(?![0-9])", bracket_m.group(1), re.IGNORECASE):
                    up = tok.upper()
                    if up not in distinct_models:
                        distinct_models.append(up)
            else:
                for tok in re.findall(r"\bRX\s+(\d{3,4}[MS]?)(?![0-9])", target_gpu.name, re.IGNORECASE):
                    up = tok.upper()
                    if up not in distinct_models:
                        distinct_models.append(up)

            if len(distinct_models) == 1:
                return f"RX {distinct_models[0]}"
            if len(distinct_models) >= 2:
                other_gpus = [g for g in same_vendor if g is not target_gpu]
                if other_gpus and all(g.is_igpu for g in other_gpus):
                    return "Radeon RX"
                m_navi = re.search(r"\bNavi\s+(\d+)\b", target_gpu.name, re.IGNORECASE)
                if m_navi:
                    return f"NAVI{m_navi.group(1)}"
                return "Radeon RX"

            m2 = re.search(r"\bNavi\s+(\d+)\b", target_gpu.name, re.IGNORECASE)
            if m2:
                return f"NAVI{m2.group(1)}"
        return "AMD"
    if target_gpu.vendor == "intel":
        return "Intel"
    return None


def _ldconfig_has_32bit(lib_name: str) -> bool:
    """
    DE: Prüft per ldconfig -p, ob eine 32-Bit-Shared-Library installiert ist.
    EN: Check whether a bare shared library name has a 32-bit entry in ldconfig -p.
    """
    ldconfig_bin = shutil.which("ldconfig") or "/sbin/ldconfig"
    if not pathlib.Path(ldconfig_bin).exists():
        return False
    try:
        proc = subprocess.run([ldconfig_bin, "-p"], capture_output=True, text=True, timeout=5)
        if proc.returncode != 0:
            return False
        for line in proc.stdout.splitlines():
            if lib_name in line and "(libc6)" in line and "x86-64" not in line:
                return True
    except Exception:
        pass
    return False


def _has_32bit_bare_library(lib_name: str) -> bool:
    """
    DE: Prüft für einen reinen Dateinamen (ohne Pfad), ob eine 32-Bit-Version per
        ldconfig -p oder in üblichen Multiarch-Ordnern (Debian/Ubuntu/Arch) existiert.
    EN: Check whether a bare library filename has a 32-bit version available via
        ldconfig -p or standard multiarch directories (Debian/Ubuntu/Arch).
    """
    if _ldconfig_has_32bit(lib_name):
        return True
    for lib_dir in (
        pathlib.Path("/usr/lib/i386-linux-gnu"),
        pathlib.Path("/lib/i386-linux-gnu"),
        pathlib.Path("/usr/lib32"),
        pathlib.Path("/lib32"),
    ):
        if (lib_dir / lib_name).is_file():
            return True
    return False


def _classify_icd_vendor(filename: str, lib_path: str) -> str:
    low = (filename + " " + lib_path).lower()
    if "nvidia" in low:
        return "nvidia"
    if "radeon" in low or "amd" in low:
        return "amd"
    if "intel" in low:
        return "intel"
    if "lvp" in low or "lavapipe" in low or "swiftshader" in low:
        return "software"
    return "other"


def detect_vulkan_icds() -> List[VulkanICD]:
    """
    DE: Durchsucht Standard-Vulkan-ICD-Ordner und identifiziert 32-Bit-Treiber.
    EN: Scan standard Vulkan ICD directories and identify 32-bit drivers.
    """
    icds: List[VulkanICD] = []
    seen: set[pathlib.Path] = set()

    for d in ICD_SEARCH_DIRS:
        if not d.is_dir():
            continue
        for jf in sorted(d.glob("*.json")):
            resolved = jf.resolve()
            if resolved in seen:
                continue
            seen.add(resolved)
            try:
                data = json.loads(jf.read_text(encoding="utf-8"))
            except Exception:
                continue
            icd_obj = data.get("ICD") if isinstance(data, dict) else None
            if not isinstance(icd_obj, dict):
                continue

            lib_path = str(icd_obj.get("library_path", "") or "")
            api_ver = str(icd_obj.get("api_version", "") or "")
            lib_arch = str(icd_obj.get("library_arch", "") or "")
            fname = jf.name.lower()

            # Determine if this ICD targets 32-bit (i686)
            is_64 = "x86_64" in fname or "64" in lib_arch or "/lib64/" in lib_path or "x86_64-linux-gnu" in lib_path
            is_32 = (
                "i686" in fname
                or "i386" in fname
                or lib_arch == "32"
                or "/lib32/" in lib_path
                or "i386-linux-gnu" in lib_path
                or (not is_64 and lib_path.startswith("/usr/lib/"))
            )
            # DE: Debian/Ubuntu/Arch liefern oft eine einzige ICD-JSON mit reinem Dateinamen
            #     (z. B. radeon_icd.json -> libvulkan_radeon.so, intel_icd.json, nvidia_icd.json).
            #     Prüfen, ob eine 32-Bit-Variante vorhanden ist (nicht nur für NVIDIA).
            # EN: Debian/Ubuntu/Arch often ship a single ICD JSON with a bare library filename
            #     (e.g. radeon_icd.json -> libvulkan_radeon.so, intel_icd.json, nvidia_icd.json).
            #     Check whether a 32-bit copy exists (not only for NVIDIA).
            vendor = _classify_icd_vendor(fname, lib_path)
            bare_lib_32 = False
            if not is_32 and not is_64 and vendor in ("nvidia", "amd", "intel") and lib_path and "/" not in lib_path:
                bare_lib_32 = _has_32bit_bare_library(lib_path)
                if bare_lib_32:
                    is_32 = True

            # Verify library presence on disk
            if not lib_path:
                lib_exists = False
            elif "/" in lib_path:
                lib_exists = pathlib.Path(lib_path).exists()
            else:
                lib_exists = bare_lib_32 if bare_lib_32 else (_has_32bit_bare_library(lib_path) if is_32 else True)

            icds.append(
                VulkanICD(
                    path=jf,
                    vendor=vendor,
                    library_path=lib_path,
                    api_version=api_ver,
                    is_32bit=is_32,
                    library_exists=lib_exists,
                )
            )
    return icds


def _parse_api_version(ver: str) -> Tuple[int, int]:
    m = re.match(r"^(\d+)\.(\d+)", ver.strip())
    if not m:
        return (0, 0)
    return (int(m.group(1)), int(m.group(2)))


def select_target_gpu(gpus: List[GPUInfo], forced_gpu: str = "auto") -> Tuple[Optional[GPUInfo], bool]:
    """
    DE: Wählt die beste GPU für ARES-35 und erkennt Hybrid-/Multi-GPU-Systeme.
        Priorität im 'auto'-Modus: NVIDIA dGPU > AMD dGPU > AMD iGPU > Intel GPU.
    EN: Choose the best GPU for ARES-35 and report whether this is a hybrid (multi-GPU) system.
        Preference in 'auto' mode: NVIDIA dGPU > AMD dGPU > AMD iGPU > Intel GPU.
    """
    known = [g for g in gpus if g.vendor in ("nvidia", "amd", "intel")]
    is_hybrid = len(known) >= 2

    if not known:
        return None, False

    if forced_gpu != "auto":
        matching = [g for g in known if g.vendor == forced_gpu]
        if matching:
            # Prefer discrete GPU (not is_igpu) if multiple of the same vendor exist
            discrete = [g for g in matching if not g.is_igpu]
            return (discrete[0] if discrete else matching[0]), is_hybrid

    # Auto-selection: prefer discrete GPUs (not is_igpu) over iGPUs (NVIDIA/AMD dGPU first)
    for pred in (
        lambda g: g.vendor == "nvidia" and not g.is_igpu,
        lambda g: g.vendor == "amd" and not g.is_igpu,
        lambda g: g.vendor == "intel" and not g.is_igpu,
        lambda g: g.vendor == "nvidia",
        lambda g: g.vendor == "amd",
        lambda g: g.vendor == "intel",
    ):
        for g in known:
            if pred(g):
                return g, is_hybrid

    return known[0], is_hybrid


def select_32bit_icd(icds: List[VulkanICD], target_gpu: Optional[GPUInfo]) -> Optional[VulkanICD]:
    """
    DE: Sucht die passende 32-Bit-Vulkan-ICD-JSON für die Ziel-GPU (bevorzugt RADV vor AMDVLK bei AMD).
    EN: Find the best matching 32-bit Vulkan ICD JSON for the target GPU (prefers RADV over AMDVLK on AMD).
    """
    if target_gpu is None:
        return None
    candidates = [i for i in icds if i.is_32bit and i.vendor == target_gpu.vendor and i.library_exists]
    if not candidates:
        return None

    if target_gpu.vendor == "amd":
        # Prefer Mesa RADV (radeon_icd) over AMDVLK (amd_icd) for better DXVK compatibility
        for c in candidates:
            if "radeon" in c.path.name.lower() and "i686" in c.path.name.lower():
                return c
        for c in candidates:
            if "radeon" in c.path.name.lower():
                return c

    if target_gpu.vendor == "intel":
        # Prefer modern ANV (intel_icd) over Haswell/Gen7-8 legacy (intel_hasvk) unless GPU is older Gen7/8
        low_name = target_gpu.name.lower()
        legacy_intel = any(k in low_name for k in ("haswell", "broadwell", "ivybridge", "hd graphics 4", "hd graphics 5"))
        if legacy_intel:
            for c in candidates:
                if "hasvk" in c.path.name.lower():
                    return c
        for c in candidates:
            if "hasvk" not in c.path.name.lower():
                return c

    # Prefer explicit i686 filename over generic filename
    for c in candidates:
        if "i686" in c.path.name.lower():
            return c
    return candidates[0]


def _load_launcher_module() -> Optional[object]:
    """
    DE: Importiert optional ares35-linux.py aus demselben Ordner für Runner-/Launcher-Erkennung.
    EN: Import sibling ares35-linux.py if present to reuse runner/launcher detection.
    """
    sibling = pathlib.Path(__file__).resolve().parent / "ares35-linux.py"
    if not sibling.is_file():
        return None
    try:
        spec = importlib.util.spec_from_file_location("ares35_linux", str(sibling))
        if spec is None or spec.loader is None:
            return None
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        return mod
    except Exception:
        return None


def _detect_dxvk_in_prefix(prefix_dir: pathlib.Path) -> bool:
    dxvk_dll = prefix_dir / "drive_c" / "windows" / "system32" / "d3d9.dll"
    try:
        return dxvk_dll.is_file() and dxvk_dll.stat().st_size > 1_000_000
    except OSError:
        return False


def build_hardware_env(
    install_dir: pathlib.Path,
    target_gpu: Optional[GPUInfo],
    is_hybrid: bool,
    icd: Optional[VulkanICD],
    mode: str,  # "dxvk" or "wined3d"
    all_gpus: Optional[List[GPUInfo]] = None,
) -> Tuple[Dict[str, str], List[str]]:
    """
    DE: Erzeugt die empfohlenen Umgebungsvariablen für ares35-local.json und gibt (env, Hinweise) zurück.
    EN: Build the recommended environment variables for ares35-local.json and return (env, notes).
    """
    env: Dict[str, str] = {
        "WINEARCH": "win32",
        "LC_ALL": "C",
    }
    notes: List[str] = []
    gpu_list = all_gpus if all_gpus is not None else ([target_gpu] if target_gpu is not None else [])

    if mode == "dxvk":
        if target_gpu and target_gpu.vendor == "nvidia":
            env["WINEDLLOVERRIDES"] = "d3d9=n;nvapi,nvapi64=d"
        else:
            env["WINEDLLOVERRIDES"] = "d3d9=n"
        env["DXVK_CONFIG_FILE"] = str(install_dir / "dxvk.conf")

        if icd is not None:
            # DE: Sowohl das moderne VK_DRIVER_FILES als auch das ältere VK_ICD_FILENAMES setzen.
            # EN: Set both the modern VK_DRIVER_FILES and the legacy VK_ICD_FILENAMES alias.
            env["VK_DRIVER_FILES"] = str(icd.path)
            env["VK_ICD_FILENAMES"] = str(icd.path)
            api_tuple = _parse_api_version(icd.api_version)
            if api_tuple != (0, 0) and api_tuple < (1, 3):
                notes.append(
                    f"Note: Detected 32-bit Vulkan version is {icd.api_version} (< 1.3). "
                    "DXVK v2.6.2 requires Vulkan 1.3 – on very old GPUs consider DXVK v1.10.3 or --mode wined3d."
                )
        else:
            notes.append(
                "Warning: No 32-bit Vulkan ICD found for the detected GPU! "
                "Please install 32-bit Vulkan drivers (e.g. Fedora/Bazzite: mesa-vulkan-drivers.i686 / "
                "xorg-x11-drv-nvidia-libs.i686; Arch: lib32-vulkan-radeon / lib32-vulkan-intel / lib32-nvidia-utils; "
                "Ubuntu/Debian: mesa-vulkan-drivers:i386) or use --mode wined3d."
            )

        if target_gpu is not None:
            if target_gpu.vendor == "nvidia":
                env["DXVK_FILTER_DEVICE_NAME"] = "NVIDIA"
                if is_hybrid and not target_gpu.boot_vga:
                    env["__NV_PRIME_RENDER_OFFLOAD"] = "1"
                    env["__GLX_VENDOR_LIBRARY_NAME"] = "nvidia"
            elif target_gpu.vendor == "amd":
                if is_hybrid:
                    # Only set DRI_PRIME=1 if the target AMD GPU is NOT already the primary Boot-VGA!
                    if not target_gpu.boot_vga:
                        env["DRI_PRIME"] = "1"
                    filt = _extract_dxvk_filter_name(target_gpu, gpu_list)
                    if filt:
                        env["DXVK_FILTER_DEVICE_NAME"] = filt
            elif target_gpu.vendor == "intel":
                if is_hybrid:
                    env["DXVK_FILTER_DEVICE_NAME"] = "Intel"
    else:
        # WineD3D (OpenGL) fallback mode: explicitly do NOT force native d3d9
        notes.append(
            "WineD3D mode selected (OpenGL instead of DXVK). "
            "DXVK v2.6.2 is recommended for 60 FPS and clean particles/water."
        )
        if target_gpu is not None and is_hybrid and not target_gpu.boot_vga:
            if target_gpu.vendor == "nvidia":
                env["__NV_PRIME_RENDER_OFFLOAD"] = "1"
                env["__GLX_VENDOR_LIBRARY_NAME"] = "nvidia"
            elif target_gpu.vendor == "amd":
                env["DRI_PRIME"] = "1"

    return env, notes


def merge_local_json(
    existing: Dict[str, object],
    launcher_path: Optional[pathlib.Path],
    prefix_dir: pathlib.Path,
    runner_path: Optional[pathlib.Path],
    hw_env: Dict[str, str],
    hud: Optional[bool] = None,
) -> Dict[str, object]:
    """
    DE: Fügt Hardware-Einstellungen in bestehende ares35-local.json ein (erhält last_login & eigene Keys).
    EN: Merge hardware settings into existing ares35-local.json while keeping last_login & custom keys.
    """
    payload: Dict[str, object] = dict(existing)

    if launcher_path is not None:
        payload["launcher"] = str(launcher_path)
    payload["prefix"] = str(prefix_dir)
    if runner_path is not None:
        payload["runner"] = str(runner_path)

    # Preserve any user-defined env keys that are not managed by hardware detection
    merged_env: Dict[str, str] = {}
    old_env = existing.get("env")
    if isinstance(old_env, dict):
        for k, v in old_env.items():
            if isinstance(k, str) and isinstance(v, str) and k not in MANAGED_ENV_KEYS:
                merged_env[k] = v

    merged_env.update(hw_env)

    if hud is True:
        merged_env["DXVK_HUD"] = "devinfo,fps,gpuload"
    elif hud is False:
        merged_env.pop("DXVK_HUD", None)

    payload["env"] = merged_env
    return payload


def _write_json_atomic(path: pathlib.Path, data: Dict[str, object]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")
    os.replace(tmp, path)


def _looks_like_game_dir(path: pathlib.Path) -> bool:
    """
    DE: Prüft, ob ein Ordner wie ein ARES-35-Spielordner aussieht.
    EN: Check whether a directory looks like an ARES-35 game installation folder.
    """
    return (
        (path / "system" / "bin" / "FirefallClient.exe").is_file()
        or (path / ".wine32-prefix").is_dir()
        or (path / "ares35-local.json").is_file()
        or (path / "lan-client.json").is_file()
    )


def _resolve_install_dir(dir_arg: Optional[str]) -> pathlib.Path:
    """
    DE: Löst den Spielordner auf; ohne --dir wird zuerst der aktuelle Ordner geprüft,
        dann ./ARES35-Online und der Skript-Ordner.
    EN: Resolve the game directory; without --dir, checks current working directory first,
        then ./ARES35-Online and the script directory.
    """
    if dir_arg:
        chosen = pathlib.Path(dir_arg).expanduser().resolve()
        if not chosen.exists() and _looks_like_game_dir(chosen.parent):
            print(
                f"Note: '{chosen}' does not exist, but its parent folder '{chosen.parent}' "
                "is an ARES-35 game folder – automatically using the parent folder.",
                file=sys.stderr,
            )
            return chosen.parent
        return chosen

    cwd = pathlib.Path.cwd().resolve()
    script_dir = pathlib.Path(__file__).resolve().parent
    for cand in (
        cwd,
        cwd / "ARES35-Online",
        script_dir,
        script_dir / "ARES35-Online",
        script_dir.parent / "ARES35-Online",
    ):
        if _looks_like_game_dir(cand):
            return cand
    return (cwd / "ARES35-Online").resolve()


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(
        description="Detects Linux hardware (GPU, 32-bit Vulkan, DXVK) and configures ares35-local.json."
    )
    parser.add_argument(
        "--dir",
        default=None,
        help="ARES-35 game folder (default: auto-detect in current folder / ./ARES35-Online)",
    )
    parser.add_argument("--launcher", help="Path to ARES35-Launcher.ps1 (optional)")
    parser.add_argument("--prefix", help="Path to 32-bit Wine prefix (optional)")
    parser.add_argument("--runner", help="Path to Wine runner (optional)")
    parser.add_argument(
        "--mode",
        choices=("auto", "dxvk", "wined3d"),
        default="auto",
        help="Renderer mode: auto (recommended), dxvk, or wined3d",
    )
    parser.add_argument(
        "--gpu",
        choices=("auto", "nvidia", "amd", "intel"),
        default="auto",
        help="Force target GPU on hybrid systems (default: auto)",
    )
    hud_group = parser.add_mutually_exclusive_group()
    hud_group.add_argument("--hud", action="store_true", help="Enable DXVK_HUD (FPS/GPU overlay)")
    hud_group.add_argument("--no-hud", action="store_true", help="Remove DXVK_HUD from configuration")
    parser.add_argument(
        "--no-dxvk-install",
        action="store_true",
        help="Do NOT automatically install DXVK v2.6.2 into the prefix after saving",
    )
    parser.add_argument("--dry-run", action="store_true", help="Show detected config only, write nothing")
    parser.add_argument("-y", "--yes", action="store_true", help="Write ares35-local.json without confirmation")
    args = parser.parse_args(argv)

    install_dir = _resolve_install_dir(args.dir)
    cfg_path = install_dir / "ares35-local.json"

    existing: Dict[str, object] = {}
    if cfg_path.is_file():
        try:
            raw = json.loads(cfg_path.read_text(encoding="utf-8"))
            if isinstance(raw, dict):
                existing = raw
        except Exception as exc:
            print(f"Warning: Existing {cfg_path} could not be parsed ({exc}).", file=sys.stderr)
            if not args.dry_run:
                print("Aborting to protect your file – please fix the JSON syntax first.", file=sys.stderr)
                return 1

    # Detect GPUs & 32-bit Vulkan ICDs
    gpus = detect_gpus()
    icds = detect_vulkan_icds()
    target_gpu, is_hybrid = select_target_gpu(gpus, forced_gpu=args.gpu)
    icd = select_32bit_icd(icds, target_gpu)

    # Resolve launcher, runner, prefix (preserving existing values where available)
    launcher_mod = _load_launcher_module()

    launcher_path: Optional[pathlib.Path] = None
    if args.launcher:
        launcher_path = pathlib.Path(args.launcher).expanduser().resolve()
    elif isinstance(existing.get("launcher"), str) and existing["launcher"]:
        launcher_path = pathlib.Path(str(existing["launcher"]))
    elif launcher_mod is not None and hasattr(launcher_mod, "find_ps1_launcher"):
        try:
            launcher_path = launcher_mod.find_ps1_launcher(None)
        except Exception:
            launcher_path = None

    runner_path: Optional[pathlib.Path] = None
    if args.runner:
        runner_path = pathlib.Path(args.runner).expanduser().resolve()
    elif isinstance(existing.get("runner"), str) and existing["runner"]:
        runner_path = pathlib.Path(str(existing["runner"]))
    elif launcher_mod is not None and hasattr(launcher_mod, "select_runner"):
        try:
            r_path, _r_kind = launcher_mod.select_runner(None)
            runner_path = r_path
        except Exception:
            runner_path = None

    if args.prefix:
        prefix_dir = pathlib.Path(args.prefix).expanduser().resolve()
    elif isinstance(existing.get("prefix"), str) and existing["prefix"]:
        prefix_dir = pathlib.Path(str(existing["prefix"]))
    else:
        prefix_dir = install_dir / ".wine32-prefix"

    dxvk_in_prefix = _detect_dxvk_in_prefix(prefix_dir)
    shim_present = (install_dir / "system" / "bin" / "d3d9.dll").is_file()

    # Determine effective mode
    if args.mode == "auto":
        effective_mode = "dxvk" if (dxvk_in_prefix or icd is not None) else "wined3d"
    else:
        effective_mode = args.mode

    hw_env, notes = build_hardware_env(
        install_dir=install_dir,
        target_gpu=target_gpu,
        is_hybrid=is_hybrid,
        icd=icd,
        mode=effective_mode,
        all_gpus=gpus,
    )

    hud_opt: Optional[bool] = True if args.hud else (False if args.no_hud else None)
    new_cfg = merge_local_json(
        existing=existing,
        launcher_path=launcher_path,
        prefix_dir=prefix_dir,
        runner_path=runner_path,
        hw_env=hw_env,
        hud=hud_opt,
    )

    # Print hardware summary
    print("=== ARES-35 Linux – Hardware Detection ===")
    print(f"Game folder : {install_dir}")
    print(f"Wine prefix : {prefix_dir}")
    if gpus:
        print("Detected GPUs:")
        for g in gpus:
            tag = " [TARGET]" if target_gpu is not None and g.card == target_gpu.card else ""
            role = "iGPU" if g.is_igpu else "dGPU"
            boot = ", Boot-VGA" if g.boot_vga else ""
            print(f"  - {g.card}: {g.name} ({role}{boot}){tag}")
    else:
        print("Detected GPUs: none found via /sys/class/drm")

    print(f"System type : {'Hybrid GPU (Multi-GPU)' if is_hybrid else 'Single GPU'}")
    if icd is not None:
        print(f"Vulkan 32-bit: {icd.path} (API {icd.api_version or '?'})")
    else:
        print("Vulkan 32-bit: not found")
    print(f"DXVK prefix : {'installed (32-bit d3d9.dll found)' if dxvk_in_prefix else 'not yet installed in prefix'}")
    print(f"Selected mode: {effective_mode.upper()}")

    if effective_mode == "dxvk" and not dxvk_in_prefix:
        if args.no_dxvk_install or launcher_mod is None or not hasattr(launcher_mod, "install_dxvk"):
            notes.append(
                "Note: DXVK (32-bit x32/d3d9.dll from DXVK v2.6.2) was not found in the prefix yet.\n"
                f"  Install with: python3 ares35-linux.py install-dxvk --dir \"{install_dir}\""
            )
        else:
            notes.append(
                "Note: DXVK v2.6.2 (32-bit x32/d3d9.dll) will be installed into the prefix automatically after saving."
            )
    if effective_mode == "dxvk" and shim_present:
        notes.append(
            "Note: system/bin/d3d9.dll (local gatefix shim) is still present and will be renamed automatically on DXVK install/launch."
        )

    if notes:
        print("\nNotes:")
        for n in notes:
            print(f"  * {n}")

    print("\nProposed ares35-local.json:")
    print(json.dumps(new_cfg, indent=2))

    if args.dry_run:
        print("\n[--dry-run] No files written.")
        return 0

    if not args.yes:
        ans = input(f"\nSave to {cfg_path}? [Y/n]: ").strip().lower()
        if ans not in ("", "y", "yes", "j", "ja"):
            print("Cancelled.")
            return 0

    _write_json_atomic(cfg_path, new_cfg)
    print(f"Saved -> {cfg_path}")

    # Copy dxvk.conf into install_dir if needed and available next to this script
    if effective_mode == "dxvk":
        target_dxvk_conf = install_dir / "dxvk.conf"
        source_dxvk_conf = pathlib.Path(__file__).resolve().parent / "dxvk.conf"
        if not target_dxvk_conf.is_file() and source_dxvk_conf.is_file():
            shutil.copy2(source_dxvk_conf, target_dxvk_conf)
            print(f"Copied dxvk.conf -> {target_dxvk_conf}")

        # DE: Nach der Hardware-Konfiguration automatisch DXVK v2.6.2 installieren, falls noch nicht im Prefix.
        # EN: Automatically install DXVK v2.6.2 after hardware configuration if not yet present in prefix.
        if (
            not args.no_dxvk_install
            and not dxvk_in_prefix
            and launcher_mod is not None
            and hasattr(launcher_mod, "install_dxvk")
        ):
            try:
                launcher_mod.install_dxvk(install_dir, prefix_dir)
            except Exception as exc:
                print(
                    f"Warning: Automatic DXVK installation failed ({exc}).\n"
                    f"Install manually with: python3 ares35-linux.py install-dxvk --dir \"{install_dir}\"",
                    file=sys.stderr,
                )
        elif dxvk_in_prefix and launcher_mod is not None and hasattr(launcher_mod, "_disable_d3d9_shim_if_dxvk"):
            launcher_mod._disable_d3d9_shim_if_dxvk(install_dir, prefix_dir)

    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except KeyboardInterrupt:
        print("\nCancelled.")
        sys.exit(130)
