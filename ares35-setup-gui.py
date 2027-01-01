#!/usr/bin/env python3
"""
DE: ARES-35 Linux – Grafischer Setup- & Verwaltungs-Assistent (GTK 4 mit Tkinter-Fallback).
    Bietet native KDE-Plasma-/GNOME-Datei- und Ordnerdialoge (über XDG-Desktop-Portal
    bzw. kdialog/zenity), Auswahl von Spielordner & ARES35-Launcher.ps1, Login & Invite-Code,
    Runner-Auswahl inkl. automatischer Installation von 'Wine-Proton (Kron4ek) Latest'
    (Lutris-unabhängig), Live-Hardware-Erkennung (GPU / 32-Bit-Vulkan), automatische
    DXVK-v2.6.2-Installation, Desktop-Verknüpfung (.desktop), Live-Fortschritt & Log
    sowie ein erweiterbares Lokalisierungs-System (DE/EN + optionale locales/*.json).

EN: ARES-35 Linux - Graphical Setup & Management Assistant (GTK 4 with Tkinter fallback).
    Provides native KDE Plasma / GNOME file and folder dialogs (via XDG Desktop Portal
    or kdialog/zenity), game directory & ARES35-Launcher.ps1 selection, login & invite
    redemption, Wine runner selection with automatic 'Wine-Proton (Kron4ek) Latest'
    installation (Lutris-independent), live hardware detection (GPU / 32-bit Vulkan),
    automatic DXVK v2.6.2 installation, desktop shortcut (.desktop) creation, live
    progress & log output, and an extensible localization system (DE/EN + locales/*.json).
"""

from __future__ import annotations

import argparse
import html
import importlib.util
import io
import json
import os
import pathlib
import re
import shlex
import shutil
import subprocess
import sys
import threading
import time
from typing import Callable, Dict, List, Optional, Tuple


# ---------------------------------------------------------------------------
# DE: Erweiterbares Lokalisierungs-System (DE/EN eingebaut + locales/*.json)
# EN: Extensible localization system (built-in DE/EN + external locales/*.json)
# ---------------------------------------------------------------------------

BUILTIN_LOCALES: Dict[str, Dict[str, str]] = {
    "de": {
        "_name": "Deutsch",
        "app_title": "ARES-35 Linux – Setup & Verwaltung",
        "app_subtitle": "Installation, 32-Bit-Wine-Runner, Hardware-Erkennung & DXVK v2.6.2",
        "lang_label": "Sprache:",
        "sec_paths": "1. Ordner & Launcher-Paket",
        "game_dir_label": "Spielordner (~12 GB):",
        "launcher_ps1_label": "ARES35-Launcher.ps1:",
        "browse_btn": "Durchsuchen…",
        "path_len_ok": "Pfadlänge OK ({n} Zeichen).",
        "path_len_warn": "Achtung: Pfad ist {n} Zeichen lang (> 45). Firefalls Audio-Loader mag kurze Pfade wie ~/ARES35-Online.",
        "ps1_missing": "Noch nicht ausgewählt – wähle deine persönliche ARES35-Launcher.ps1 vom Host.",
        "sec_account": "2. ARES-35 Account (für Download / Update)",
        "email_label": "E-Mail / Login:",
        "password_label": "Passwort:",
        "password_hint": "Wird niemals gespeichert",
        "invite_expander": "Noch kein Account? Invite-Code direkt einlösen",
        "invite_code_label": "Invite-Code (A35-…):",
        "invite_pw2_label": "Passwort bestätigen:",
        "invite_btn": "Invite-Code einlösen",
        "sec_runner": "3. Wine-Runner (32-Bit-fähig)",
        "runner_label": "Wine-Runner:",
        "runner_auto_opt": "Automatisch: Wine-Proton (Kron4ek) Latest (bei Bedarf herunterladen)",
        "runner_auto_chk": "Empfohlenen Runner 'Wine-Proton (Kron4ek) Latest' automatisch installieren, falls fehlend",
        "runner_install_btn": "Runner jetzt installieren / aktualisieren",
        "runner_refresh_btn": "Neu scannen",
        "runner_target_info": "Installationsziel für automatischen Runner: {path}",
        "sec_hardware": "4. Grafik, Hardware & DXVK v2.6.2",
        "hw_refresh_btn": "Hardware neu prüfen",
        "hw_gpus_label": "Erkannte GPU(s):",
        "hw_vulkan_label": "Vulkan 32-Bit:",
        "hw_dxvk_label": "DXVK im Prefix:",
        "hw_none": "Keine erkannt",
        "hw_dxvk_yes": "Installiert (32-Bit d3d9.dll gefunden)",
        "hw_dxvk_no": "Noch nicht im Prefix installiert",
        "mode_label": "Grafik-Modus:",
        "mode_auto": "Automatisch (DXVK wenn 32-Bit-Vulkan vorhanden)",
        "mode_dxvk": "DXVK (60 FPS, empfohlen)",
        "mode_wined3d": "WineD3D (OpenGL-Fallback)",
        "auto_dxvk_chk": "DXVK v2.6.2 nach Hardware-Konfiguration automatisch installieren & Gatefix-Shim deaktivieren",
        "hud_chk": "DXVK-HUD aktivieren (FPS-, GPU- & Auslastungsanzeige oben links)",
        "sec_shortcuts": "5. Desktop-Verknüpfung & Menü-Eintrag",
        "shortcut_desktop_chk": "Verknüpfung auf dem Desktop (ARES-35.desktop) erstellen",
        "shortcut_menu_chk": "Eintrag im Anwendungsmenü (Spiele) erstellen",
        "btn_install": "Installieren / Aktualisieren",
        "btn_apply_hw": "Hardware & DXVK anwenden",
        "btn_create_shortcut": "Verknüpfung erstellen",
        "btn_mods": "Mod-Manager",
        "btn_play": "ARES-35 starten",
        "log_expander": "Protokoll / Live-Ausgabe",
        "status_ready": "Bereit.",
        "status_running": "Arbeite: {step}…",
        "status_done": "Fertig: {step}",
        "status_error": "Fehler: {err}",
        "err_need_ps1": "Bitte wähle zuerst deine ARES35-Launcher.ps1 aus.",
        "err_need_creds": "Bitte gib E-Mail und Passwort für Download/Update ein.",
        "err_need_invite": "Bitte Invite-Code, E-Mail und zweimal dasselbe Passwort angeben.",
        "err_pw_mismatch": "Die beiden Passwörter stimmen nicht überein.",
        "username_char_warn": "⚠ Hinweis: Dein Benutzername/Login enthält Zahlen oder Sonderzeichen. Damit gibt es derzeit Probleme auf dem Server – bitte möglichst nur Buchstaben (A–Z) verwenden.",
        "step_install_all": "Vollständige Installation / Update",
        "step_hw_only": "Hardware-Konfiguration & DXVK",
        "step_runner": "Runner-Installation (Wine-Proton Kron4ek)",
        "step_invite": "Invite-Code einlösen",
        "step_shortcut": "Desktop-Verknüpfung erstellen",
        "shortcut_created": "Verknüpfung erstellt: {paths}",
        "shortcut_none_selected": "Keine Verknüpfungs-Option ausgewählt.",
        "dialog_choose_dir": "ARES-35 Spielordner auswählen",
        "dialog_choose_ps1": "ARES35-Launcher.ps1 auswählen",
        "update_check_btn": "Updates prüfen",
        "update_checking": "Prüfe auf Skript-Updates…",
        "update_uptodate": "ARES-35 Linux ist aktuell (v{ver}).",
        "update_available_banner": "Update verfügbar: v{latest} (installiert: v{current})",
        "update_now_btn": "Jetzt aktualisieren (1-Klick)",
        "update_restart_btn": "Neu starten",
        "update_done_banner": "Auf v{ver} aktualisiert! Neustart zum Übernehmen klicken.",
        "step_self_update": "1-Klick-Skript-Update (GitHub)",
    },
    "en": {
        "_name": "English",
        "app_title": "ARES-35 Linux – Setup & Management",
        "app_subtitle": "Installation, 32-bit Wine Runner, Hardware Detection & DXVK v2.6.2",
        "lang_label": "Language:",
        "sec_paths": "1. Folder & Launcher Package",
        "game_dir_label": "Game Folder (~12 GB):",
        "launcher_ps1_label": "ARES35-Launcher.ps1:",
        "browse_btn": "Browse…",
        "path_len_ok": "Path length OK ({n} chars).",
        "path_len_warn": "Warning: Path is {n} chars (> 45). Firefall's audio loader prefers short paths like ~/ARES35-Online.",
        "ps1_missing": "Not selected yet – choose your personal ARES35-Launcher.ps1 from the host.",
        "sec_account": "2. ARES-35 Account (for Download / Update)",
        "email_label": "Email / Login:",
        "password_label": "Password:",
        "password_hint": "Never stored on disk",
        "invite_expander": "No account yet? Redeem invite code directly",
        "invite_code_label": "Invite Code (A35-…):",
        "invite_pw2_label": "Confirm Password:",
        "invite_btn": "Redeem Invite Code",
        "sec_runner": "3. Wine Runner (32-bit capable)",
        "runner_label": "Wine Runner:",
        "runner_auto_opt": "Automatic: Wine-Proton (Kron4ek) Latest (download if needed)",
        "runner_auto_chk": "Automatically install recommended 'Wine-Proton (Kron4ek) Latest' if missing",
        "runner_install_btn": "Install / Update Runner Now",
        "runner_refresh_btn": "Rescan",
        "runner_target_info": "Install target for automatic runner: {path}",
        "sec_hardware": "4. Graphics, Hardware & DXVK v2.6.2",
        "hw_refresh_btn": "Re-detect Hardware",
        "hw_gpus_label": "Detected GPU(s):",
        "hw_vulkan_label": "Vulkan 32-bit:",
        "hw_dxvk_label": "DXVK in Prefix:",
        "hw_none": "None detected",
        "hw_dxvk_yes": "Installed (32-bit d3d9.dll found)",
        "hw_dxvk_no": "Not yet installed in prefix",
        "mode_label": "Graphics Mode:",
        "mode_auto": "Automatic (DXVK when 32-bit Vulkan is available)",
        "mode_dxvk": "DXVK (60 FPS, recommended)",
        "mode_wined3d": "WineD3D (OpenGL fallback)",
        "auto_dxvk_chk": "Automatically install DXVK v2.6.2 after hardware config & disable gatefix shim",
        "hud_chk": "Enable DXVK HUD (FPS, GPU & load overlay in top-left corner)",
        "sec_shortcuts": "5. Desktop Shortcut & App Menu",
        "shortcut_desktop_chk": "Create Desktop shortcut (ARES-35.desktop)",
        "shortcut_menu_chk": "Create Application Menu entry (Games)",
        "btn_install": "Install / Update",
        "btn_apply_hw": "Apply Hardware & DXVK",
        "btn_create_shortcut": "Create Shortcut",
        "btn_mods": "Mod Manager",
        "btn_play": "Launch ARES-35",
        "log_expander": "Log / Live Output",
        "status_ready": "Ready.",
        "status_running": "Working: {step}…",
        "status_done": "Done: {step}",
        "status_error": "Error: {err}",
        "err_need_ps1": "Please select your ARES35-Launcher.ps1 first.",
        "err_need_creds": "Please enter email and password for download/update.",
        "err_need_invite": "Please enter invite code, email, and matching passwords.",
        "err_pw_mismatch": "The two passwords do not match.",
        "username_char_warn": "⚠ Warning: Your username/login contains digits or special characters. There are currently issues with this on the server – please use letters only (A–Z) if possible.",
        "step_install_all": "Full Install / Update",
        "step_hw_only": "Hardware Configuration & DXVK",
        "step_runner": "Runner Installation (Wine-Proton Kron4ek)",
        "step_invite": "Redeem Invite Code",
        "step_shortcut": "Create Desktop Shortcut",
        "shortcut_created": "Shortcut created: {paths}",
        "shortcut_none_selected": "No shortcut option selected.",
        "dialog_choose_dir": "Select ARES-35 Game Directory",
        "dialog_choose_ps1": "Select ARES35-Launcher.ps1",
        "update_check_btn": "Check Updates",
        "update_checking": "Checking for script updates…",
        "update_uptodate": "ARES-35 Linux is up to date (v{ver}).",
        "update_available_banner": "Update available: v{latest} (installed: v{current})",
        "update_now_btn": "Update Now (1-Click)",
        "update_restart_btn": "Restart GUI",
        "update_done_banner": "Updated to v{ver}! Click Restart to apply.",
        "step_self_update": "1-Click Script Update (GitHub)",
    },
}


class I18n:
    """
    DE: Verwaltet eingebaute Sprachen (DE/EN) und lädt automatisch weitere
        Übersetzungen aus <skript-ordner>/locales/<code >.json nach.
    EN: Manages built-in languages (DE/EN) and automatically loads additional
        community translations from <script-dir>/locales/<code>.json.
    """

    def __init__(self, initial_lang: Optional[str] = None) -> None:
        self.locales: Dict[str, Dict[str, str]] = {
            code: dict(strings) for code, strings in BUILTIN_LOCALES.items()
        }
        self._load_external_locales()
        self.lang = self._detect_initial_lang(initial_lang)

    def _load_external_locales(self) -> None:
        locales_dir = pathlib.Path(__file__).resolve().parent / "locales"
        if not locales_dir.is_dir():
            return
        for jf in sorted(locales_dir.glob("*.json")):
            code = jf.stem.lower()
            try:
                raw = json.loads(jf.read_text(encoding="utf-8"))
                if not isinstance(raw, dict):
                    continue
                merged = dict(BUILTIN_LOCALES["en"])
                for k, v in raw.items():
                    if isinstance(k, str) and isinstance(v, str):
                        merged[k] = v
                merged.setdefault("_name", code.upper())
                self.locales[code] = merged
            except Exception:
                continue

    def _detect_initial_lang(self, explicit: Optional[str]) -> str:
        if explicit and explicit.lower() in self.locales:
            return explicit.lower()
        for env_key in ("LC_ALL", "LC_MESSAGES", "LANG"):
            val = os.environ.get(env_key, "").strip().lower()
            if val:
                short = val.split(".", 1)[0].split("_", 1)[0]
                if short in self.locales:
                    return short
        return "en"

    def available_languages(self) -> List[Tuple[str, str]]:
        return [(code, data.get("_name", code.upper())) for code, data in self.locales.items()]

    def set_language(self, code: str) -> None:
        if code in self.locales:
            self.lang = code

    def t(self, key: str, **kwargs: object) -> str:
        table = self.locales.get(self.lang) or self.locales["en"]
        text = table.get(key) or self.locales["en"].get(key) or key
        if kwargs:
            try:
                return text.format(**kwargs)
            except Exception:
                return text
        return text


# ---------------------------------------------------------------------------
# DE: Hilfsfunktionen zum Laden der Geschwister-Skripte & Desktop-Verknüpfung
# EN: Helpers for loading sibling scripts & creating .desktop shortcuts
# ---------------------------------------------------------------------------

def _load_sibling_module(filename: str, module_name: str):
    path = pathlib.Path(__file__).resolve().parent / filename
    if not path.is_file():
        raise FileNotFoundError(f"Required file not found: {path}")
    spec = importlib.util.spec_from_file_location(module_name, str(path))
    if spec is None or spec.loader is None:
        raise RuntimeError(f"Modul konnte nicht geladen werden: {path}")
    mod = importlib.util.module_from_spec(spec)
    sys.modules[module_name] = mod
    spec.loader.exec_module(mod)
    return mod


def _get_desktop_dir() -> pathlib.Path:
    """
    DE: Ermittelt den Desktop-Ordner über xdg-user-dir (z. B. ~/Schreibtisch oder ~/Desktop).
    EN: Resolve the user's Desktop folder via xdg-user-dir (e.g. ~/Desktop or ~/Schreibtisch).
    """
    xdg = shutil.which("xdg-user-dir")
    if xdg:
        try:
            proc = subprocess.run([xdg, "DESKTOP"], capture_output=True, text=True, timeout=3)
            if proc.returncode == 0 and proc.stdout.strip():
                p = pathlib.Path(proc.stdout.strip()).expanduser()
                if p.is_dir():
                    return p
        except Exception:
            pass
    home = pathlib.Path.home()
    for cand in (home / "Desktop", home / "Schreibtisch"):
        if cand.is_dir():
            return cand
    return home / "Desktop"


def create_desktop_shortcuts(
    install_dir: pathlib.Path,
    create_desktop: bool = True,
    create_menu: bool = True,
    ps1_path: Optional[pathlib.Path] = None,
) -> List[pathlib.Path]:
    """
    DE: Erstellt .desktop-Verknüpfungen auf dem Desktop und/oder im Anwendungsmenü,
        die direkt den originalen ARES-35 WebView-Launcher ('gui') starten.
    EN: Create .desktop shortcuts on the Desktop and/or in the Application Menu
        that directly launch the original ARES-35 WebView Launcher ('gui').
    """
    launcher_py = (pathlib.Path(__file__).resolve().parent / "ares35-linux.py").resolve()
    exec_parts = [
        "python3",
        shlex.quote(str(launcher_py)),
        "gui",
        "--dir",
        shlex.quote(str(install_dir)),
    ]
    if ps1_path is not None and ps1_path.is_file():
        exec_parts.extend(["--launcher", shlex.quote(str(ps1_path.resolve()))])
    exec_cmd = " ".join(exec_parts)
    entry = "\n".join(
        [
            "#!/usr/bin/env xdg-open",
            "[Desktop Entry]",
            "Type=Application",
            "Name=ARES-35 (Firefall)",
            "Comment=Launch ARES-35 (Firefall) on Linux",
            f"Exec={exec_cmd}",
            f"Path={install_dir}",
            "Icon=applications-games",
            "Terminal=false",
            "Categories=Game;",
            "",
        ]
    )
    created: List[pathlib.Path] = []
    if create_desktop:
        desk = _get_desktop_dir()
        desk.mkdir(parents=True, exist_ok=True)
        target = desk / "ARES-35.desktop"
        target.write_text(entry, encoding="utf-8")
        os.chmod(target, 0o755)
        created.append(target)
    if create_menu:
        apps = pathlib.Path.home() / ".local/share/applications"
        apps.mkdir(parents=True, exist_ok=True)
        target = apps / "ares35-linux.desktop"
        target.write_text(entry, encoding="utf-8")
        os.chmod(target, 0o755)
        created.append(target)
    return created


class _LineCallbackWriter(io.TextIOBase):
    """
    DE: Leitet stdout/stderr zeilenweise (inkl. \\r-Fortschritt) an ein GUI-Log-Callback weiter.
    EN: Forward stdout/stderr line-by-line (including \\r progress) to a GUI log callback.
    """

    def __init__(self, emit: Callable[[str], None]) -> None:
        self._emit = emit
        self._buf = ""

    def write(self, s: str) -> int:
        if not s:
            return 0
        self._buf += s.replace("\r", "\n")
        while "\n" in self._buf:
            line, self._buf = self._buf.split("\n", 1)
            stripped = line.rstrip()
            if stripped:
                self._emit(stripped)
        return len(s)

    def flush(self) -> None:
        if self._buf.strip():
            self._emit(self._buf.strip())
            self._buf = ""


# ---------------------------------------------------------------------------
# DE: Gemeinsamer Controller für Installation, Hardware/DXVK, Runner & Actions
# EN: Shared controller for installation, hardware/DXVK, runner & quick actions
# ---------------------------------------------------------------------------

def username_has_digits_or_special(login_or_name: str) -> bool:
    """
    DE: Prüft, ob ein Benutzername (bzw. bei E-Mail der Teil vor '@') Zahlen oder
        Sonderzeichen enthält (alles außer ASCII-Buchstaben A-Z/a-z).
    EN: Check whether a username (or the local part before '@' for an email) contains
        digits or special characters (anything outside ASCII letters A-Z/a-z).
    """
    raw = str(login_or_name or "").strip()
    if not raw:
        return False
    target = raw.split("@", 1)[0] if "@" in raw else raw
    return bool(target) and re.fullmatch(r"[A-Za-z]+", target) is None


class SetupController:
    def __init__(self) -> None:
        self.launcher_mod = _load_sibling_module("ares35-linux.py", "ares35_linux")
        self.hw_mod = _load_sibling_module("ares35-configure-hardware.py", "ares35_configure_hardware")

    def gui_prefs_path(self) -> pathlib.Path:
        """
        DE: Pfad zur dauerhaften GUI-Konfigurationsdatei (~/.config/ares35-linux/setup-gui.json).
        EN: Path to persistent GUI preferences file (~/.config/ares35-linux/setup-gui.json).
        """
        xdg = os.environ.get("XDG_CONFIG_HOME", "").strip()
        base = pathlib.Path(xdg).expanduser() if xdg else (pathlib.Path.home() / ".config")
        return base / "ares35-linux" / "setup-gui.json"

    def load_gui_prefs(self) -> Dict[str, str]:
        """
        DE: Lädt zuletzt gewählte Pfade (Spielordner, Launcher-.ps1) und Sprache.
        EN: Load previously selected paths (game dir, launcher .ps1) and language.
        """
        p = self.gui_prefs_path()
        try:
            if p.is_file():
                data = json.loads(p.read_text(encoding="utf-8"))
                if isinstance(data, dict):
                    return {str(k): str(v) for k, v in data.items() if isinstance(v, str)}
        except Exception:
            pass
        return {}

    def save_gui_prefs(
        self,
        game_dir: Optional[pathlib.Path] = None,
        launcher_ps1: Optional[pathlib.Path] = None,
        lang: Optional[str] = None,
    ) -> None:
        """
        DE: Speichert Spielordner, Launcher-.ps1-Pfad und Sprache dauerhaft für zukünftige Starts.
        EN: Persist game directory, launcher .ps1 path, and UI language for future launches.
        """
        prefs = self.load_gui_prefs()
        if game_dir is not None:
            prefs["game_dir"] = str(game_dir.expanduser().resolve())
        if launcher_ps1 is not None:
            prefs["launcher_ps1"] = str(launcher_ps1.expanduser().resolve())
        if lang is not None and lang.strip():
            prefs["lang"] = lang.strip()
        p = self.gui_prefs_path()
        try:
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_text(json.dumps(prefs, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        except Exception:
            pass

    def default_game_dir(self, explicit_dir: Optional[str] = None) -> pathlib.Path:
        if explicit_dir:
            return pathlib.Path(explicit_dir).expanduser().resolve()
        saved = self.load_gui_prefs().get("game_dir", "").strip()
        if saved:
            saved_p = pathlib.Path(saved).expanduser()
            if saved_p.exists() or saved_p.parent.exists():
                return saved_p.resolve()
        resolved = self.hw_mod._resolve_install_dir(None)
        if self.hw_mod._looks_like_game_dir(resolved):
            return resolved
        return (pathlib.Path.home() / "ARES35-Online").resolve()

    def load_existing_config(self, install_dir: pathlib.Path) -> Dict[str, object]:
        return self.launcher_mod.load_local_settings(install_dir)

    def detect_initial_ps1(self, install_dir: pathlib.Path, existing_cfg: Dict[str, object]) -> str:
        if isinstance(existing_cfg.get("launcher"), str) and existing_cfg["launcher"]:
            p = pathlib.Path(str(existing_cfg["launcher"]))
            if p.is_file():
                return str(p)
        saved_ps1 = self.load_gui_prefs().get("launcher_ps1", "").strip()
        if saved_ps1:
            sp = pathlib.Path(saved_ps1).expanduser()
            if sp.is_file():
                return str(sp.resolve())
        try:
            found = self.launcher_mod.find_ps1_launcher(None)
            return str(found)
        except Exception:
            return ""

    def list_runners(self) -> List[Tuple[str, pathlib.Path, str]]:
        return self.launcher_mod.detect_runners()

    def default_runner_install_target(self) -> pathlib.Path:
        detect_deck = getattr(self.launcher_mod, "detect_steam_deck", None)
        detect_cosmic = getattr(self.launcher_mod, "detect_cosmic_wayland", None)
        if (callable(detect_deck) and detect_deck()[0]) or (callable(detect_cosmic) and detect_cosmic()[0]):
            deck_dir_fn = getattr(self.launcher_mod, "default_steamdeck_runner_dir", None)
            if callable(deck_dir_fn):
                return deck_dir_fn()
        return self.launcher_mod.default_kron4ek_runner_dir()

    def _platform_recommendations(self) -> List[str]:
        hints: List[str] = []
        gs_fn = getattr(self.launcher_mod, "check_gamescope_recommendation", None)
        if callable(gs_fn):
            gs_msg = gs_fn()
            if gs_msg:
                hints.append(str(gs_msg))
        aud_fn = getattr(self.launcher_mod, "check_32bit_audio_libs", None)
        if callable(aud_fn):
            aud_msg = aud_fn()
            if aud_msg:
                hints.append(str(aud_msg))
        return hints

    def inspect_hardware(self, install_dir: pathlib.Path, prefix_dir: Optional[pathlib.Path] = None) -> Dict[str, object]:
        gpus = self.hw_mod.detect_gpus()
        icds = self.hw_mod.detect_vulkan_icds()
        target_gpu, is_hybrid = self.hw_mod.select_target_gpu(gpus, forced_gpu="auto")
        icd = self.hw_mod.select_32bit_icd(icds, target_gpu)
        p_dir = prefix_dir or (install_dir / ".wine32-prefix")
        dxvk_present = self.hw_mod._detect_dxvk_in_prefix(p_dir)
        return {
            "gpus": gpus,
            "target_gpu": target_gpu,
            "is_hybrid": is_hybrid,
            "icd": icd,
            "dxvk_present": dxvk_present,
            "prefix_dir": p_dir,
            "platform_hints": self._platform_recommendations(),
        }

    def _run_captured(self, emit_log: Callable[[str], None], fn: Callable[[], object]) -> object:
        writer = _LineCallbackWriter(emit_log)
        old_out, old_err = sys.stdout, sys.stderr
        sys.stdout = writer  # type: ignore[assignment]
        sys.stderr = writer  # type: ignore[assignment]
        try:
            return fn()
        finally:
            writer.flush()
            sys.stdout = old_out
            sys.stderr = old_err

    def apply_hardware_and_dxvk(
        self,
        install_dir: pathlib.Path,
        ps1_path: Optional[pathlib.Path],
        runner_path: Optional[pathlib.Path],
        mode: str,
        auto_dxvk: bool,
        hud: bool,
        emit_log: Callable[[str], None],
    ) -> str:
        def _work() -> str:
            existing = self.load_existing_config(install_dir)
            prefix_dir = (
                pathlib.Path(str(existing["prefix"]))
                if isinstance(existing.get("prefix"), str) and existing["prefix"]
                else (install_dir / ".wine32-prefix")
            )
            gpus = self.hw_mod.detect_gpus()
            icds = self.hw_mod.detect_vulkan_icds()
            target_gpu, is_hybrid = self.hw_mod.select_target_gpu(gpus, forced_gpu="auto")
            icd = self.hw_mod.select_32bit_icd(icds, target_gpu)
            dxvk_present = self.hw_mod._detect_dxvk_in_prefix(prefix_dir)

            if mode == "auto":
                effective_mode = "dxvk" if (dxvk_present or icd is not None) else "wined3d"
            else:
                effective_mode = mode

            hw_env, notes = self.hw_mod.build_hardware_env(
                install_dir=install_dir,
                target_gpu=target_gpu,
                is_hybrid=is_hybrid,
                icd=icd,
                mode=effective_mode,
                all_gpus=gpus,
            )
            notes.extend(self._platform_recommendations())
            eff_launcher = ps1_path
            if eff_launcher is None and isinstance(existing.get("launcher"), str) and existing["launcher"]:
                eff_launcher = pathlib.Path(str(existing["launcher"]))
            eff_runner = runner_path
            if eff_runner is None and isinstance(existing.get("runner"), str) and existing["runner"]:
                eff_runner = pathlib.Path(str(existing["runner"]))

            new_cfg = self.hw_mod.merge_local_json(
                existing=existing,
                launcher_path=eff_launcher,
                prefix_dir=prefix_dir,
                runner_path=eff_runner,
                hw_env=hw_env,
                hud=True if hud else False,
            )
            cfg_path = install_dir / "ares35-local.json"
            self.hw_mod._write_json_atomic(cfg_path, new_cfg)
            print(f"Hardware configuration saved -> {cfg_path} (mode: {effective_mode.upper()})")
            for note in notes:
                print(f"  * {note}")

            if effective_mode == "dxvk":
                target_conf = install_dir / "dxvk.conf"
                source_conf = pathlib.Path(__file__).resolve().parent / "dxvk.conf"
                if not target_conf.is_file() and source_conf.is_file():
                    shutil.copy2(source_conf, target_conf)
                    print(f"Copied dxvk.conf -> {target_conf}")
                if auto_dxvk:
                    self.launcher_mod.install_dxvk(install_dir, prefix_dir)
                else:
                    self.launcher_mod._disable_d3d9_shim_if_dxvk(install_dir, prefix_dir)
            self.save_gui_prefs(game_dir=install_dir, launcher_ps1=eff_launcher)
            return effective_mode

        return str(self._run_captured(emit_log, _work))

    def install_runner_only(self, force: bool, emit_log: Callable[[str], None]) -> pathlib.Path:
        install_fn = getattr(
            self.launcher_mod,
            "install_recommended_runner",
            self.launcher_mod.install_kron4ek_wine_proton,
        )
        return self._run_captured(
            emit_log, lambda: install_fn(force=force)
        )  # type: ignore[return-value]

    def redeem_invite(
        self,
        ps1_path: pathlib.Path,
        code: str,
        email: str,
        password: str,
        emit_log: Callable[[str], None],
    ) -> Tuple[bool, str]:
        def _work() -> Tuple[bool, str]:
            cfg = self.launcher_mod.parse_ps1_config(ps1_path)
            if not self.launcher_mod.check_invite_offered(cfg):
                return False, "Server is not currently accepting invite codes (or is unreachable)."
            return self.launcher_mod.redeem_invite(cfg, code, email, password)

        return self._run_captured(emit_log, _work)  # type: ignore[return-value]

    def run_full_install(
        self,
        install_dir: pathlib.Path,
        ps1_path: pathlib.Path,
        email: str,
        password: str,
        explicit_runner: Optional[str],
        auto_runner: bool,
        mode: str,
        auto_dxvk: bool,
        hud: bool,
        create_desktop: bool,
        create_menu: bool,
        emit_log: Callable[[str], None],
        emit_progress: Callable[[float, str], None],
    ) -> None:
        def _work() -> None:
            emit_progress(0.05, "Reading ARES35-Launcher.ps1 & signing in...")
            cfg = self.launcher_mod.parse_ps1_config(ps1_path)
            auth = self.launcher_mod.new_auth(cfg, email, password)

            emit_progress(0.15, "Downloading / verifying game files (~11 GB)...")
            self.launcher_mod.install_or_update(cfg, install_dir, auth)

            emit_progress(0.65, "Checking / installing 32-bit Wine runner...")
            r_path, r_kind = self.launcher_mod.ensure_recommended_runner(
                explicit_runner or None, auto_install=auto_runner
            )
            prefix_dir = install_dir / (".wine32-prefix" if r_kind == "wine" else ".proton-prefix")

            emit_progress(0.75, "Setting up 32-bit Wine prefix, certificate & winetricks...")
            self.launcher_mod.setup_prefix(install_dir, prefix_dir, r_path, r_kind)

            emit_progress(0.88, "Configuring hardware & installing DXVK v2.6.2...")
            self.apply_hardware_and_dxvk(
                install_dir=install_dir,
                ps1_path=ps1_path,
                runner_path=r_path,
                mode=mode,
                auto_dxvk=auto_dxvk,
                hud=hud,
                emit_log=emit_log,
            )
            if email:
                self.launcher_mod.persist_last_login(install_dir, email)

            if create_desktop or create_menu:
                emit_progress(0.96, "Creating desktop shortcut...")
                paths = create_desktop_shortcuts(
                    install_dir,
                    create_desktop=create_desktop,
                    create_menu=create_menu,
                    ps1_path=ps1_path,
                )
                for p in paths:
                    print(f"Shortcut created -> {p}")

            emit_progress(1.0, "Installation complete!")
            self.save_gui_prefs(game_dir=install_dir, launcher_ps1=ps1_path)

        self._run_captured(emit_log, _work)

    def launch_mod_manager(self, install_dir: pathlib.Path) -> None:
        self.save_gui_prefs(game_dir=install_dir)
        launcher_py = pathlib.Path(__file__).resolve().parent / "ares35-linux.py"
        subprocess.Popen([sys.executable, str(launcher_py), "mods", "--dir", str(install_dir), "--gui"])

    def launch_game(self, install_dir: pathlib.Path, ps1_path: Optional[pathlib.Path] = None) -> None:
        """
        DE: Startet den originalen ARES-35 WebView-Launcher ('gui'), damit Login/Updates/Play
            über den Launcher laufen und nicht direkt über kdialog ins Spiel gesprungen wird.
        EN: Launch the original ARES-35 WebView Launcher ('gui') so login/updates/play go
            through the launcher instead of jumping straight into the game via kdialog.
        """
        self.save_gui_prefs(game_dir=install_dir, launcher_ps1=ps1_path)
        launcher_py = pathlib.Path(__file__).resolve().parent / "ares35-linux.py"
        cmd = [sys.executable, str(launcher_py), "gui", "--dir", str(install_dir)]
        if ps1_path is not None and ps1_path.is_file():
            cmd.extend(["--launcher", str(ps1_path.resolve())])
        subprocess.Popen(cmd)

    def script_version(self) -> str:
        """
        DE: Gibt die aktuell installierte ARES-35-Linux-Skriptversion zurück.
        EN: Return the currently installed ARES-35 Linux script version.
        """
        return str(getattr(self.launcher_mod, "SCRIPT_VERSION", "1.5.14"))

    def check_script_update(self) -> Dict[str, object]:
        """
        DE: Prüft über GitHub Releases, ob eine neuere Skriptversion verfügbar ist.
        EN: Check GitHub Releases for a newer script version.
        """
        return dict(self.launcher_mod.check_for_script_update(timeout=5.0))

    def run_self_update(
        self,
        check_info: Optional[Dict[str, object]],
        emit_log: Callable[[str], None],
    ) -> Dict[str, object]:
        """
        DE: Führt das 1-Klick-Selbst-Update der Skripte aus dem neuesten GitHub-Release aus.
        EN: Execute the 1-click self-update of scripts from the latest GitHub release.
        """
        holder: Dict[str, object] = {}

        def _work() -> None:
            res = self.launcher_mod.self_update_scripts(force=False, check_info=check_info)
            holder.update(res)

        self._run_captured(emit_log, _work)
        return holder

    def restart_self(self) -> None:
        """
        DE: Startet die Setup-GUI nach einem erfolgreichen Selbst-Update neu.
        EN: Restart the Setup GUI process after a successful self-update.
        """
        os.execv(sys.executable, [sys.executable, str(pathlib.Path(__file__).resolve()), *sys.argv[1:]])


# ---------------------------------------------------------------------------
# DE: Native KDE/GNOME-Dialog-Helfer für Tkinter-Fallback
# EN: Native KDE/GNOME file-dialog helpers for the Tkinter fallback
# ---------------------------------------------------------------------------

def _native_pick_dir(title: str, initial: str) -> Optional[str]:
    kdialog = shutil.which("kdialog")
    if kdialog and os.environ.get("XDG_CURRENT_DESKTOP", "").lower().find("kde") != -1:
        proc = subprocess.run([kdialog, "--title", title, "--getexistingdirectory", initial], capture_output=True, text=True)
        return proc.stdout.strip() if proc.returncode == 0 and proc.stdout.strip() else None
    zenity = shutil.which("zenity")
    if zenity:
        proc = subprocess.run(
            [zenity, "--file-selection", "--directory", f"--title={title}", f"--filename={initial}/"],
            capture_output=True,
            text=True,
        )
        return proc.stdout.strip() if proc.returncode == 0 and proc.stdout.strip() else None
    from tkinter import filedialog
    chosen = filedialog.askdirectory(title=title, initialdir=initial)
    return chosen or None


def _native_pick_ps1(title: str, initial: str) -> Optional[str]:
    kdialog = shutil.which("kdialog")
    if kdialog and os.environ.get("XDG_CURRENT_DESKTOP", "").lower().find("kde") != -1:
        proc = subprocess.run(
            [kdialog, "--title", title, "--getopenfilename", initial, "*.ps1|PowerShell Launcher (*.ps1)"],
            capture_output=True,
            text=True,
        )
        return proc.stdout.strip() if proc.returncode == 0 and proc.stdout.strip() else None
    zenity = shutil.which("zenity")
    if zenity:
        proc = subprocess.run(
            [zenity, "--file-selection", f"--title={title}", "--file-filter=ARES35-Launcher.ps1 | *.ps1"],
            capture_output=True,
            text=True,
        )
        return proc.stdout.strip() if proc.returncode == 0 and proc.stdout.strip() else None
    from tkinter import filedialog
    chosen = filedialog.askopenfilename(
        title=title,
        initialdir=initial,
        filetypes=[("ARES35 Launcher", "*.ps1"), ("All files", "*.*")],
    )
    return chosen or None


# ---------------------------------------------------------------------------
# DE: Primäre Oberfläche – GTK 4 (nutzt XDG-Desktop-Portal für KDE & GNOME)
# EN: Primary UI - GTK 4 (uses XDG Desktop Portal for native KDE & GNOME)
# ---------------------------------------------------------------------------

def run_gtk4_gui(ctrl: SetupController, i18n: I18n, initial_dir: pathlib.Path) -> Optional[int]:
    try:
        import gi
        gi.require_version("Gtk", "4.0")
        from gi.repository import Gio, GLib, Gtk
        if not Gtk.init_check():
            return None
    except Exception:
        return None

    class SetupWindow(Gtk.ApplicationWindow):
        def __init__(self, app: Gtk.Application) -> None:
            super().__init__(application=app)
            self.set_default_size(820, 780)
            self._busy = False
            self._runners: List[Tuple[str, pathlib.Path, str]] = []
            self._runner_values: List[str] = []
            self._lang_codes: List[str] = []
            self._mode_codes = ["auto", "dxvk", "wined3d"]
            self._update_info: Optional[Dict[str, object]] = None
            self._updated_to_version: str = ""

            existing_cfg = ctrl.load_existing_config(initial_dir)
            init_ps1 = ctrl.detect_initial_ps1(initial_dir, existing_cfg)
            init_email = str(existing_cfg.get("last_login") or "")
            init_hud = False
            if isinstance(existing_cfg.get("env"), dict) and existing_cfg["env"].get("DXVK_HUD"):
                init_hud = True

            # HeaderBar with update check button & language dropdown
            header = Gtk.HeaderBar()
            self.title_label = Gtk.Label()
            self.title_label.add_css_class("title")
            header.set_title_widget(self.title_label)

            self.update_check_btn = Gtk.Button()
            self.update_check_btn.connect("clicked", lambda _b: self._check_updates_async(silent=False))
            header.pack_start(self.update_check_btn)

            self.lang_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
            self.lang_lbl = Gtk.Label()
            langs = i18n.available_languages()
            self._lang_codes = [c for c, _ in langs]
            self.lang_dropdown = Gtk.DropDown.new_from_strings([name for _, name in langs])
            if i18n.lang in self._lang_codes:
                self.lang_dropdown.set_selected(self._lang_codes.index(i18n.lang))
            self.lang_dropdown.connect("notify::selected", self._on_lang_changed)
            self.lang_box.append(self.lang_lbl)
            self.lang_box.append(self.lang_dropdown)
            header.pack_end(self.lang_box)
            self.set_titlebar(header)

            # Main vertical layout
            outer = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10)
            outer.set_margin_top(12)
            outer.set_margin_bottom(12)
            outer.set_margin_start(14)
            outer.set_margin_end(14)
            self.set_child(outer)

            self.subtitle_label = Gtk.Label(xalign=0)
            self.subtitle_label.add_css_class("dim-label")
            outer.append(self.subtitle_label)

            # DE: Verstecktes Update-Banner (erscheint nur, wenn auf GitHub ein Update liegt).
            # EN: Hidden update banner (shown only when a newer GitHub release is available).
            self.update_banner = Gtk.Frame()
            self.update_banner.set_visible(False)
            upd_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
            upd_box.set_margin_top(6)
            upd_box.set_margin_bottom(6)
            upd_box.set_margin_start(10)
            upd_box.set_margin_end(10)
            self.update_banner_lbl = Gtk.Label(xalign=0, hexpand=True, wrap=True)
            self.update_now_btn = Gtk.Button()
            self.update_now_btn.add_css_class("suggested-action")
            self.update_now_btn.connect("clicked", lambda _b: self._on_self_update())
            self.update_restart_btn = Gtk.Button()
            self.update_restart_btn.add_css_class("suggested-action")
            self.update_restart_btn.set_visible(False)
            self.update_restart_btn.connect("clicked", lambda _b: ctrl.restart_self())
            upd_box.append(self.update_banner_lbl)
            upd_box.append(self.update_now_btn)
            upd_box.append(self.update_restart_btn)
            self.update_banner.set_child(upd_box)
            outer.append(self.update_banner)

            scroll = Gtk.ScrolledWindow()
            scroll.set_vexpand(True)
            scroll.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
            outer.append(scroll)

            content = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=14)
            content.set_margin_end(6)
            scroll.set_child(content)

            # --- Section 1: Paths ---
            self.sec_paths_lbl = self._section_heading()
            content.append(self.sec_paths_lbl)

            grid1 = Gtk.Grid(column_spacing=8, row_spacing=6)
            self.game_dir_lbl = Gtk.Label(xalign=0)
            self.game_dir_entry = Gtk.Entry(hexpand=True)
            self.game_dir_entry.set_text(str(initial_dir))
            self.game_dir_entry.connect("changed", lambda _e: self._on_dir_changed())
            self.game_dir_btn = Gtk.Button()
            self.game_dir_btn.connect("clicked", lambda _b: self._pick_game_dir())
            grid1.attach(self.game_dir_lbl, 0, 0, 1, 1)
            grid1.attach(self.game_dir_entry, 1, 0, 1, 1)
            grid1.attach(self.game_dir_btn, 2, 0, 1, 1)

            self.path_warn_lbl = Gtk.Label(xalign=0)
            self.path_warn_lbl.set_wrap(True)
            grid1.attach(self.path_warn_lbl, 1, 1, 2, 1)

            self.ps1_lbl = Gtk.Label(xalign=0)
            self.ps1_entry = Gtk.Entry(hexpand=True)
            self.ps1_entry.set_text(init_ps1)
            self.ps1_btn = Gtk.Button()
            self.ps1_btn.connect("clicked", lambda _b: self._pick_ps1_file())
            grid1.attach(self.ps1_lbl, 0, 2, 1, 1)
            grid1.attach(self.ps1_entry, 1, 2, 1, 1)
            grid1.attach(self.ps1_btn, 2, 2, 1, 1)
            content.append(grid1)

            # --- Section 2: Account & Invite ---
            self.sec_acc_lbl = self._section_heading()
            content.append(self.sec_acc_lbl)

            grid2 = Gtk.Grid(column_spacing=8, row_spacing=6)
            self.email_lbl = Gtk.Label(xalign=0)
            self.email_entry = Gtk.Entry(hexpand=True)
            self.email_entry.set_text(init_email)
            self.username_warn_lbl = Gtk.Label(xalign=0, wrap=True)
            self.username_warn_lbl.set_visible(False)
            self.email_entry.connect("changed", lambda _e: self._update_username_warn())
            self.pw_lbl = Gtk.Label(xalign=0)
            self.pw_entry = Gtk.PasswordEntry(hexpand=True)
            self.pw_entry.set_show_peek_icon(True)
            grid2.attach(self.email_lbl, 0, 0, 1, 1)
            grid2.attach(self.email_entry, 1, 0, 1, 1)
            grid2.attach(self.username_warn_lbl, 1, 1, 1, 1)
            grid2.attach(self.pw_lbl, 0, 2, 1, 1)
            grid2.attach(self.pw_entry, 1, 2, 1, 1)
            content.append(grid2)

            self.invite_expander = Gtk.Expander()
            inv_grid = Gtk.Grid(column_spacing=8, row_spacing=6)
            inv_grid.set_margin_top(6)
            self.inv_code_lbl = Gtk.Label(xalign=0)
            self.inv_code_entry = Gtk.Entry(hexpand=True)
            self.inv_pw2_lbl = Gtk.Label(xalign=0)
            self.inv_pw2_entry = Gtk.PasswordEntry(hexpand=True)
            self.inv_pw2_entry.set_show_peek_icon(True)
            self.inv_btn = Gtk.Button()
            self.inv_btn.connect("clicked", lambda _b: self._on_redeem_invite())
            inv_grid.attach(self.inv_code_lbl, 0, 0, 1, 1)
            inv_grid.attach(self.inv_code_entry, 1, 0, 1, 1)
            inv_grid.attach(self.inv_pw2_lbl, 0, 1, 1, 1)
            inv_grid.attach(self.inv_pw2_entry, 1, 1, 1, 1)
            inv_grid.attach(self.inv_btn, 1, 2, 1, 1)
            self.invite_expander.set_child(inv_grid)
            content.append(self.invite_expander)

            # --- Section 3: Wine Runner ---
            self.sec_runner_lbl = self._section_heading()
            content.append(self.sec_runner_lbl)

            r_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
            self.runner_lbl = Gtk.Label(xalign=0)
            self.runner_dropdown = Gtk.DropDown(hexpand=True)
            self.runner_refresh_btn = Gtk.Button()
            self.runner_refresh_btn.connect("clicked", lambda _b: self._refresh_runners())
            r_row.append(self.runner_lbl)
            r_row.append(self.runner_dropdown)
            r_row.append(self.runner_refresh_btn)
            content.append(r_row)

            self.runner_auto_chk = Gtk.CheckButton()
            self.runner_auto_chk.set_active(True)
            content.append(self.runner_auto_chk)

            r_row2 = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
            self.runner_install_btn = Gtk.Button()
            self.runner_install_btn.connect("clicked", lambda _b: self._on_install_runner())
            self.runner_target_lbl = Gtk.Label(xalign=0)
            self.runner_target_lbl.add_css_class("dim-label")
            self.runner_target_lbl.set_wrap(True)
            r_row2.append(self.runner_install_btn)
            r_row2.append(self.runner_target_lbl)
            content.append(r_row2)

            # --- Section 4: Hardware & DXVK ---
            hw_hdr = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
            self.sec_hw_lbl = self._section_heading()
            self.sec_hw_lbl.set_hexpand(True)
            self.hw_refresh_btn = Gtk.Button()
            self.hw_refresh_btn.connect("clicked", lambda _b: self._refresh_hardware())
            hw_hdr.append(self.sec_hw_lbl)
            hw_hdr.append(self.hw_refresh_btn)
            content.append(hw_hdr)

            hw_frame = Gtk.Frame()
            hw_grid = Gtk.Grid(column_spacing=10, row_spacing=4)
            hw_grid.set_margin_top(8)
            hw_grid.set_margin_bottom(8)
            hw_grid.set_margin_start(10)
            hw_grid.set_margin_end(10)
            self.hw_gpus_k = Gtk.Label(xalign=0)
            self.hw_gpus_v = Gtk.Label(xalign=0, wrap=True, hexpand=True)
            self.hw_vk_k = Gtk.Label(xalign=0)
            self.hw_vk_v = Gtk.Label(xalign=0, wrap=True, hexpand=True)
            self.hw_dxvk_k = Gtk.Label(xalign=0)
            self.hw_dxvk_v = Gtk.Label(xalign=0, wrap=True, hexpand=True)
            hw_grid.attach(self.hw_gpus_k, 0, 0, 1, 1)
            hw_grid.attach(self.hw_gpus_v, 1, 0, 1, 1)
            hw_grid.attach(self.hw_vk_k, 0, 1, 1, 1)
            hw_grid.attach(self.hw_vk_v, 1, 1, 1, 1)
            hw_grid.attach(self.hw_dxvk_k, 0, 2, 1, 1)
            hw_grid.attach(self.hw_dxvk_v, 1, 2, 1, 1)
            hw_frame.set_child(hw_grid)
            content.append(hw_frame)

            mode_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
            self.mode_lbl = Gtk.Label(xalign=0)
            self.mode_dropdown = Gtk.DropDown(hexpand=True)
            mode_row.append(self.mode_lbl)
            mode_row.append(self.mode_dropdown)
            content.append(mode_row)

            self.auto_dxvk_chk = Gtk.CheckButton()
            self.auto_dxvk_chk.set_active(True)
            content.append(self.auto_dxvk_chk)

            self.hud_chk = Gtk.CheckButton()
            self.hud_chk.set_active(init_hud)
            content.append(self.hud_chk)

            # --- Section 5: Shortcuts ---
            self.sec_sc_lbl = self._section_heading()
            content.append(self.sec_sc_lbl)

            self.sc_desktop_chk = Gtk.CheckButton()
            self.sc_desktop_chk.set_active(True)
            self.sc_menu_chk = Gtk.CheckButton()
            self.sc_menu_chk.set_active(True)
            content.append(self.sc_desktop_chk)
            content.append(self.sc_menu_chk)

            # --- Collapsible Live Log ---
            self.log_expander = Gtk.Expander()
            log_scroll = Gtk.ScrolledWindow()
            log_scroll.set_min_content_height(150)
            self.log_view = Gtk.TextView(editable=False, monospace=True)
            self.log_view.set_wrap_mode(Gtk.WrapMode.WORD_CHAR)
            self.log_buf = self.log_view.get_buffer()
            log_scroll.set_child(self.log_view)
            self.log_expander.set_child(log_scroll)
            outer.append(self.log_expander)

            # --- Progress & Status ---
            self.progress_bar = Gtk.ProgressBar()
            self.progress_bar.set_show_text(True)
            outer.append(self.progress_bar)

            self.status_lbl = Gtk.Label(xalign=0, wrap=True)
            outer.append(self.status_lbl)

            # --- Action Buttons ---
            btn_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
            self.btn_install = Gtk.Button()
            self.btn_install.add_css_class("suggested-action")
            self.btn_install.connect("clicked", lambda _b: self._on_full_install())

            self.btn_apply_hw = Gtk.Button()
            self.btn_apply_hw.connect("clicked", lambda _b: self._on_apply_hw())

            self.btn_shortcut = Gtk.Button()
            self.btn_shortcut.connect("clicked", lambda _b: self._on_create_shortcut())

            self.btn_mods = Gtk.Button()
            self.btn_mods.connect("clicked", lambda _b: ctrl.launch_mod_manager(self._game_dir()))

            self.btn_play = Gtk.Button()
            self.btn_play.connect(
                "clicked",
                lambda _b: ctrl.launch_game(self._game_dir(), self._ps1_path()),
            )

            for b in (self.btn_install, self.btn_apply_hw, self.btn_shortcut, self.btn_mods, self.btn_play):
                btn_box.append(b)
            outer.append(btn_box)

            self._action_buttons = [
                self.btn_install,
                self.btn_apply_hw,
                self.btn_shortcut,
                self.runner_install_btn,
                self.inv_btn,
                self.update_check_btn,
                self.update_now_btn,
            ]

            self._apply_texts()
            self._refresh_runners()
            self._refresh_hardware()
            self._on_dir_changed()
            self._check_updates_async(silent=True)

        def _section_heading(self) -> Gtk.Label:
            lbl = Gtk.Label(xalign=0)
            lbl.add_css_class("heading")
            return lbl

        def _game_dir(self) -> pathlib.Path:
            return pathlib.Path(self.game_dir_entry.get_text().strip() or "~/ARES35-Online").expanduser().resolve()

        def _apply_texts(self) -> None:
            t = i18n.t
            self.set_title(t("app_title"))
            self.title_label.set_text(f"{t('app_title')}  v{ctrl.script_version()}")
            self.subtitle_label.set_text(t("app_subtitle"))
            self.update_check_btn.set_label(t("update_check_btn"))
            self.update_now_btn.set_label(t("update_now_btn"))
            self.update_restart_btn.set_label(t("update_restart_btn"))
            if self._updated_to_version:
                self.update_banner_lbl.set_text(t("update_done_banner", ver=self._updated_to_version))
            elif self._update_info and self._update_info.get("update_available"):
                self.update_banner_lbl.set_text(
                    t(
                        "update_available_banner",
                        latest=str(self._update_info.get("latest") or ""),
                        current=str(self._update_info.get("current") or ctrl.script_version()),
                    )
                )
            self.lang_lbl.set_text(t("lang_label"))
            self.sec_paths_lbl.set_text(t("sec_paths"))
            self.game_dir_lbl.set_text(t("game_dir_label"))
            self.game_dir_btn.set_label(t("browse_btn"))
            self.ps1_lbl.set_text(t("launcher_ps1_label"))
            self.ps1_btn.set_label(t("browse_btn"))
            self.sec_acc_lbl.set_text(t("sec_account"))
            self.email_lbl.set_text(t("email_label"))
            self._update_username_warn()
            self.pw_lbl.set_text(t("password_label"))
            self.pw_entry.set_property("placeholder-text", t("password_hint"))
            self.invite_expander.set_label(t("invite_expander"))
            self.inv_code_lbl.set_text(t("invite_code_label"))
            self.inv_pw2_lbl.set_text(t("invite_pw2_label"))
            self.inv_btn.set_label(t("invite_btn"))
            self.sec_runner_lbl.set_text(t("sec_runner"))
            self.runner_lbl.set_text(t("runner_label"))
            self.runner_refresh_btn.set_label(t("runner_refresh_btn"))
            self.runner_auto_chk.set_label(t("runner_auto_chk"))
            self.runner_install_btn.set_label(t("runner_install_btn"))
            self.runner_target_lbl.set_text(
                t("runner_target_info", path=str(ctrl.default_runner_install_target()))
            )
            self.sec_hw_lbl.set_text(t("sec_hardware"))
            self.hw_refresh_btn.set_label(t("hw_refresh_btn"))
            self.hw_gpus_k.set_text(t("hw_gpus_label"))
            self.hw_vk_k.set_text(t("hw_vulkan_label"))
            self.hw_dxvk_k.set_text(t("hw_dxvk_label"))
            self.mode_lbl.set_text(t("mode_label"))
            prev_mode_idx = self.mode_dropdown.get_selected()
            self.mode_dropdown.set_model(
                Gtk.StringList.new([t("mode_auto"), t("mode_dxvk"), t("mode_wined3d")])
            )
            if 0 <= prev_mode_idx < 3:
                self.mode_dropdown.set_selected(prev_mode_idx)
            self.auto_dxvk_chk.set_label(t("auto_dxvk_chk"))
            self.hud_chk.set_label(t("hud_chk"))
            self.sec_sc_lbl.set_text(t("sec_shortcuts"))
            self.sc_desktop_chk.set_label(t("shortcut_desktop_chk"))
            self.sc_menu_chk.set_label(t("shortcut_menu_chk"))
            self.log_expander.set_label(t("log_expander"))
            self.btn_install.set_label(t("btn_install"))
            self.btn_apply_hw.set_label(t("btn_apply_hw"))
            self.btn_shortcut.set_label(t("btn_create_shortcut"))
            self.btn_mods.set_label(t("btn_mods"))
            self.btn_play.set_label(t("btn_play"))
            if not self._busy:
                self.status_lbl.set_text(t("status_ready"))
            self._on_dir_changed()
            self._refresh_runners()
            self._refresh_hardware()

        def _on_lang_changed(self, dropdown: Gtk.DropDown, _pspec: object) -> None:
            idx = dropdown.get_selected()
            if 0 <= idx < len(self._lang_codes):
                code = self._lang_codes[idx]
                i18n.set_language(code)
                ctrl.save_gui_prefs(lang=code)
                self._apply_texts()

        def _on_dir_changed(self) -> None:
            path_str = str(self._game_dir())
            n = len(path_str)
            if n > 45:
                self.path_warn_lbl.set_text(i18n.t("path_len_warn", n=n))
                self.path_warn_lbl.add_css_class("warning")
            else:
                self.path_warn_lbl.set_text(i18n.t("path_len_ok", n=n))
                self.path_warn_lbl.remove_css_class("warning")

        def _pick_game_dir(self) -> None:
            dlg = Gtk.FileDialog(title=i18n.t("dialog_choose_dir"))
            cur = self._game_dir()
            if cur.is_dir():
                dlg.set_initial_folder(Gio.File.new_for_path(str(cur)))
            elif cur.parent.is_dir():
                dlg.set_initial_folder(Gio.File.new_for_path(str(cur.parent)))

            def _done(d: Gtk.FileDialog, res: Gio.AsyncResult) -> None:
                try:
                    f = d.select_folder_finish(res)
                    if f and f.get_path():
                        self.game_dir_entry.set_text(f.get_path())
                        ctrl.save_gui_prefs(game_dir=pathlib.Path(f.get_path()))
                        self._refresh_hardware()
                except Exception:
                    pass

            dlg.select_folder(self, None, _done)

        def _pick_ps1_file(self) -> None:
            dlg = Gtk.FileDialog(title=i18n.t("dialog_choose_ps1"))
            flt = Gtk.FileFilter()
            flt.set_name("ARES35-Launcher.ps1 (*.ps1)")
            flt.add_pattern("*.ps1")
            filters = Gio.ListStore.new(Gtk.FileFilter)
            filters.append(flt)
            dlg.set_filters(filters)

            def _done(d: Gtk.FileDialog, res: Gio.AsyncResult) -> None:
                try:
                    f = d.open_finish(res)
                    if f and f.get_path():
                        self.ps1_entry.set_text(f.get_path())
                        ctrl.save_gui_prefs(launcher_ps1=pathlib.Path(f.get_path()))
                except Exception:
                    pass

            dlg.open(self, None, _done)

        def _refresh_runners(self) -> None:
            self._runners = ctrl.list_runners()
            labels = [i18n.t("runner_auto_opt")]
            self._runner_values = [""]
            for name, path, kind in self._runners:
                labels.append(f"[{kind}] {name}  ({path})")
                self._runner_values.append(str(path))
            self.runner_dropdown.set_model(Gtk.StringList.new(labels))
            self.runner_dropdown.set_selected(0)

        def _selected_runner_path(self) -> Optional[str]:
            idx = self.runner_dropdown.get_selected()
            if 0 <= idx < len(self._runner_values):
                return self._runner_values[idx] or None
            return None

        def _selected_mode(self) -> str:
            idx = self.mode_dropdown.get_selected()
            return self._mode_codes[idx] if 0 <= idx < len(self._mode_codes) else "auto"

        def _refresh_hardware(self) -> None:
            info = ctrl.inspect_hardware(self._game_dir())
            gpus = info["gpus"]
            target = info["target_gpu"]
            if gpus:
                lines = []
                for g in gpus:
                    role = "iGPU" if g.is_igpu else "dGPU"
                    mark = " ★" if target is not None and g.card == target.card else ""
                    lines.append(f"{g.name} ({role}){mark}")
                self.hw_gpus_v.set_text("\n".join(lines))
            else:
                self.hw_gpus_v.set_text(i18n.t("hw_none"))
            icd = info["icd"]
            if icd is not None:
                self.hw_vk_v.set_text(f"{icd.path} (API {icd.api_version or '?'})")
            else:
                self.hw_vk_v.set_text(i18n.t("hw_none"))
            self.hw_dxvk_v.set_text(i18n.t("hw_dxvk_yes") if info["dxvk_present"] else i18n.t("hw_dxvk_no"))
            hints = info.get("platform_hints") or []
            if hints and not getattr(self, "_platform_hints_shown", False):
                self._platform_hints_shown = True
                for h in hints:
                    self._append_log(str(h))
                self.log_expander.set_expanded(True)

        def _append_log(self, line: str) -> None:
            end_iter = self.log_buf.get_end_iter()
            self.log_buf.insert(end_iter, line + "\n")
            mark = self.log_buf.create_mark(None, self.log_buf.get_end_iter(), False)
            self.log_view.scroll_to_mark(mark, 0.0, False, 0.0, 0.0)

        def _set_busy(self, busy: bool, status_text: str = "") -> None:
            self._busy = busy
            for b in self._action_buttons:
                b.set_sensitive(not busy)
            if status_text:
                self.status_lbl.set_text(status_text)

        def _run_bg(self, step_name: str, worker: Callable[[Callable[[str], None], Callable[[float, str], None]], None]) -> None:
            if self._busy:
                return
            self.log_expander.set_expanded(True)
            self.progress_bar.set_fraction(0.05)
            self.progress_bar.set_text(step_name)
            self._set_busy(True, i18n.t("status_running", step=step_name))

            def emit_log(line: str) -> None:
                GLib.idle_add(self._append_log, line)

            def emit_prog(frac: float, msg: str) -> None:
                def _upd() -> bool:
                    self.progress_bar.set_fraction(max(0.0, min(1.0, frac)))
                    self.progress_bar.set_text(msg)
                    self.status_lbl.set_text(msg)
                    return False
                GLib.idle_add(_upd)

            def _thread() -> None:
                try:
                    worker(emit_log, emit_prog)
                    def _ok() -> bool:
                        self.progress_bar.set_fraction(1.0)
                        self.progress_bar.set_text(i18n.t("status_done", step=step_name))
                        self._set_busy(False, i18n.t("status_done", step=step_name))
                        self._refresh_runners()
                        self._refresh_hardware()
                        return False
                    GLib.idle_add(_ok)
                except Exception as exc:
                    err_str = str(exc)
                    def _fail() -> bool:
                        self._append_log(f"[ERROR] {err_str}")
                        self.progress_bar.set_fraction(0.0)
                        self.progress_bar.set_text(i18n.t("status_error", err=err_str))
                        self._set_busy(False, i18n.t("status_error", err=err_str))
                        return False
                    GLib.idle_add(_fail)

            threading.Thread(target=_thread, daemon=True).start()

        def _update_username_warn(self) -> None:
            # DE: Nicht-blockierende Warnung bei Zahlen oder Sonderzeichen im Benutzernamen/Login.
            # EN: Non-blocking warning when digits or special characters appear in the username/login.
            val = self.email_entry.get_text().strip()
            if username_has_digits_or_special(val):
                escaped = html.escape(i18n.t("username_char_warn"))
                self.username_warn_lbl.set_markup(f'<span foreground="#e09a38">{escaped}</span>')
                self.username_warn_lbl.set_visible(True)
            else:
                self.username_warn_lbl.set_visible(False)

        def _on_full_install(self) -> None:
            ps1_str = self.ps1_entry.get_text().strip()
            if not ps1_str or not pathlib.Path(ps1_str).is_file():
                self.status_lbl.set_text(i18n.t("err_need_ps1"))
                return
            email = self.email_entry.get_text().strip()
            pw = self.pw_entry.get_text()
            if not email or not pw:
                self.status_lbl.set_text(i18n.t("err_need_creds"))
                return
            if username_has_digits_or_special(email):
                self._append_log(i18n.t("username_char_warn"))

            install_dir = self._game_dir()
            ps1_path = pathlib.Path(ps1_str).expanduser().resolve()
            explicit_runner = self._selected_runner_path()
            auto_runner = self.runner_auto_chk.get_active()
            mode = self._selected_mode()
            auto_dxvk = self.auto_dxvk_chk.get_active()
            hud = self.hud_chk.get_active()
            sc_desk = self.sc_desktop_chk.get_active()
            sc_menu = self.sc_menu_chk.get_active()

            self._run_bg(
                i18n.t("step_install_all"),
                lambda log_cb, prog_cb: ctrl.run_full_install(
                    install_dir=install_dir,
                    ps1_path=ps1_path,
                    email=email,
                    password=pw,
                    explicit_runner=explicit_runner,
                    auto_runner=auto_runner,
                    mode=mode,
                    auto_dxvk=auto_dxvk,
                    hud=hud,
                    create_desktop=sc_desk,
                    create_menu=sc_menu,
                    emit_log=log_cb,
                    emit_progress=prog_cb,
                ),
            )

        def _on_apply_hw(self) -> None:
            install_dir = self._game_dir()
            ps1_str = self.ps1_entry.get_text().strip()
            ps1_path = pathlib.Path(ps1_str).expanduser().resolve() if ps1_str and pathlib.Path(ps1_str).is_file() else None
            sel_runner = self._selected_runner_path()
            runner_path = pathlib.Path(sel_runner) if sel_runner else None
            mode = self._selected_mode()
            auto_dxvk = self.auto_dxvk_chk.get_active()
            hud = self.hud_chk.get_active()

            def _job(log_cb: Callable[[str], None], prog_cb: Callable[[float, str], None]) -> None:
                prog_cb(0.3, i18n.t("step_hw_only"))
                ctrl.apply_hardware_and_dxvk(
                    install_dir=install_dir,
                    ps1_path=ps1_path,
                    runner_path=runner_path,
                    mode=mode,
                    auto_dxvk=auto_dxvk,
                    hud=hud,
                    emit_log=log_cb,
                )
                prog_cb(1.0, i18n.t("status_done", step=i18n.t("step_hw_only")))

            self._run_bg(i18n.t("step_hw_only"), _job)

        def _on_install_runner(self) -> None:
            def _job(log_cb: Callable[[str], None], prog_cb: Callable[[float, str], None]) -> None:
                prog_cb(0.25, i18n.t("step_runner"))
                ctrl.install_runner_only(force=True, emit_log=log_cb)
                prog_cb(1.0, i18n.t("status_done", step=i18n.t("step_runner")))

            self._run_bg(i18n.t("step_runner"), _job)

        def _on_redeem_invite(self) -> None:
            ps1_str = self.ps1_entry.get_text().strip()
            if not ps1_str or not pathlib.Path(ps1_str).is_file():
                self.status_lbl.set_text(i18n.t("err_need_ps1"))
                return
            code = self.inv_code_entry.get_text().strip()
            email = self.email_entry.get_text().strip()
            pw1 = self.pw_entry.get_text()
            pw2 = self.inv_pw2_entry.get_text()
            if not code or not email or not pw1:
                self.status_lbl.set_text(i18n.t("err_need_invite"))
                return
            if pw1 != pw2:
                self.status_lbl.set_text(i18n.t("err_pw_mismatch"))
                return

            ps1_path = pathlib.Path(ps1_str).expanduser().resolve()

            def _job(log_cb: Callable[[str], None], prog_cb: Callable[[float, str], None]) -> None:
                prog_cb(0.4, i18n.t("step_invite"))
                if username_has_digits_or_special(email):
                    log_cb(i18n.t("username_char_warn"))
                ok, msg = ctrl.redeem_invite(ps1_path, code, email, pw1, log_cb)
                log_cb(msg)
                if not ok:
                    raise RuntimeError(msg)

            self._run_bg(i18n.t("step_invite"), _job)

        def _ps1_path(self) -> Optional[pathlib.Path]:
            ps1_str = self.ps1_entry.get_text().strip()
            if ps1_str:
                p = pathlib.Path(ps1_str).expanduser().resolve()
                if p.is_file():
                    return p
            return None

        def _on_create_shortcut(self) -> None:
            desk = self.sc_desktop_chk.get_active()
            menu = self.sc_menu_chk.get_active()
            if not desk and not menu:
                self.status_lbl.set_text(i18n.t("shortcut_none_selected"))
                return
            paths = create_desktop_shortcuts(
                self._game_dir(),
                create_desktop=desk,
                create_menu=menu,
                ps1_path=self._ps1_path(),
            )
            joined = ", ".join(str(p) for p in paths)
            self._append_log(i18n.t("shortcut_created", paths=joined))
            self.status_lbl.set_text(i18n.t("shortcut_created", paths=joined))

        def _check_updates_async(self, silent: bool = True) -> None:
            if not silent:
                self.status_lbl.set_text(i18n.t("update_checking"))

            def _worker() -> None:
                info = ctrl.check_script_update()

                def _apply() -> bool:
                    self._update_info = info
                    if info.get("update_available"):
                        self.update_banner_lbl.set_text(
                            i18n.t(
                                "update_available_banner",
                                latest=str(info.get("latest") or ""),
                                current=str(info.get("current") or ctrl.script_version()),
                            )
                        )
                        self.update_now_btn.set_visible(True)
                        self.update_restart_btn.set_visible(False)
                        self.update_banner.set_visible(True)
                        if not silent:
                            self.status_lbl.set_text(self.update_banner_lbl.get_text())
                    elif not silent:
                        err = str(info.get("error") or "")
                        if err:
                            self._append_log(f"[UPDATE] {err}")
                            self.status_lbl.set_text(err)
                        else:
                            msg = i18n.t("update_uptodate", ver=str(info.get("current") or ctrl.script_version()))
                            self._append_log(msg)
                            self.status_lbl.set_text(msg)
                    return False

                GLib.idle_add(_apply)

            threading.Thread(target=_worker, daemon=True).start()

        def _on_self_update(self) -> None:
            info = self._update_info

            def _job(log_cb: Callable[[str], None], prog_cb: Callable[[float, str], None]) -> None:
                prog_cb(0.25, i18n.t("step_self_update"))
                res = ctrl.run_self_update(info, emit_log=log_cb)
                if res.get("updated"):
                    new_ver = str(res.get("to_version") or "")

                    def _show_restart() -> bool:
                        self._updated_to_version = new_ver
                        self.update_banner_lbl.set_text(i18n.t("update_done_banner", ver=new_ver))
                        self.update_now_btn.set_visible(False)
                        self.update_restart_btn.set_visible(True)
                        self.update_banner.set_visible(True)
                        return False

                    GLib.idle_add(_show_restart)
                prog_cb(1.0, i18n.t("status_done", step=i18n.t("step_self_update")))

            self._run_bg(i18n.t("step_self_update"), _job)

    app = Gtk.Application(application_id="org.ares35.LinuxSetup")

    def _on_activate(a: Gtk.Application) -> None:
        win = SetupWindow(a)

        def _on_close(_w: Gtk.Window) -> bool:
            ctrl.save_gui_prefs(game_dir=win._game_dir(), launcher_ps1=win._ps1_path(), lang=i18n.lang)
            return False

        win.connect("close-request", _on_close)
        win.present()

    app.connect("activate", _on_activate)
    return int(app.run([]))


# ---------------------------------------------------------------------------
# DE: Fallback-Oberfläche – Tkinter (volle Funktionsparität zu GTK 4, mit nativen
#     kdialog/zenity-Auswahldialogen für Distros ohne GTK-4-Bindings wie Pop!_OS)
# EN: Fallback UI - Tkinter (full feature parity with GTK 4, with native
#     kdialog/zenity pickers for distros without GTK 4 bindings such as Pop!_OS)
# ---------------------------------------------------------------------------

def run_tk_gui(ctrl: SetupController, i18n: I18n, initial_dir: pathlib.Path) -> Optional[int]:
    """
    DE: Startet die vollständige Tkinter-Oberfläche als Fallback, wenn GTK 4 nicht
        verfügbar ist (alle 5 Sektionen, Sprachwechsel, Runner, Hardware, Invite & Updates).
        Gibt None zurück, falls Tkinter auf dem System fehlt (z. B. SteamOS).
    EN: Launch the full-featured Tkinter UI fallback when GTK 4 is unavailable
        (all 5 sections, language switcher, runner, hardware, invite & updates).
        Returns None if Tkinter is unavailable on the system (e.g. SteamOS).
    """
    try:
        import tkinter as tk
        from tkinter import scrolledtext, ttk
        root = tk.Tk()
    except Exception:
        return None
    root.geometry("860x820")
    root.minsize(720, 620)

    style = ttk.Style(root)
    if "clam" in style.theme_names():
        try:
            style.theme_use("clam")
        except Exception:
            pass
    style.configure("Title.TLabel", font=("Sans", 13, "bold"))
    style.configure("Sub.TLabel", foreground="#555555")
    style.configure("Warn.TLabel", foreground="#b45309")
    style.configure("Ok.TLabel", foreground="#2e6f40")
    style.configure("Dim.TLabel", foreground="#555555")

    existing_cfg = ctrl.load_existing_config(initial_dir)
    init_ps1 = ctrl.detect_initial_ps1(initial_dir, existing_cfg)
    init_email = str(existing_cfg.get("last_login") or "")
    init_hud = bool(isinstance(existing_cfg.get("env"), dict) and existing_cfg["env"].get("DXVK_HUD"))

    # DE: Laufzeit-Zustand für Runner, Grafikmodus, Sprache und Updates
    # EN: Runtime state for runners, graphics mode, language, and updates
    state: Dict[str, object] = {
        "busy": False,
        "runners": [],
        "runner_values": [""],
        "mode_codes": ["auto", "dxvk", "wined3d"],
        "lang_codes": [],
        "update_info": None,
        "updated_to_version": "",
        "invite_open": False,
    }

    outer = ttk.Frame(root, padding=10)
    outer.pack(fill="both", expand=True)

    # --- Header bar (Title + Check Updates + Language Switcher) ---
    hdr = ttk.Frame(outer)
    hdr.pack(fill="x", pady=(0, 4))

    hdr_left = ttk.Frame(hdr)
    hdr_left.pack(side="left", fill="x", expand=True)
    title_lbl = ttk.Label(hdr_left, style="Title.TLabel")
    title_lbl.pack(anchor="w")
    sub_lbl = ttk.Label(hdr_left, style="Sub.TLabel")
    sub_lbl.pack(anchor="w")

    hdr_right = ttk.Frame(hdr)
    hdr_right.pack(side="right", anchor="n")
    update_check_btn = ttk.Button(hdr_right)
    update_check_btn.pack(side="left", padx=(0, 8))

    lang_lbl = ttk.Label(hdr_right)
    lang_lbl.pack(side="left", padx=(0, 4))
    langs = i18n.available_languages()
    state["lang_codes"] = [c for c, _ in langs]
    lang_names = [name for _, name in langs]
    lang_var = tk.StringVar(
        value=lang_names[state["lang_codes"].index(i18n.lang)]
        if i18n.lang in state["lang_codes"]
        else (lang_names[0] if lang_names else "")
    )
    lang_combo = ttk.Combobox(hdr_right, textvariable=lang_var, values=lang_names, state="readonly", width=16)
    lang_combo.pack(side="left")

    # --- Hidden Update Banner ---
    upd_frame = ttk.Frame(outer, relief="solid", borderwidth=1, padding=6)
    upd_lbl_var = tk.StringVar(value="")
    ttk.Label(upd_frame, textvariable=upd_lbl_var).pack(side="left", fill="x", expand=True)
    upd_btn = ttk.Button(upd_frame)
    upd_btn.pack(side="right", padx=4)

    # --- Scrollable main content container ---
    scroll_wrap = ttk.Frame(outer)
    scroll_wrap.pack(fill="both", expand=True, pady=(4, 4))

    canvas = tk.Canvas(scroll_wrap, highlightthickness=0, borderwidth=0)
    vscroll = ttk.Scrollbar(scroll_wrap, orient="vertical", command=canvas.yview)
    canvas.configure(yscrollcommand=vscroll.set)
    vscroll.pack(side="right", fill="y")
    canvas.pack(side="left", fill="both", expand=True)

    content = ttk.Frame(canvas, padding=(0, 0, 6, 0))
    canvas_win = canvas.create_window((0, 0), window=content, anchor="nw")

    def _on_content_configure(_evt: object) -> None:
        canvas.configure(scrollregion=canvas.bbox("all"))

    def _on_canvas_configure(evt: object) -> None:
        width = getattr(evt, "width", 0)
        if width > 0:
            canvas.itemconfigure(canvas_win, width=width)

    content.bind("<Configure>", _on_content_configure)
    canvas.bind("<Configure>", _on_canvas_configure)

    def _on_mousewheel(evt: object) -> None:
        # DE: Nicht scrollen, wenn der Mauszeiger über dem Log-Feld liegt.
        # EN: Do not scroll the main canvas when pointer is inside the log box.
        widget = getattr(evt, "widget", None)
        if widget is log_box:
            return
        num = getattr(evt, "num", None)
        delta = getattr(evt, "delta", 0)
        if num == 4 or delta > 0:
            canvas.yview_scroll(-3, "units")
        elif num == 5 or delta < 0:
            canvas.yview_scroll(3, "units")

    root.bind_all("<Button-4>", _on_mousewheel)
    root.bind_all("<Button-5>", _on_mousewheel)
    root.bind_all("<MouseWheel>", _on_mousewheel)

    # --- Section 1: Paths ---
    p_frm = ttk.LabelFrame(content, padding=8)
    p_frm.pack(fill="x", pady=4)
    dir_var = tk.StringVar(value=str(initial_dir))
    ps1_var = tk.StringVar(value=init_ps1)

    row0 = ttk.Frame(p_frm)
    row0.pack(fill="x", pady=2)
    game_dir_lbl = ttk.Label(row0, width=22)
    game_dir_lbl.pack(side="left")
    ttk.Entry(row0, textvariable=dir_var).pack(side="left", fill="x", expand=True, padx=4)
    game_dir_btn = ttk.Button(row0)
    game_dir_btn.pack(side="left")

    path_warn_lbl = ttk.Label(p_frm, wraplength=740, justify="left")
    path_warn_lbl.pack(anchor="w", padx=(4, 0), pady=(2, 4))

    row1 = ttk.Frame(p_frm)
    row1.pack(fill="x", pady=2)
    ps1_lbl = ttk.Label(row1, width=22)
    ps1_lbl.pack(side="left")
    ttk.Entry(row1, textvariable=ps1_var).pack(side="left", fill="x", expand=True, padx=4)
    ps1_btn = ttk.Button(row1)
    ps1_btn.pack(side="left")

    # --- Section 2: Account & Invite ---
    a_frm = ttk.LabelFrame(content, padding=8)
    a_frm.pack(fill="x", pady=4)
    email_var = tk.StringVar(value=init_email)
    pw_var = tk.StringVar()
    pw_show_var = tk.BooleanVar(value=False)

    row_em = ttk.Frame(a_frm)
    row_em.pack(fill="x", pady=2)
    email_lbl = ttk.Label(row_em, width=22)
    email_lbl.pack(side="left")
    ttk.Entry(row_em, textvariable=email_var).pack(side="left", fill="x", expand=True, padx=4)
    username_warn_lbl = tk.Label(a_frm, text="", fg="#e09a38", wraplength=540, justify="left", anchor="w")

    def _update_tk_username_warn(*_args: object) -> None:
        if username_has_digits_or_special(email_var.get().strip()):
            username_warn_lbl.configure(text=i18n.t("username_char_warn"))
            if not username_warn_lbl.winfo_ismapped():
                username_warn_lbl.pack(fill="x", padx=(168, 4), pady=(0, 2), before=row_pw)
        else:
            username_warn_lbl.pack_forget()

    email_var.trace_add("write", _update_tk_username_warn)

    row_pw = ttk.Frame(a_frm)
    row_pw.pack(fill="x", pady=2)
    pw_lbl = ttk.Label(row_pw, width=22)
    pw_lbl.pack(side="left")
    pw_entry = ttk.Entry(row_pw, textvariable=pw_var, show="•")
    pw_entry.pack(side="left", fill="x", expand=True, padx=4)
    pw_toggle_chk = ttk.Checkbutton(
        row_pw,
        text="👁",
        variable=pw_show_var,
        command=lambda: (
            pw_entry.configure(show="" if pw_show_var.get() else "•"),
            inv_pw2_entry.configure(show="" if pw_show_var.get() else "•"),
        ),
    )
    pw_toggle_chk.pack(side="left")

    # Collapsible Invite Code sub-panel
    invite_toggle_btn = ttk.Button(a_frm)
    invite_toggle_btn.pack(anchor="w", pady=(6, 2))
    inv_panel = ttk.Frame(a_frm, padding=(12, 4, 0, 2))
    inv_code_var = tk.StringVar()
    inv_pw2_var = tk.StringVar()

    row_ic = ttk.Frame(inv_panel)
    row_ic.pack(fill="x", pady=2)
    inv_code_lbl = ttk.Label(row_ic, width=20)
    inv_code_lbl.pack(side="left")
    ttk.Entry(row_ic, textvariable=inv_code_var).pack(side="left", fill="x", expand=True, padx=4)

    row_ipw = ttk.Frame(inv_panel)
    row_ipw.pack(fill="x", pady=2)
    inv_pw2_lbl = ttk.Label(row_ipw, width=20)
    inv_pw2_lbl.pack(side="left")
    inv_pw2_entry = ttk.Entry(row_ipw, textvariable=inv_pw2_var, show="•")
    inv_pw2_entry.pack(side="left", fill="x", expand=True, padx=4)

    inv_btn = ttk.Button(inv_panel)
    inv_btn.pack(anchor="w", pady=(4, 2))

    # --- Section 3: Wine Runner ---
    r_frm = ttk.LabelFrame(content, padding=8)
    r_frm.pack(fill="x", pady=4)

    r_row1 = ttk.Frame(r_frm)
    r_row1.pack(fill="x", pady=2)
    runner_lbl = ttk.Label(r_row1, width=22)
    runner_lbl.pack(side="left")
    runner_var = tk.StringVar()
    runner_combo = ttk.Combobox(r_row1, textvariable=runner_var, state="readonly")
    runner_combo.pack(side="left", fill="x", expand=True, padx=4)
    runner_refresh_btn = ttk.Button(r_row1)
    runner_refresh_btn.pack(side="left")

    auto_runner_var = tk.BooleanVar(value=True)
    runner_auto_chk = ttk.Checkbutton(r_frm, variable=auto_runner_var)
    runner_auto_chk.pack(anchor="w", pady=(4, 2))

    r_row2 = ttk.Frame(r_frm)
    r_row2.pack(fill="x", pady=2)
    runner_install_btn = ttk.Button(r_row2)
    runner_install_btn.pack(side="left", padx=(0, 8))
    runner_target_lbl = ttk.Label(r_row2, style="Dim.TLabel", wraplength=500, justify="left")
    runner_target_lbl.pack(side="left", fill="x", expand=True)

    # --- Section 4: Graphics, Hardware & DXVK ---
    hw_frm = ttk.LabelFrame(content, padding=8)
    hw_frm.pack(fill="x", pady=4)

    hw_top = ttk.Frame(hw_frm)
    hw_top.pack(fill="x", pady=(0, 4))
    hw_refresh_btn = ttk.Button(hw_top)
    hw_refresh_btn.pack(side="right")

    hw_info = ttk.Frame(hw_frm, relief="groove", borderwidth=1, padding=6)
    hw_info.pack(fill="x", pady=(0, 6))
    hw_info.columnconfigure(1, weight=1)

    hw_gpus_k = ttk.Label(hw_info)
    hw_gpus_v = ttk.Label(hw_info, wraplength=540, justify="left")
    hw_vk_k = ttk.Label(hw_info)
    hw_vk_v = ttk.Label(hw_info, wraplength=540, justify="left")
    hw_dxvk_k = ttk.Label(hw_info)
    hw_dxvk_v = ttk.Label(hw_info, wraplength=540, justify="left")

    hw_gpus_k.grid(row=0, column=0, sticky="nw", padx=(0, 10), pady=2)
    hw_gpus_v.grid(row=0, column=1, sticky="nw", pady=2)
    hw_vk_k.grid(row=1, column=0, sticky="nw", padx=(0, 10), pady=2)
    hw_vk_v.grid(row=1, column=1, sticky="nw", pady=2)
    hw_dxvk_k.grid(row=2, column=0, sticky="nw", padx=(0, 10), pady=2)
    hw_dxvk_v.grid(row=2, column=1, sticky="nw", pady=2)

    mode_row = ttk.Frame(hw_frm)
    mode_row.pack(fill="x", pady=(2, 4))
    mode_lbl = ttk.Label(mode_row, width=22)
    mode_lbl.pack(side="left")
    mode_var = tk.StringVar()
    mode_combo = ttk.Combobox(mode_row, textvariable=mode_var, state="readonly")
    mode_combo.pack(side="left", fill="x", expand=True, padx=4)

    auto_dxvk_var = tk.BooleanVar(value=True)
    hud_var = tk.BooleanVar(value=init_hud)
    auto_dxvk_chk = ttk.Checkbutton(hw_frm, variable=auto_dxvk_var)
    auto_dxvk_chk.pack(anchor="w")
    hud_chk = ttk.Checkbutton(hw_frm, variable=hud_var)
    hud_chk.pack(anchor="w")

    # --- Section 5: Shortcuts ---
    sc_frm = ttk.LabelFrame(content, padding=8)
    sc_frm.pack(fill="x", pady=4)
    sc_desk_var = tk.BooleanVar(value=True)
    sc_menu_var = tk.BooleanVar(value=True)
    sc_desktop_chk = ttk.Checkbutton(sc_frm, variable=sc_desk_var)
    sc_desktop_chk.pack(anchor="w")
    sc_menu_chk = ttk.Checkbutton(sc_frm, variable=sc_menu_var)
    sc_menu_chk.pack(anchor="w")

    # --- Bottom fixed area: Log, Progress, Status & Action Buttons ---
    log_box = scrolledtext.ScrolledText(outer, height=8, state="disabled", font=("Monospace", 9))
    log_box.pack(fill="x", pady=(4, 4))
    prog = ttk.Progressbar(outer, maximum=100)
    prog.pack(fill="x", pady=2)
    status_var = tk.StringVar(value="")
    ttk.Label(outer, textvariable=status_var).pack(anchor="w", pady=2)

    btns = ttk.Frame(outer)
    btns.pack(fill="x", pady=(4, 0))
    btn_install = ttk.Button(btns)
    btn_apply_hw = ttk.Button(btns)
    btn_shortcut = ttk.Button(btns)
    btn_mods = ttk.Button(btns)
    btn_play = ttk.Button(btns)
    for b in (btn_install, btn_apply_hw, btn_shortcut, btn_mods, btn_play):
        b.pack(side="left", padx=3)

    action_buttons = [
        btn_install,
        btn_apply_hw,
        btn_shortcut,
        runner_install_btn,
        inv_btn,
        update_check_btn,
        upd_btn,
    ]

    # --- Helpers ---
    def _game_dir() -> pathlib.Path:
        return pathlib.Path(dir_var.get().strip() or "~/ARES35-Online").expanduser().resolve()

    def _ps1_path() -> Optional[pathlib.Path]:
        ps1_str = ps1_var.get().strip()
        if ps1_str:
            p = pathlib.Path(ps1_str).expanduser().resolve()
            if p.is_file():
                return p
        return None

    def _selected_runner_path() -> Optional[str]:
        idx = runner_combo.current()
        r_vals = state["runner_values"]
        if isinstance(r_vals, list) and 0 <= idx < len(r_vals):
            return str(r_vals[idx]) or None
        return None

    def _selected_mode() -> str:
        idx = mode_combo.current()
        m_codes = state["mode_codes"]
        if isinstance(m_codes, list) and 0 <= idx < len(m_codes):
            return str(m_codes[idx])
        return "auto"

    def append_log(line: str) -> None:
        log_box.configure(state="normal")
        log_box.insert("end", line + "\n")
        log_box.see("end")
        log_box.configure(state="disabled")

    def _set_busy(busy: bool, text: str = "") -> None:
        state["busy"] = busy
        tk_state = "disabled" if busy else "normal"
        for b in action_buttons:
            b.configure(state=tk_state)
        if text:
            status_var.set(text)

    def _update_path_warning(*_args: object) -> None:
        n = len(str(_game_dir()))
        if n > 45:
            path_warn_lbl.configure(text=i18n.t("path_len_warn", n=n), style="Warn.TLabel")
        else:
            path_warn_lbl.configure(text=i18n.t("path_len_ok", n=n), style="Ok.TLabel")

    def _refresh_runners() -> None:
        prev_idx = runner_combo.current()
        runners = ctrl.list_runners()
        labels = [i18n.t("runner_auto_opt")]
        values = [""]
        for name, path, kind in runners:
            labels.append(f"[{kind}] {name}  ({path})")
            values.append(str(path))
        state["runners"] = runners
        state["runner_values"] = values
        runner_combo.configure(values=labels)
        if 0 <= prev_idx < len(labels):
            runner_combo.current(prev_idx)
        else:
            runner_combo.current(0)

    def _refresh_hardware() -> None:
        info = ctrl.inspect_hardware(_game_dir())
        gpus = info["gpus"]
        target = info["target_gpu"]
        if gpus:
            lines = []
            for g in gpus:
                role = "iGPU" if g.is_igpu else "dGPU"
                mark = " ★" if target is not None and g.card == target.card else ""
                lines.append(f"{g.name} ({role}){mark}")
            hw_gpus_v.configure(text="\n".join(lines))
        else:
            hw_gpus_v.configure(text=i18n.t("hw_none"))
        icd = info["icd"]
        if icd is not None:
            hw_vk_v.configure(text=f"{icd.path} (API {icd.api_version or '?'})")
        else:
            hw_vk_v.configure(text=i18n.t("hw_none"))
        hw_dxvk_v.configure(text=i18n.t("hw_dxvk_yes") if info["dxvk_present"] else i18n.t("hw_dxvk_no"))
        hints = info.get("platform_hints") or []
        if hints and not state.get("platform_hints_shown"):
            state["platform_hints_shown"] = True
            for h in hints:
                append_log(str(h))

    def _toggle_invite() -> None:
        is_open = not bool(state["invite_open"])
        state["invite_open"] = is_open
        if is_open:
            inv_panel.pack(fill="x", pady=(2, 2))
        else:
            inv_panel.pack_forget()
        prefix = "▼ " if is_open else "▶ "
        invite_toggle_btn.configure(text=prefix + i18n.t("invite_expander"))

    def _apply_texts() -> None:
        t = i18n.t
        root.title(t("app_title"))
        title_lbl.configure(text=f"{t('app_title')}  v{ctrl.script_version()}")
        sub_lbl.configure(text=t("app_subtitle"))
        update_check_btn.configure(text=t("update_check_btn"))
        lang_lbl.configure(text=t("lang_label"))

        updated_ver = str(state["updated_to_version"] or "")
        upd_info = state["update_info"] if isinstance(state["update_info"], dict) else None
        if updated_ver:
            upd_lbl_var.set(t("update_done_banner", ver=updated_ver))
            upd_btn.configure(text=t("update_restart_btn"))
        elif upd_info and upd_info.get("update_available"):
            upd_lbl_var.set(
                t(
                    "update_available_banner",
                    latest=str(upd_info.get("latest") or ""),
                    current=str(upd_info.get("current") or ctrl.script_version()),
                )
            )
            upd_btn.configure(text=t("update_now_btn"))
        else:
            upd_btn.configure(text=t("update_now_btn"))

        p_frm.configure(text=t("sec_paths"))
        game_dir_lbl.configure(text=t("game_dir_label"))
        game_dir_btn.configure(text=t("browse_btn"))
        ps1_lbl.configure(text=t("launcher_ps1_label"))
        ps1_btn.configure(text=t("browse_btn"))

        a_frm.configure(text=t("sec_account"))
        email_lbl.configure(text=t("email_label"))
        pw_lbl.configure(text=t("password_label"))
        prefix = "▼ " if state["invite_open"] else "▶ "
        invite_toggle_btn.configure(text=prefix + t("invite_expander"))
        inv_code_lbl.configure(text=t("invite_code_label"))
        inv_pw2_lbl.configure(text=t("invite_pw2_label"))
        inv_btn.configure(text=t("invite_btn"))

        r_frm.configure(text=t("sec_runner"))
        runner_lbl.configure(text=t("runner_label"))
        runner_refresh_btn.configure(text=t("runner_refresh_btn"))
        runner_auto_chk.configure(text=t("runner_auto_chk"))
        runner_install_btn.configure(text=t("runner_install_btn"))
        runner_target_lbl.configure(
            text=t("runner_target_info", path=str(ctrl.default_runner_install_target()))
        )

        hw_frm.configure(text=t("sec_hardware"))
        hw_refresh_btn.configure(text=t("hw_refresh_btn"))
        hw_gpus_k.configure(text=t("hw_gpus_label"))
        hw_vk_k.configure(text=t("hw_vulkan_label"))
        hw_dxvk_k.configure(text=t("hw_dxvk_label"))
        mode_lbl.configure(text=t("mode_label"))
        prev_mode = mode_combo.current()
        mode_labels = [t("mode_auto"), t("mode_dxvk"), t("mode_wined3d")]
        mode_combo.configure(values=mode_labels)
        mode_combo.current(prev_mode if 0 <= prev_mode < len(mode_labels) else 0)
        auto_dxvk_chk.configure(text=t("auto_dxvk_chk"))
        hud_chk.configure(text=t("hud_chk"))

        sc_frm.configure(text=t("sec_shortcuts"))
        sc_desktop_chk.configure(text=t("shortcut_desktop_chk"))
        sc_menu_chk.configure(text=t("shortcut_menu_chk"))

        btn_install.configure(text=t("btn_install"))
        btn_apply_hw.configure(text=t("btn_apply_hw"))
        btn_shortcut.configure(text=t("btn_create_shortcut"))
        btn_mods.configure(text=t("btn_mods"))
        btn_play.configure(text=t("btn_play"))
        if not state["busy"]:
            status_var.set(t("status_ready"))
        _update_path_warning()
        _refresh_runners()
        _refresh_hardware()

    def _on_lang_selected(_evt: object) -> None:
        idx = lang_combo.current()
        codes = state["lang_codes"]
        if isinstance(codes, list) and 0 <= idx < len(codes):
            code = str(codes[idx])
            i18n.set_language(code)
            ctrl.save_gui_prefs(lang=code)
            _apply_texts()

    def run_bg(step: str, fn: Callable[[Callable[[str], None], Callable[[float, str], None]], None]) -> None:
        if state["busy"]:
            return
        _set_busy(True, i18n.t("status_running", step=step))
        prog.configure(value=5)

        def _t() -> None:
            try:
                fn(
                    lambda l: root.after(0, append_log, l),
                    lambda f, m: root.after(
                        0, lambda f=f, m=m: (prog.configure(value=max(0.0, min(100.0, f * 100.0))), status_var.set(m))
                    ),
                )

                def _ok() -> None:
                    prog.configure(value=100)
                    _set_busy(False, i18n.t("status_done", step=step))
                    _refresh_runners()
                    _refresh_hardware()

                root.after(0, _ok)
            except Exception as exc:
                err_str = str(exc)

                def _fail() -> None:
                    append_log(f"[ERROR] {err_str}")
                    prog.configure(value=0)
                    _set_busy(False, i18n.t("status_error", err=err_str))

                root.after(0, _fail)

        threading.Thread(target=_t, daemon=True).start()

    # --- Actions ---
    def _pick_dir() -> None:
        chosen = _native_pick_dir(i18n.t("dialog_choose_dir"), dir_var.get())
        if chosen:
            dir_var.set(chosen)
            ctrl.save_gui_prefs(game_dir=pathlib.Path(chosen))
            _refresh_hardware()

    def _pick_ps1() -> None:
        chosen = _native_pick_ps1(i18n.t("dialog_choose_ps1"), str(_game_dir().parent))
        if chosen:
            ps1_var.set(chosen)
            ctrl.save_gui_prefs(launcher_ps1=pathlib.Path(chosen))

    def _on_full_install() -> None:
        ps1_path = _ps1_path()
        if ps1_path is None:
            status_var.set(i18n.t("err_need_ps1"))
            return
        email = email_var.get().strip()
        pw = pw_var.get()
        if not email or not pw:
            status_var.set(i18n.t("err_need_creds"))
            return
        install_dir = _game_dir()
        explicit_runner = _selected_runner_path()
        auto_runner = auto_runner_var.get()
        mode = _selected_mode()
        auto_dxvk = auto_dxvk_var.get()
        hud = hud_var.get()
        sc_desk = sc_desk_var.get()
        sc_menu = sc_menu_var.get()
        run_bg(
            i18n.t("step_install_all"),
            lambda log_cb, prog_cb: ctrl.run_full_install(
                install_dir=install_dir,
                ps1_path=ps1_path,
                email=email,
                password=pw,
                explicit_runner=explicit_runner,
                auto_runner=auto_runner,
                mode=mode,
                auto_dxvk=auto_dxvk,
                hud=hud,
                create_desktop=sc_desk,
                create_menu=sc_menu,
                emit_log=log_cb,
                emit_progress=prog_cb,
            ),
        )

    def _on_apply_hw() -> None:
        install_dir = _game_dir()
        ps1_path = _ps1_path()
        sel_runner = _selected_runner_path()
        runner_path = pathlib.Path(sel_runner) if sel_runner else None
        mode = _selected_mode()
        auto_dxvk = auto_dxvk_var.get()
        hud = hud_var.get()

        def _job(log_cb: Callable[[str], None], prog_cb: Callable[[float, str], None]) -> None:
            prog_cb(0.3, i18n.t("step_hw_only"))
            ctrl.apply_hardware_and_dxvk(
                install_dir=install_dir,
                ps1_path=ps1_path,
                runner_path=runner_path,
                mode=mode,
                auto_dxvk=auto_dxvk,
                hud=hud,
                emit_log=log_cb,
            )
            prog_cb(1.0, i18n.t("status_done", step=i18n.t("step_hw_only")))

        run_bg(i18n.t("step_hw_only"), _job)

    def _on_install_runner() -> None:
        def _job(log_cb: Callable[[str], None], prog_cb: Callable[[float, str], None]) -> None:
            prog_cb(0.25, i18n.t("step_runner"))
            ctrl.install_runner_only(force=True, emit_log=log_cb)
            prog_cb(1.0, i18n.t("status_done", step=i18n.t("step_runner")))

        run_bg(i18n.t("step_runner"), _job)

    def _on_redeem_invite() -> None:
        ps1_path = _ps1_path()
        if ps1_path is None:
            status_var.set(i18n.t("err_need_ps1"))
            return
        code = inv_code_var.get().strip()
        email = email_var.get().strip()
        pw1 = pw_var.get()
        pw2 = inv_pw2_var.get()
        if not code or not email or not pw1:
            status_var.set(i18n.t("err_need_invite"))
            return
        if pw1 != pw2:
            status_var.set(i18n.t("err_pw_mismatch"))
            return

        def _job(log_cb: Callable[[str], None], prog_cb: Callable[[float, str], None]) -> None:
            prog_cb(0.4, i18n.t("step_invite"))
            ok, msg = ctrl.redeem_invite(ps1_path, code, email, pw1, log_cb)
            log_cb(msg)
            if not ok:
                raise RuntimeError(msg)

        run_bg(i18n.t("step_invite"), _job)

    def _on_create_shortcut() -> None:
        desk = sc_desk_var.get()
        menu = sc_menu_var.get()
        if not desk and not menu:
            status_var.set(i18n.t("shortcut_none_selected"))
            return
        paths = create_desktop_shortcuts(
            _game_dir(),
            create_desktop=desk,
            create_menu=menu,
            ps1_path=_ps1_path(),
        )
        joined = ", ".join(str(p) for p in paths)
        append_log(i18n.t("shortcut_created", paths=joined))
        status_var.set(i18n.t("shortcut_created", paths=joined))

    def _do_tk_self_update() -> None:
        def _job(log_cb: Callable[[str], None], prog_cb: Callable[[float, str], None]) -> None:
            prog_cb(0.25, i18n.t("step_self_update"))
            res = ctrl.run_self_update(
                state["update_info"] if isinstance(state.get("update_info"), dict) else None,
                emit_log=log_cb,
            )
            if res.get("updated"):
                new_ver = str(res.get("to_version") or "")
                state["updated_to_version"] = new_ver
                root.after(0, lambda: (
                    upd_lbl_var.set(i18n.t("update_done_banner", ver=new_ver)),
                    upd_btn.configure(text=i18n.t("update_restart_btn"), command=ctrl.restart_self),
                ))
            prog_cb(1.0, i18n.t("status_done", step=i18n.t("step_self_update")))

        run_bg(i18n.t("step_self_update"), _job)

    def _check_tk_updates(silent: bool = True) -> None:
        if not silent:
            status_var.set(i18n.t("update_checking"))

        def _w() -> None:
            info = ctrl.check_script_update()
            state["update_info"] = info

            def _apply() -> None:
                if info.get("update_available"):
                    upd_lbl_var.set(
                        i18n.t(
                            "update_available_banner",
                            latest=str(info.get("latest") or ""),
                            current=str(info.get("current") or ctrl.script_version()),
                        )
                    )
                    upd_btn.configure(text=i18n.t("update_now_btn"), command=_do_tk_self_update)
                    if not upd_frame.winfo_ismapped():
                        upd_frame.pack(fill="x", pady=(0, 4), before=scroll_wrap)
                    if not silent:
                        status_var.set(upd_lbl_var.get())
                elif not silent:
                    err = str(info.get("error") or "")
                    msg = err or i18n.t("update_uptodate", ver=str(info.get("current") or ctrl.script_version()))
                    append_log(msg)
                    status_var.set(msg)

            root.after(0, _apply)

        threading.Thread(target=_w, daemon=True).start()

    # --- Wire events & initial load ---
    dir_var.trace_add("write", _update_path_warning)
    lang_combo.bind("<<ComboboxSelected>>", _on_lang_selected)
    game_dir_btn.configure(command=_pick_dir)
    ps1_btn.configure(command=_pick_ps1)
    invite_toggle_btn.configure(command=_toggle_invite)
    inv_btn.configure(command=_on_redeem_invite)
    runner_refresh_btn.configure(command=_refresh_runners)
    runner_install_btn.configure(command=_on_install_runner)
    hw_refresh_btn.configure(command=_refresh_hardware)
    btn_install.configure(command=_on_full_install)
    btn_apply_hw.configure(command=_on_apply_hw)
    btn_shortcut.configure(command=_on_create_shortcut)
    btn_mods.configure(command=lambda: ctrl.launch_mod_manager(_game_dir()))
    btn_play.configure(command=lambda: ctrl.launch_game(_game_dir(), _ps1_path()))
    upd_btn.configure(command=_do_tk_self_update)
    update_check_btn.configure(command=lambda: _check_tk_updates(silent=False))

    _apply_texts()
    _check_tk_updates(silent=True)

    def _on_tk_close() -> None:
        ctrl.save_gui_prefs(game_dir=_game_dir(), launcher_ps1=_ps1_path(), lang=i18n.lang)
        root.destroy()

    root.protocol("WM_DELETE_WINDOW", _on_tk_close)
    root.mainloop()
    return 0


# ---------------------------------------------------------------------------
# DE: 3. Fallback – Browser-App-Mode Setup-GUI (für SteamOS / Steam Deck ohne
#     GTK 4 & Tkinter; volle Funktionsparität über lokalen HTTP-Server + kdialog)
# EN: 3rd fallback - Browser App-Mode Setup UI (for SteamOS / Steam Deck without
#     GTK 4 & Tkinter; full feature parity via local HTTP server + kdialog)
# ---------------------------------------------------------------------------

def _build_web_gui_html(token: str) -> str:
    """
    DE: Erzeugt die eigenständige dunkle HTML/CSS/JS-Oberfläche für die Browser-Setup-GUI.
    EN: Build the self-contained dark HTML/CSS/JS interface for the Browser Setup UI.
    """
    tok_js = json.dumps(token)
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8" />
<meta name="viewport" content="width=device-width, initial-scale=1" />
<title>ARES-35 Linux – Setup &amp; Management</title>
<style>
  :root {{
    --bg: #0c1219; --card: #131c27; --border: #233245; --text: #e6edf5;
    --muted: #8ea1b5; --accent: #38bdf8; --accent2: #0284c7;
    --warn: #f59e0b; --ok: #22c55e; --err: #ef4444;
  }}
  * {{ box-sizing: border-box; }}
  body {{
    margin: 0; background: var(--bg); color: var(--text);
    font-family: system-ui, -apple-system, Segoe UI, Roboto, sans-serif;
    font-size: 14px; line-height: 1.4;
  }}
  .wrap {{ max-width: 960px; margin: 0 auto; padding: 14px 16px 20px; }}
  .hdr {{ display: flex; justify-content: space-between; align-items: flex-start; gap: 12px; flex-wrap: wrap; margin-bottom: 10px; }}
  .hdr h1 {{ margin: 0; font-size: 19px; color: #f8fafc; }}
  .hdr .sub {{ color: var(--muted); font-size: 12.5px; margin-top: 2px; }}
  .hdr-right {{ display: flex; align-items: center; gap: 8px; flex-wrap: wrap; }}
  .banner {{
    display: none; align-items: center; justify-content: space-between; gap: 10px;
    background: #10253a; border: 1px solid var(--accent); border-radius: 8px;
    padding: 8px 12px; margin-bottom: 10px;
  }}
  .banner.show {{ display: flex; }}
  .card {{
    background: var(--card); border: 1px solid var(--border); border-radius: 8px;
    padding: 12px 14px; margin-bottom: 10px;
  }}
  .card h2 {{
    margin: 0 0 8px; font-size: 13.5px; text-transform: uppercase;
    letter-spacing: .04em; color: var(--accent); display: flex;
    justify-content: space-between; align-items: center;
  }}
  .row {{ display: flex; align-items: center; gap: 8px; margin-bottom: 6px; }}
  .row label.k {{ width: 190px; flex-shrink: 0; color: #cbd5e1; font-size: 13px; }}
  input[type=text], input[type=password], select {{
    flex: 1; min-width: 0; background: #0a1017; color: var(--text);
    border: 1px solid var(--border); border-radius: 6px; padding: 7px 9px; font-size: 13px;
  }}
  input:focus, select:focus {{ outline: none; border-color: var(--accent); }}
  button {{
    background: #1b2838; color: var(--text); border: 1px solid #2e4259;
    border-radius: 6px; padding: 7px 12px; font-size: 13px; cursor: pointer;
    white-space: nowrap;
  }}
  button:hover:not(:disabled) {{ background: #24364b; border-color: var(--accent); }}
  button.primary {{ background: var(--accent2); border-color: var(--accent); color: #fff; font-weight: 600; }}
  button.primary:hover:not(:disabled) {{ background: #0369a1; }}
  button:disabled {{ opacity: 0.45; cursor: not-allowed; }}
  .chk {{ display: flex; align-items: center; gap: 8px; margin: 5px 0; cursor: pointer; font-size: 13px; }}
  .chk input {{ width: 16px; height: 16px; accent-color: var(--accent); }}
  .hint {{ font-size: 12px; margin: 2px 0 6px 198px; color: var(--muted); }}
  .hint.ok {{ color: var(--ok); }}
  .hint.warn {{ color: var(--warn); }}
  .hw-grid {{
    display: grid; grid-template-columns: 190px 1fr; gap: 4px 10px;
    background: #0a1017; border: 1px solid var(--border); border-radius: 6px;
    padding: 8px 10px; margin-bottom: 8px; font-size: 12.5px;
  }}
  .hw-grid .hk {{ color: var(--muted); }}
  .hw-grid .hv {{ white-space: pre-wrap; word-break: break-word; }}
  details {{ margin-top: 6px; }}
  details summary {{ cursor: pointer; color: var(--accent); font-size: 13px; user-select: none; }}
  .inv-box {{ padding: 8px 0 2px 10px; }}
  #logBox {{
    width: 100%; height: 150px; background: #070b10; color: #cbd5e1;
    border: 1px solid var(--border); border-radius: 6px; padding: 8px;
    font-family: ui-monospace, SFMono-Regular, Menlo, monospace; font-size: 12px;
    overflow-y: auto; white-space: pre-wrap; margin-bottom: 8px;
  }}
  .prog-wrap {{ width: 100%; height: 10px; background: #0a1017; border: 1px solid var(--border); border-radius: 999px; overflow: hidden; margin-bottom: 6px; }}
  .prog-bar {{ height: 100%; width: 0%; background: linear-gradient(90deg, var(--accent2), var(--accent)); transition: width .2s; }}
  .status {{ font-size: 12.5px; color: #cbd5e1; margin-bottom: 8px; min-height: 18px; }}
  .actions {{ display: flex; flex-wrap: wrap; gap: 8px; }}
  @media (max-width: 720px) {{
    .row {{ flex-direction: column; align-items: stretch; }}
    .row label.k {{ width: auto; }}
    .hint {{ margin-left: 0; }}
    .hw-grid {{ grid-template-columns: 1fr; }}
  }}
</style>
</head>
<body>
<div class="wrap">
  <div class="hdr">
    <div>
      <h1 id="appTitle">ARES-35 Linux</h1>
      <div class="sub" id="appSub"></div>
    </div>
    <div class="hdr-right">
      <button id="btnCheckUpd" type="button"></button>
      <label for="langSel" id="lblLang" style="color:var(--muted);font-size:12.5px;"></label>
      <select id="langSel" style="flex:0 0 auto;width:auto;"></select>
    </div>
  </div>

  <div id="updBanner" class="banner">
    <span id="updBannerTxt"></span>
    <button id="btnUpdAction" class="primary" type="button"></button>
  </div>

  <div class="card">
    <h2 id="secPaths"></h2>
    <div class="row">
      <label class="k" id="lblGameDir"></label>
      <input id="inDir" type="text" />
      <button id="btnPickDir" type="button"></button>
    </div>
    <div id="pathWarn" class="hint"></div>
    <div class="row">
      <label class="k" id="lblPs1"></label>
      <input id="inPs1" type="text" />
      <button id="btnPickPs1" type="button"></button>
    </div>
  </div>

  <div class="card">
    <h2 id="secAccount"></h2>
    <div class="row">
      <label class="k" id="lblEmail"></label>
      <input id="inEmail" type="text" />
    </div>
    <div class="row">
      <label class="k" id="lblPw"></label>
      <input id="inPw" type="password" />
      <button id="btnPwEye" type="button" title="Show/Hide">👁</button>
    </div>
    <details id="invDetails">
      <summary id="lblInvExp"></summary>
      <div class="inv-box">
        <div class="row"><label class="k" id="lblInvCode"></label><input id="inInvCode" type="text" /></div>
        <div class="row"><label class="k" id="lblInvPw2"></label><input id="inInvPw2" type="password" /></div>
        <button id="btnRedeem" type="button"></button>
      </div>
    </details>
  </div>

  <div class="card">
    <h2 id="secRunner"></h2>
    <div class="row">
      <label class="k" id="lblRunner"></label>
      <select id="selRunner"></select>
      <button id="btnRefreshRunners" type="button"></button>
    </div>
    <label class="chk"><input id="chkAutoRunner" type="checkbox" checked /> <span id="lblAutoRunner"></span></label>
    <div class="row" style="margin-top:6px;">
      <button id="btnInstallRunner" type="button"></button>
      <span id="lblRunnerTarget" style="font-size:12px;color:var(--muted);"></span>
    </div>
  </div>

  <div class="card">
    <h2><span id="secHw"></span><button id="btnRefreshHw" type="button" style="font-size:12px;padding:4px 9px;"></button></h2>
    <div class="hw-grid">
      <div class="hk" id="lblHwGpus"></div><div class="hv" id="valHwGpus"></div>
      <div class="hk" id="lblHwVk"></div><div class="hv" id="valHwVk"></div>
      <div class="hk" id="lblHwDxvk"></div><div class="hv" id="valHwDxvk"></div>
    </div>
    <div class="row">
      <label class="k" id="lblMode"></label>
      <select id="selMode"></select>
    </div>
    <label class="chk"><input id="chkAutoDxvk" type="checkbox" checked /> <span id="lblAutoDxvk"></span></label>
    <label class="chk"><input id="chkHud" type="checkbox" /> <span id="lblHud"></span></label>
  </div>

  <div class="card">
    <h2 id="secShortcuts"></h2>
    <label class="chk"><input id="chkScDesk" type="checkbox" checked /> <span id="lblScDesk"></span></label>
    <label class="chk"><input id="chkScMenu" type="checkbox" checked /> <span id="lblScMenu"></span></label>
  </div>

  <div class="card">
    <div id="logBox"></div>
    <div class="prog-wrap"><div id="progBar" class="prog-bar"></div></div>
    <div id="statusLbl" class="status"></div>
    <div class="actions">
      <button id="btnInstall" class="primary" type="button"></button>
      <button id="btnApplyHw" type="button"></button>
      <button id="btnShortcut" type="button"></button>
      <button id="btnMods" type="button"></button>
      <button id="btnPlay" class="primary" type="button"></button>
    </div>
  </div>
</div>

<script>
const TOKEN = {tok_js};
let S = {{}};
let logCursor = 0;
let initialized = false;
let modeCodes = ['auto', 'dxvk', 'wined3d'];

async function api(path, body) {{
  const opts = {{
    method: body !== undefined ? 'POST' : 'GET',
    headers: {{ 'X-A35-Token': TOKEN, 'Content-Type': 'application/json' }}
  }};
  if (body !== undefined) opts.body = JSON.stringify(body);
  const res = await fetch(path + (path.includes('?') ? '&' : '?') + 'token=' + encodeURIComponent(TOKEN), opts);
  return await res.json();
}}

const $ = (id) => document.getElementById(id);

function updatePathWarn() {{
  const p = ($('inDir').value || '').trim();
  const n = p.length;
  const el = $('pathWarn');
  if (n > 45) {{
    el.textContent = (S.path_len_warn || '').replace('{{n}}', n);
    el.className = 'hint warn';
  }} else {{
    el.textContent = (S.path_len_ok || '').replace('{{n}}', n);
    el.className = 'hint ok';
  }}
}}

function applyState(st) {{
  S = st.strings || S;
  document.title = S.app_title || 'ARES-35 Linux';
  $('appTitle').textContent = (S.app_title || 'ARES-35 Linux') + '  v' + (st.version || '');
  $('appSub').textContent = S.app_subtitle || '';
  $('btnCheckUpd').textContent = S.update_check_btn || 'Check Updates';
  $('lblLang').textContent = S.lang_label || 'Language:';

  if (!initialized || $('langSel').options.length !== (st.languages || []).length) {{
    $('langSel').innerHTML = '';
    for (const [code, name] of (st.languages || [])) {{
      const o = document.createElement('option');
      o.value = code; o.textContent = name;
      if (code === st.lang) o.selected = true;
      $('langSel').appendChild(o);
    }}
  }} else {{
    $('langSel').value = st.lang;
  }}

  $('secPaths').textContent = S.sec_paths || '';
  $('lblGameDir').textContent = S.game_dir_label || '';
  $('btnPickDir').textContent = S.browse_btn || 'Browse...';
  $('lblPs1').textContent = S.launcher_ps1_label || '';
  $('btnPickPs1').textContent = S.browse_btn || 'Browse...';

  $('secAccount').textContent = S.sec_account || '';
  $('lblEmail').textContent = S.email_label || '';
  $('lblPw').textContent = S.password_label || '';
  $('inPw').placeholder = S.password_hint || '';
  $('lblInvExp').textContent = S.invite_expander || '';
  $('lblInvCode').textContent = S.invite_code_label || '';
  $('lblInvPw2').textContent = S.invite_pw2_label || '';
  $('btnRedeem').textContent = S.invite_btn || '';

  $('secRunner').textContent = S.sec_runner || '';
  $('lblRunner').textContent = S.runner_label || '';
  $('btnRefreshRunners').textContent = S.runner_refresh_btn || '';
  $('lblAutoRunner').textContent = S.runner_auto_chk || '';
  $('btnInstallRunner').textContent = S.runner_install_btn || '';
  $('lblRunnerTarget').textContent = (S.runner_target_info || '').replace('{{path}}', st.runner_target || '');

  $('secHw').textContent = S.sec_hardware || '';
  $('btnRefreshHw').textContent = S.hw_refresh_btn || '';
  $('lblHwGpus').textContent = S.hw_gpus_label || '';
  $('lblHwVk').textContent = S.hw_vulkan_label || '';
  $('lblHwDxvk').textContent = S.hw_dxvk_label || '';
  $('valHwGpus').textContent = st.hw_gpus_text || '';
  $('valHwVk').textContent = st.hw_vk_text || '';
  $('valHwDxvk').textContent = st.hw_dxvk_text || '';
  $('lblMode').textContent = S.mode_label || '';
  const prevMode = $('selMode').value || 'auto';
  $('selMode').innerHTML = '';
  const modeLabels = [S.mode_auto || 'Auto', S.mode_dxvk || 'DXVK', S.mode_wined3d || 'WineD3D'];
  modeCodes.forEach((c, i) => {{
    const o = document.createElement('option');
    o.value = c; o.textContent = modeLabels[i];
    if (c === prevMode) o.selected = true;
    $('selMode').appendChild(o);
  }});
  $('lblAutoDxvk').textContent = S.auto_dxvk_chk || '';
  $('lblHud').textContent = S.hud_chk || '';

  $('secShortcuts').textContent = S.sec_shortcuts || '';
  $('lblScDesk').textContent = S.shortcut_desktop_chk || '';
  $('lblScMenu').textContent = S.shortcut_menu_chk || '';

  $('btnInstall').textContent = S.btn_install || '';
  $('btnApplyHw').textContent = S.btn_apply_hw || '';
  $('btnShortcut').textContent = S.btn_create_shortcut || '';
  $('btnMods').textContent = S.btn_mods || '';
  $('btnPlay').textContent = S.btn_play || '';

  const prevRunner = $('selRunner').value || '';
  $('selRunner').innerHTML = '';
  for (const r of (st.runners || [])) {{
    const o = document.createElement('option');
    o.value = r.path; o.textContent = r.label;
    if (r.path === prevRunner) o.selected = true;
    $('selRunner').appendChild(o);
  }}

  if (!initialized) {{
    $('inDir').value = st.game_dir || '';
    $('inPs1').value = st.launcher_ps1 || '';
    $('inEmail').value = st.email || '';
    $('chkHud').checked = !!st.hud;
    initialized = true;
  }}
  updatePathWarn();

  // Update banner
  if (st.updated_to_version) {{
    $('updBannerTxt').textContent = (S.update_done_banner || '').replace('{{ver}}', st.updated_to_version);
    $('btnUpdAction').textContent = S.update_restart_btn || 'Restart';
    $('btnUpdAction').onclick = async () => {{ await api('/api/restart', {{}}); }};
    $('updBanner').classList.add('show');
  }} else if (st.update_info && st.update_info.update_available) {{
    $('updBannerTxt').textContent = (S.update_available_banner || '')
      .replace('{{latest}}', st.update_info.latest || '')
      .replace('{{current}}', st.update_info.current || st.version || '');
    $('btnUpdAction').textContent = S.update_now_btn || 'Update Now';
    $('btnUpdAction').onclick = async () => {{ await api('/api/self-update', {{}}); }};
    $('updBanner').classList.add('show');
  }}

  // Progress, status & logs
  $('progBar').style.width = Math.round((st.progress || 0) * 100) + '%';
  $('statusLbl').textContent = st.status || S.status_ready || '';
  if (Array.isArray(st.logs) && st.logs.length) {{
    const box = $('logBox');
    box.textContent += st.logs.join('\\n') + '\\n';
    box.scrollTop = box.scrollHeight;
    logCursor = st.log_next || (logCursor + st.logs.length);
  }}

  const busy = !!st.busy;
  for (const id of ['btnInstall', 'btnApplyHw', 'btnShortcut', 'btnInstallRunner', 'btnRedeem', 'btnCheckUpd', 'btnUpdAction']) {{
    $(id).disabled = busy;
  }}
}}

async function poll() {{
  try {{
    const st = await api('/api/state?since=' + logCursor + '&dir=' + encodeURIComponent($('inDir').value || ''));
    applyState(st);
  }} catch (e) {{}}
}}

$('inDir').addEventListener('input', updatePathWarn);
$('langSel').addEventListener('change', async () => {{
  const st = await api('/api/lang', {{ lang: $('langSel').value }});
  applyState(st);
}});
$('btnPwEye').addEventListener('click', () => {{
  const show = $('inPw').type === 'password';
  $('inPw').type = show ? 'text' : 'password';
  $('inInvPw2').type = show ? 'text' : 'password';
}});
$('btnPickDir').addEventListener('click', async () => {{
  const r = await api('/api/pick-dir', {{ current: $('inDir').value }});
  if (r.path) {{ $('inDir').value = r.path; updatePathWarn(); await poll(); }}
}});
$('btnPickPs1').addEventListener('click', async () => {{
  const r = await api('/api/pick-ps1', {{ current: $('inDir').value }});
  if (r.path) {{ $('inPs1').value = r.path; }}
}});
$('btnRefreshRunners').addEventListener('click', poll);
$('btnRefreshHw').addEventListener('click', poll);
$('btnCheckUpd').addEventListener('click', async () => {{
  await api('/api/check-updates', {{}});
  await poll();
}});
$('btnInstallRunner').addEventListener('click', async () => {{
  await api('/api/install-runner', {{}});
}});
$('btnRedeem').addEventListener('click', async () => {{
  await api('/api/redeem-invite', {{
    ps1: $('inPs1').value, code: $('inInvCode').value,
    email: $('inEmail').value, pw1: $('inPw').value, pw2: $('inInvPw2').value
  }});
  await poll();
}});
$('btnInstall').addEventListener('click', async () => {{
  await api('/api/install', {{
    dir: $('inDir').value, ps1: $('inPs1').value, email: $('inEmail').value, pw: $('inPw').value,
    runner: $('selRunner').value, auto_runner: $('chkAutoRunner').checked,
    mode: $('selMode').value, auto_dxvk: $('chkAutoDxvk').checked, hud: $('chkHud').checked,
    desk: $('chkScDesk').checked, menu: $('chkScMenu').checked
  }});
  await poll();
}});
$('btnApplyHw').addEventListener('click', async () => {{
  await api('/api/apply-hw', {{
    dir: $('inDir').value, ps1: $('inPs1').value, runner: $('selRunner').value,
    mode: $('selMode').value, auto_dxvk: $('chkAutoDxvk').checked, hud: $('chkHud').checked
  }});
  await poll();
}});
$('btnShortcut').addEventListener('click', async () => {{
  await api('/api/create-shortcut', {{
    dir: $('inDir').value, ps1: $('inPs1').value,
    desk: $('chkScDesk').checked, menu: $('chkScMenu').checked
  }});
  await poll();
}});
$('btnMods').addEventListener('click', async () => {{
  await api('/api/launch-mods', {{ dir: $('inDir').value }});
}});
$('btnPlay').addEventListener('click', async () => {{
  await api('/api/launch-game', {{ dir: $('inDir').value, ps1: $('inPs1').value }});
}});

window.addEventListener('pagehide', () => {{
  try {{
    navigator.sendBeacon('/api/bye?token=' + encodeURIComponent(TOKEN), JSON.stringify({{
      dir: $('inDir').value, ps1: $('inPs1').value
    }}));
  }} catch (e) {{}}
}});

poll();
setInterval(poll, 700);
</script>
</body>
</html>
"""


def run_web_gui(ctrl: SetupController, i18n: I18n, initial_dir: pathlib.Path) -> int:
    """
    DE: Startet die Browser-App-Mode Setup-GUI als 3. Fallback (ideal für Steam Deck / SteamOS
        ohne GTK 4 und ohne Tkinter). Nutzt ausschließlich Python-Standardbibliothek + Browser.
    EN: Launch the Browser App-Mode Setup UI as a 3rd fallback (ideal for Steam Deck / SteamOS
        without GTK 4 or Tkinter). Uses Python standard library + system/Flatpak browser only.
    """
    import http.server
    import secrets
    import urllib.parse

    token = secrets.token_urlsafe(24)
    html_bytes = _build_web_gui_html(token).encode("utf-8")
    existing_cfg = ctrl.load_existing_config(initial_dir)
    init_ps1 = ctrl.detect_initial_ps1(initial_dir, existing_cfg)
    init_email = str(existing_cfg.get("last_login") or "")
    init_hud = bool(isinstance(existing_cfg.get("env"), dict) and existing_cfg["env"].get("DXVK_HUD"))

    lock = threading.Lock()
    stop_event = threading.Event()
    logs: List[str] = []
    state: Dict[str, object] = {
        "busy": False,
        "progress": 0.0,
        "status": i18n.t("status_ready"),
        "game_dir": str(initial_dir),
        "launcher_ps1": init_ps1,
        "email": init_email,
        "hud": init_hud,
        "update_info": None,
        "updated_to_version": "",
        "last_poll": time.monotonic(),
    }

    def _append_log(line: str) -> None:
        with lock:
            logs.append(line)

    def _run_bg(step: str, fn: Callable[[Callable[[str], None], Callable[[float, str], None]], None]) -> None:
        with lock:
            if state["busy"]:
                return
            state["busy"] = True
            state["progress"] = 0.05
            state["status"] = i18n.t("status_running", step=step)

        def _prog(f: float, m: str) -> None:
            with lock:
                state["progress"] = max(0.0, min(1.0, float(f)))
                state["status"] = m

        def _work() -> None:
            try:
                fn(_append_log, _prog)
                with lock:
                    state["progress"] = 1.0
                    state["status"] = i18n.t("status_done", step=step)
                    state["busy"] = False
            except Exception as exc:
                _append_log(f"[ERROR] {exc}")
                with lock:
                    state["progress"] = 0.0
                    state["status"] = i18n.t("status_error", err=str(exc))
                    state["busy"] = False

        threading.Thread(target=_work, daemon=True).start()

    def _check_updates(silent: bool) -> None:
        if not silent:
            with lock:
                state["status"] = i18n.t("update_checking")

        def _w() -> None:
            info = ctrl.check_script_update()
            with lock:
                state["update_info"] = info
                if not silent:
                    if info.get("update_available"):
                        state["status"] = i18n.t(
                            "update_available_banner",
                            latest=str(info.get("latest") or ""),
                            current=str(info.get("current") or ctrl.script_version()),
                        )
                    else:
                        err = str(info.get("error") or "")
                        msg = err or i18n.t("update_uptodate", ver=str(info.get("current") or ctrl.script_version()))
                        logs.append(msg)
                        state["status"] = msg

        threading.Thread(target=_w, daemon=True).start()

    def _build_state_payload(since: int, dir_override: str = "") -> Dict[str, object]:
        cur_dir = pathlib.Path(dir_override or str(state["game_dir"])).expanduser().resolve()
        runners_raw = ctrl.list_runners()
        runners = [{"label": i18n.t("runner_auto_opt"), "path": ""}]
        for name, rpath, kind in runners_raw:
            runners.append({"label": f"[{kind}] {name}  ({rpath})", "path": str(rpath)})
        hw = ctrl.inspect_hardware(cur_dir)
        gpus = hw["gpus"]
        target = hw["target_gpu"]
        if gpus:
            gpu_lines = []
            for g in gpus:
                role = "iGPU" if g.is_igpu else "dGPU"
                mark = " ★" if target is not None and g.card == target.card else ""
                gpu_lines.append(f"{g.name} ({role}){mark}")
            hw_gpus_text = "\n".join(gpu_lines)
        else:
            hw_gpus_text = i18n.t("hw_none")
        icd = hw["icd"]
        hw_vk_text = f"{icd.path} (API {icd.api_version or '?'})" if icd is not None else i18n.t("hw_none")
        hw_dxvk_text = i18n.t("hw_dxvk_yes") if hw["dxvk_present"] else i18n.t("hw_dxvk_no")

        # Export all active locale strings
        strings_out = {k: i18n.t(k) for k in BUILTIN_LOCALES.get("en", {}) if not k.startswith("_")}
        with lock:
            state["last_poll"] = time.monotonic()
            new_logs = logs[since:] if 0 <= since <= len(logs) else []
            log_next = len(logs)
            return {
                "version": ctrl.script_version(),
                "lang": i18n.lang,
                "languages": i18n.available_languages(),
                "strings": strings_out,
                "game_dir": state["game_dir"],
                "launcher_ps1": state["launcher_ps1"],
                "email": state["email"],
                "hud": state["hud"],
                "runner_target": str(ctrl.default_runner_install_target()),
                "runners": runners,
                "hw_gpus_text": hw_gpus_text,
                "hw_vk_text": hw_vk_text,
                "hw_dxvk_text": hw_dxvk_text,
                "busy": state["busy"],
                "progress": state["progress"],
                "status": state["status"],
                "logs": new_logs,
                "log_next": log_next,
                "update_info": state["update_info"],
                "updated_to_version": state["updated_to_version"],
            }

    class _Handler(http.server.BaseHTTPRequestHandler):
        def log_message(self, fmt: str, *args: object) -> None:
            return

        def _check_token(self, parsed: urllib.parse.ParseResult) -> bool:
            qs = urllib.parse.parse_qs(parsed.query)
            q_tok = (qs.get("token") or [""])[0]
            h_tok = self.headers.get("X-A35-Token", "")
            return q_tok == token or h_tok == token

        def _send_json(self, obj: object, code: int = 200) -> None:
            raw = json.dumps(obj, ensure_ascii=False).encode("utf-8")
            self.send_response(code)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(raw)))
            self.end_headers()
            self.wfile.write(raw)

        def _read_json(self) -> Dict[str, object]:
            length = int(self.headers.get("Content-Length", "0") or "0")
            raw = self.rfile.read(length) if length > 0 else b"{}"
            try:
                data = json.loads(raw.decode("utf-8"))
                return data if isinstance(data, dict) else {}
            except Exception:
                return {}

        def do_GET(self) -> None:
            parsed = urllib.parse.urlparse(self.path)
            if parsed.path in ("/", "/index.html"):
                self.send_response(200)
                self.send_header("Content-Type", "text/html; charset=utf-8")
                self.send_header("Content-Length", str(len(html_bytes)))
                self.end_headers()
                self.wfile.write(html_bytes)
                return
            if not self._check_token(parsed):
                self._send_json({"error": "unauthorized"}, 403)
                return
            if parsed.path == "/api/state":
                qs = urllib.parse.parse_qs(parsed.query)
                since = int((qs.get("since") or ["0"])[0] or "0")
                dir_q = (qs.get("dir") or [""])[0]
                self._send_json(_build_state_payload(since, dir_q))
                return
            self._send_json({"error": "not found"}, 404)

        def do_POST(self) -> None:
            parsed = urllib.parse.urlparse(self.path)
            if not self._check_token(parsed):
                self._send_json({"error": "unauthorized"}, 403)
                return
            data = self._read_json()
            p = parsed.path

            if p == "/api/lang":
                code = str(data.get("lang") or "")
                if code:
                    i18n.set_language(code)
                    ctrl.save_gui_prefs(lang=code)
                    with lock:
                        if not state["busy"]:
                            state["status"] = i18n.t("status_ready")
                self._send_json(_build_state_payload(len(logs)))
            elif p == "/api/pick-dir":
                cur = str(data.get("current") or state["game_dir"])
                chosen = _native_pick_dir(i18n.t("dialog_choose_dir"), cur)
                if chosen:
                    with lock:
                        state["game_dir"] = chosen
                    ctrl.save_gui_prefs(game_dir=pathlib.Path(chosen))
                self._send_json({"path": chosen or ""})
            elif p == "/api/pick-ps1":
                cur = str(data.get("current") or state["game_dir"])
                chosen = _native_pick_ps1(i18n.t("dialog_choose_ps1"), str(pathlib.Path(cur).expanduser().parent))
                if chosen:
                    with lock:
                        state["launcher_ps1"] = chosen
                    ctrl.save_gui_prefs(launcher_ps1=pathlib.Path(chosen))
                self._send_json({"path": chosen or ""})
            elif p == "/api/check-updates":
                _check_updates(silent=False)
                self._send_json({"ok": True})
            elif p == "/api/self-update":
                def _job(log_cb: Callable[[str], None], prog_cb: Callable[[float, str], None]) -> None:
                    prog_cb(0.25, i18n.t("step_self_update"))
                    info = state["update_info"] if isinstance(state.get("update_info"), dict) else None
                    res = ctrl.run_self_update(info, emit_log=log_cb)
                    if res.get("updated"):
                        with lock:
                            state["updated_to_version"] = str(res.get("to_version") or "")
                    prog_cb(1.0, i18n.t("status_done", step=i18n.t("step_self_update")))
                _run_bg(i18n.t("step_self_update"), _job)
                self._send_json({"ok": True})
            elif p == "/api/restart":
                self._send_json({"ok": True})
                threading.Timer(0.3, ctrl.restart_self).start()
            elif p == "/api/install-runner":
                def _job(log_cb: Callable[[str], None], prog_cb: Callable[[float, str], None]) -> None:
                    prog_cb(0.25, i18n.t("step_runner"))
                    ctrl.install_runner_only(force=True, emit_log=log_cb)
                    prog_cb(1.0, i18n.t("status_done", step=i18n.t("step_runner")))
                _run_bg(i18n.t("step_runner"), _job)
                self._send_json({"ok": True})
            elif p == "/api/redeem-invite":
                ps1_s = str(data.get("ps1") or "").strip()
                ps1_p = pathlib.Path(ps1_s).expanduser().resolve() if ps1_s else None
                code = str(data.get("code") or "").strip()
                email = str(data.get("email") or "").strip()
                pw1 = str(data.get("pw1") or "")
                pw2 = str(data.get("pw2") or "")
                if ps1_p is None or not ps1_p.is_file():
                    with lock:
                        state["status"] = i18n.t("err_need_ps1")
                elif not code or not email or not pw1:
                    with lock:
                        state["status"] = i18n.t("err_need_invite")
                elif pw1 != pw2:
                    with lock:
                        state["status"] = i18n.t("err_pw_mismatch")
                else:
                    def _job(log_cb: Callable[[str], None], prog_cb: Callable[[float, str], None]) -> None:
                        prog_cb(0.4, i18n.t("step_invite"))
                        if username_has_digits_or_special(email):
                            log_cb(i18n.t("username_char_warn"))
                        ok, msg = ctrl.redeem_invite(ps1_p, code, email, pw1, log_cb)
                        log_cb(msg)
                        if not ok:
                            raise RuntimeError(msg)
                    _run_bg(i18n.t("step_invite"), _job)
                self._send_json({"ok": True})
            elif p == "/api/install":
                dir_s = str(data.get("dir") or state["game_dir"]).strip()
                ps1_s = str(data.get("ps1") or "").strip()
                email = str(data.get("email") or "").strip()
                pw = str(data.get("pw") or "")
                ps1_p = pathlib.Path(ps1_s).expanduser().resolve() if ps1_s else None
                if ps1_p is None or not ps1_p.is_file():
                    with lock:
                        state["status"] = i18n.t("err_need_ps1")
                elif not email or not pw:
                    with lock:
                        state["status"] = i18n.t("err_need_creds")
                else:
                    inst_dir = pathlib.Path(dir_s or "~/ARES35-Online").expanduser().resolve()
                    runner = str(data.get("runner") or "") or None
                    _run_bg(
                        i18n.t("step_install_all"),
                        lambda log_cb, prog_cb: ctrl.run_full_install(
                            install_dir=inst_dir,
                            ps1_path=ps1_p,
                            email=email,
                            password=pw,
                            explicit_runner=runner,
                            auto_runner=bool(data.get("auto_runner", True)),
                            mode=str(data.get("mode") or "auto"),
                            auto_dxvk=bool(data.get("auto_dxvk", True)),
                            hud=bool(data.get("hud", False)),
                            create_desktop=bool(data.get("desk", True)),
                            create_menu=bool(data.get("menu", True)),
                            emit_log=log_cb,
                            emit_progress=prog_cb,
                        ),
                    )
                self._send_json({"ok": True})
            elif p == "/api/apply-hw":
                dir_s = str(data.get("dir") or state["game_dir"]).strip()
                ps1_s = str(data.get("ps1") or "").strip()
                inst_dir = pathlib.Path(dir_s or "~/ARES35-Online").expanduser().resolve()
                ps1_p = pathlib.Path(ps1_s).expanduser().resolve() if ps1_s and pathlib.Path(ps1_s).expanduser().is_file() else None
                runner_s = str(data.get("runner") or "").strip()
                runner_p = pathlib.Path(runner_s) if runner_s else None

                def _job(log_cb: Callable[[str], None], prog_cb: Callable[[float, str], None]) -> None:
                    prog_cb(0.3, i18n.t("step_hw_only"))
                    ctrl.apply_hardware_and_dxvk(
                        install_dir=inst_dir,
                        ps1_path=ps1_p,
                        runner_path=runner_p,
                        mode=str(data.get("mode") or "auto"),
                        auto_dxvk=bool(data.get("auto_dxvk", True)),
                        hud=bool(data.get("hud", False)),
                        emit_log=log_cb,
                    )
                    prog_cb(1.0, i18n.t("status_done", step=i18n.t("step_hw_only")))

                _run_bg(i18n.t("step_hw_only"), _job)
                self._send_json({"ok": True})
            elif p == "/api/create-shortcut":
                dir_s = str(data.get("dir") or state["game_dir"]).strip()
                ps1_s = str(data.get("ps1") or "").strip()
                inst_dir = pathlib.Path(dir_s or "~/ARES35-Online").expanduser().resolve()
                ps1_p = pathlib.Path(ps1_s).expanduser().resolve() if ps1_s and pathlib.Path(ps1_s).expanduser().is_file() else None
                desk = bool(data.get("desk", True))
                menu = bool(data.get("menu", True))
                if not desk and not menu:
                    with lock:
                        state["status"] = i18n.t("shortcut_none_selected")
                else:
                    paths = create_desktop_shortcuts(inst_dir, create_desktop=desk, create_menu=menu, ps1_path=ps1_p)
                    ctrl.save_gui_prefs(game_dir=inst_dir, launcher_ps1=ps1_p)
                    msg = i18n.t("shortcut_created", paths=", ".join(str(x) for x in paths))
                    _append_log(msg)
                    with lock:
                        state["status"] = msg
                self._send_json({"ok": True})
            elif p == "/api/launch-mods":
                dir_s = str(data.get("dir") or state["game_dir"]).strip()
                ctrl.launch_mod_manager(pathlib.Path(dir_s or "~/ARES35-Online").expanduser().resolve())
                self._send_json({"ok": True})
            elif p == "/api/launch-game":
                dir_s = str(data.get("dir") or state["game_dir"]).strip()
                ps1_s = str(data.get("ps1") or "").strip()
                ps1_p = pathlib.Path(ps1_s).expanduser().resolve() if ps1_s and pathlib.Path(ps1_s).expanduser().is_file() else None
                ctrl.launch_game(pathlib.Path(dir_s or "~/ARES35-Online").expanduser().resolve(), ps1_p)
                self._send_json({"ok": True})
            elif p == "/api/bye":
                dir_s = str(data.get("dir") or "").strip()
                ps1_s = str(data.get("ps1") or "").strip()
                g_p = pathlib.Path(dir_s).expanduser().resolve() if dir_s else None
                ps1_p = pathlib.Path(ps1_s).expanduser().resolve() if ps1_s and pathlib.Path(ps1_s).expanduser().is_file() else None
                ctrl.save_gui_prefs(game_dir=g_p, launcher_ps1=ps1_p, lang=i18n.lang)
                self._send_json({"ok": True})
                threading.Timer(1.2, stop_event.set).start()
            else:
                self._send_json({"error": "not found"}, 404)

    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), _Handler)
    port = int(server.server_address[1])
    srv_thread = threading.Thread(target=server.serve_forever, daemon=True)
    srv_thread.start()

    _check_updates(silent=True)
    url = f"http://127.0.0.1:{port}/"
    launched = ctrl.launcher_mod._launch_browser_app_window(url)
    if launched is not None:
        _proc, browser_name = launched
        print(f"ARES-35 Setup GUI opened in Browser Mode ({browser_name}): {url}")
    else:
        print(f"ARES-35 Setup GUI running at: {url} (open in your browser)")

    try:
        while not stop_event.is_set():
            stop_event.wait(0.3)
    except KeyboardInterrupt:
        pass
    finally:
        try:
            server.shutdown()
            server.server_close()
        except Exception:
            pass
    return 0


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(
        description="ARES-35 Linux – Graphical Setup & Management Assistant (GTK 4 / Tkinter / Browser)"
    )
    parser.add_argument("--dir", default=None, help="Pre-selected ARES-35 game folder")
    parser.add_argument("--lang", default=None, help="Language code (e.g. en, de, or custom file in locales/)")
    parser.add_argument("--tk", action="store_true", help="Force Tkinter fallback instead of GTK 4")
    parser.add_argument("--web", action="store_true", help="Force Browser App-Mode Setup UI (SteamOS / Steam Deck)")
    args = parser.parse_args(argv)

    ctrl = SetupController()
    saved_lang = ctrl.load_gui_prefs().get("lang")
    i18n = I18n(initial_lang=args.lang or saved_lang)
    initial_dir = ctrl.default_game_dir(args.dir)

    if not args.tk and not args.web:
        rc = run_gtk4_gui(ctrl, i18n, initial_dir)
        if rc is not None:
            return rc

    if not args.web:
        rc_tk = run_tk_gui(ctrl, i18n, initial_dir)
        if rc_tk is not None:
            return rc_tk

    return run_web_gui(ctrl, i18n, initial_dir)


if __name__ == "__main__":
    try:
        sys.exit(main())
    except KeyboardInterrupt:
        sys.exit(130)
