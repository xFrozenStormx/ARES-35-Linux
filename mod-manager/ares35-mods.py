#!/usr/bin/env python3
"""
DE: ARES-35 Nativer Linux-Mod-Manager (CLI + GTK-4-GUI)
    Eigenständiger, abhängigkeitsfreier Mod-Manager (Python-3-Stdlib + optional GTK 4)
    für ARES-35 (Firefall Open Beta v0.7.1688) unter Linux.
    Funktionen: .zip-Import (melder_info.ini, Ordner-/Flach-Archive, Windows-Backslashes,
    Quick Guide / README), lokale Bibliothek (<game_dir>/.ares35-mods/), Backup & Konflikt-
    Erkennung, Update-Schutz (reapply), Übernahme manueller Addons, GTK-4-GUI + CLI.

EN: ARES-35 Native Linux Mod Manager (CLI + GTK 4 GUI)
    Standalone, dependency-free (Python 3 stdlib + optional GTK 4) mod manager for
    ARES-35 (Firefall Open Beta v0.7.1688) on Linux.
    Features: .zip import (melder_info.ini, folder/flat archives, Windows backslashes,
    Quick Guide / README), local mod library (<game_dir>/.ares35-mods/), original file
    backup & conflict detection, update-safe re-apply, manual addon adoption, GTK 4 GUI + CLI.
"""

from __future__ import annotations

import argparse
import datetime
import hashlib
import json
import os
import pathlib
import re
import shutil
import subprocess
import sys
import zipfile
from dataclasses import dataclass, field
from typing import Callable, Dict, List, Optional, Set, Tuple

MODS_DIR_NAME = ".ares35-mods"
REGISTRY_VERSION = 1
DEFAULT_ADDON_DEST = "system/gui/components/MainUI/Addons"

GUIDE_FILENAMES = (
    "quick guide.txt",
    "readme.txt",
    "readme.md",
    "discord.txt",
    "instructions.txt",
    "changelog.txt",
)

ROOT_DOC_IGNORE_ON_INSTALL = {
    "quick guide.txt",
    "readme.txt",
    "readme.md",
    "discord.txt",
    "license",
    "license.txt",
    "license.md",
    "changelog.txt",
    "__macosx",
}


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def sha256_file(path: pathlib.Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        while True:
            chunk = f.read(1024 * 256)
            if not chunk:
                break
            h.update(chunk)
    return h.hexdigest()


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def slugify_mod_id(name: str) -> str:
    s = name.strip().lower()
    s = re.sub(r"[^a-z0-9]+", "-", s).strip("-")
    return s or "mod"


def normalize_zip_path(raw: str) -> str:
    p = raw.replace("\\", "/").strip()
    while p.startswith("./"):
        p = p[2:]
    p = p.lstrip("/")
    return p


def is_safe_rel_path(rel: str) -> bool:
    if not rel or "\x00" in rel:
        return False
    norm = normalize_zip_path(rel)
    if not norm or norm.startswith("/"):
        return False
    parts = pathlib.PurePosixPath(norm).parts
    if not parts or any(part in ("..", "") for part in parts):
        return False
    # Block Windows drive letters like C:...
    if ":" in parts[0]:
        return False
    return True


def parse_melder_ini(text: str) -> Dict[str, str]:
    info: Dict[str, str] = {}
    for line in text.splitlines():
        line = line.strip().lstrip("\ufeff")
        if not line or line.startswith("#") or line.startswith(";") or line.startswith("["):
            continue
        if "=" in line:
            k, v = line.split("=", 1)
            key = k.strip().upper()
            val = v.strip()
            if key:
                info[key] = val
    return info


def resolve_melder_dest(dest_raw: str) -> str:
    """
    DE: Löst DEST aus melder_info.ini in einen sicheren relativen Pfad unter game_dir auf.
    EN: Resolve melder_info.ini DEST into a safe relative path under game_dir.
    """
    if not dest_raw:
        return DEFAULT_ADDON_DEST
    cleaned = normalize_zip_path(dest_raw).rstrip("/")
    if not cleaned:
        return DEFAULT_ADDON_DEST
    if not is_safe_rel_path(cleaned):
        return DEFAULT_ADDON_DEST
    lower = cleaned.lower()
    if lower == "system" or lower.startswith("system/"):
        return cleaned
    return f"system/{cleaned}"


def open_in_file_manager(path: pathlib.Path) -> bool:
    path.mkdir(parents=True, exist_ok=True)
    for cmd in (["xdg-open", str(path)], ["gio", "open", str(path)]):
        if shutil.which(cmd[0]):
            try:
                subprocess.Popen(
                    cmd,
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                    start_new_session=True,
                )
                return True
            except Exception:
                pass
    return False


# ---------------------------------------------------------------------------
# Mod Manager Core Engine
# ---------------------------------------------------------------------------

@dataclass
class ModFileEntry:
    src: str      # relative path inside .ares35-mods/library/<mod_id>/
    target: str   # relative path inside <game_dir>/
    sha256: str


@dataclass
class ModRecord:
    id: str
    name: str
    author: str = ""
    version: str = ""
    compatible: str = ""
    url: str = ""
    description: str = ""
    dest: str = DEFAULT_ADDON_DEST
    addon_folder: str = ""
    enabled: bool = False
    source: str = "zip"          # "zip" | "manual"
    source_zip: str = ""
    installed_at: str = ""
    guide_files: List[str] = field(default_factory=list)
    files: List[ModFileEntry] = field(default_factory=list)

    def to_dict(self) -> Dict[str, object]:
        return {
            "id": self.id,
            "name": self.name,
            "author": self.author,
            "version": self.version,
            "compatible": self.compatible,
            "url": self.url,
            "description": self.description,
            "dest": self.dest,
            "addon_folder": self.addon_folder,
            "enabled": self.enabled,
            "source": self.source,
            "source_zip": self.source_zip,
            "installed_at": self.installed_at,
            "guide_files": list(self.guide_files),
            "files": [
                {"src": f.src, "target": f.target, "sha256": f.sha256}
                for f in self.files
            ],
        }

    @classmethod
    def from_dict(cls, data: Dict[str, object]) -> "ModRecord":
        files_raw = data.get("files") or []
        files: List[ModFileEntry] = []
        if isinstance(files_raw, list):
            for item in files_raw:
                if isinstance(item, dict) and item.get("src") and item.get("target"):
                    files.append(
                        ModFileEntry(
                            src=str(item["src"]),
                            target=str(item["target"]),
                            sha256=str(item.get("sha256", "")),
                        )
                    )
        guides_raw = data.get("guide_files") or []
        guides = [str(g) for g in guides_raw] if isinstance(guides_raw, list) else []
        return cls(
            id=str(data.get("id", "")),
            name=str(data.get("name", data.get("id", ""))),
            author=str(data.get("author", "")),
            version=str(data.get("version", "")),
            compatible=str(data.get("compatible", "")),
            url=str(data.get("url", "")),
            description=str(data.get("description", "")),
            dest=str(data.get("dest", DEFAULT_ADDON_DEST)),
            addon_folder=str(data.get("addon_folder", "")),
            enabled=bool(data.get("enabled", False)),
            source=str(data.get("source", "zip")),
            source_zip=str(data.get("source_zip", "")),
            installed_at=str(data.get("installed_at", "")),
            guide_files=guides,
            files=files,
        )


@dataclass
class ManualAddonInfo:
    folder_name: str
    path: pathlib.Path
    file_count: int
    melder_info: Dict[str, str] = field(default_factory=dict)


class ModManager:
    def __init__(self, game_dir: pathlib.Path) -> None:
        self.game_dir = game_dir.expanduser().resolve()
        self.mods_root = self.game_dir / MODS_DIR_NAME
        self.library_dir = self.mods_root / "library"
        self.backups_dir = self.mods_root / "backups"
        self.registry_path = self.mods_root / "registry.json"
        self.addons_dir = self.game_dir / DEFAULT_ADDON_DEST
        self.mods: Dict[str, ModRecord] = {}
        self.backups: Dict[str, Dict[str, str]] = {}
        self.load()

    def _ensure_dirs(self) -> None:
        self.library_dir.mkdir(parents=True, exist_ok=True)
        self.backups_dir.mkdir(parents=True, exist_ok=True)

    def load(self) -> None:
        self.mods = {}
        self.backups = {}
        if not self.registry_path.is_file():
            return
        try:
            raw = json.loads(self.registry_path.read_text(encoding="utf-8"))
        except Exception:
            return
        mods_raw = raw.get("mods")
        if isinstance(mods_raw, dict):
            for mod_id, mdata in mods_raw.items():
                if isinstance(mdata, dict):
                    rec = ModRecord.from_dict(mdata)
                    if not rec.id:
                        rec.id = str(mod_id)
                    self.mods[rec.id] = rec
        backups_raw = raw.get("backups")
        if isinstance(backups_raw, dict):
            for k, v in backups_raw.items():
                if isinstance(v, dict):
                    self.backups[str(k)] = {str(bk): str(bv) for bk, bv in v.items()}

    def save(self) -> None:
        self._ensure_dirs()
        payload = {
            "version": REGISTRY_VERSION,
            "mods": {mid: rec.to_dict() for mid, rec in sorted(self.mods.items())},
            "backups": self.backups,
        }
        tmp = self.registry_path.with_suffix(".json.tmp")
        tmp.write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        os.replace(tmp, self.registry_path)

    def is_valid_game_dir(self) -> bool:
        return (self.game_dir / "system").is_dir()

    def _safe_game_target(self, rel_target: str) -> pathlib.Path:
        if not is_safe_rel_path(rel_target):
            raise ValueError(f"Unsicherer Zielpfad: {rel_target}")
        resolved = (self.game_dir / rel_target).resolve()
        try:
            resolved.relative_to(self.game_dir)
        except ValueError as exc:
            raise ValueError(f"Target path is outside the game directory: {rel_target}") from exc
        return resolved

    def _mod_lib_dir(self, mod_id: str) -> pathlib.Path:
        return self.library_dir / mod_id

    # ------------------------------------------------------------------
    # Conflicts & Backups
    # ------------------------------------------------------------------

    def get_target_owners(self, exclude_mod_id: Optional[str] = None) -> Dict[str, List[str]]:
        """
        DE: Bildet Ziel-Relativpfade auf die Liste der aktivierten Mod-IDs ab, die sie besitzen.
        EN: Map target relpath -> list of enabled mod IDs that own it.
        """
        owners: Dict[str, List[str]] = {}
        for mid, rec in self.mods.items():
            if not rec.enabled or mid == exclude_mod_id:
                continue
            for f in rec.files:
                owners.setdefault(f.target.lower(), []).append(mid)
        return owners

    def check_conflicts(self, mod_id: str) -> Dict[str, List[str]]:
        """
        DE: Gibt {andere_mod_id: [konflikt_pfade]} für eine bestimmte Mod zurück.
        EN: Return {other_mod_id: [conflicting_target_paths]} for a given mod.
        """
        rec = self.mods.get(mod_id)
        if not rec:
            return {}
        owners = self.get_target_owners(exclude_mod_id=mod_id)
        conflicts: Dict[str, List[str]] = {}
        for f in rec.files:
            hit = owners.get(f.target.lower())
            if hit:
                for other_id in hit:
                    conflicts.setdefault(other_id, []).append(f.target)
        return conflicts

    def all_active_conflicts(self) -> Dict[str, Dict[str, List[str]]]:
        """
        DE: Gibt alle Dateikonflikte zwischen derzeit aktivierten Mods zurück.
        EN: Return conflicts among currently enabled mods.
        """
        result: Dict[str, Dict[str, List[str]]] = {}
        for mid, rec in self.mods.items():
            if not rec.enabled:
                continue
            c = self.check_conflicts(mid)
            if c:
                result[mid] = c
        return result

    def _backup_if_original(self, rel_target: str, other_owners: Dict[str, List[str]]) -> bool:
        """
        DE: Sichert eine bestehende Originaldatei, sofern sie nicht von einer anderen aktiven Mod stammt.
        EN: If target exists on disk and isn't owned by another enabled mod, back it up.
        """
        target_path = self._safe_game_target(rel_target)
        if not target_path.is_file():
            return False
        if rel_target in self.backups:
            return False
        if rel_target.lower() in other_owners:
            return False
        self._ensure_dirs()
        b_hash = sha256_file(target_path)
        safe_name = hashlib.sha256(rel_target.lower().encode("utf-8")).hexdigest()[:24] + ".bak"
        b_path = self.backups_dir / safe_name
        shutil.copy2(target_path, b_path)
        self.backups[rel_target] = {
            "backup_file": safe_name,
            "sha256": b_hash,
            "created_at": datetime.datetime.now().isoformat(timespec="seconds"),
        }
        return True

    def _restore_or_delete(self, rel_target: str, remaining_owners: Dict[str, List[str]]) -> None:
        """
        DE: Stellt beim Deaktivieren/Entfernen einer Mod das Backup wieder her oder löscht die Datei.
        EN: When disabling/removing a mod, restore backup or delete file if no other mod owns it.
        """
        target_path = self._safe_game_target(rel_target)
        other_ids = remaining_owners.get(rel_target.lower())
        if other_ids:
            # Another enabled mod still owns this path; re-copy from the last remaining owner
            owner = self.mods[other_ids[-1]]
            for f in owner.files:
                if f.target.lower() == rel_target.lower():
                    src_path = self._mod_lib_dir(owner.id) / f.src
                    if src_path.is_file():
                        target_path.parent.mkdir(parents=True, exist_ok=True)
                        shutil.copy2(src_path, target_path)
                    break
            return

        b_info = self.backups.get(rel_target)
        if b_info:
            b_path = self.backups_dir / b_info["backup_file"]
            if b_path.is_file():
                target_path.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(b_path, target_path)
                b_path.unlink(missing_ok=True)
            self.backups.pop(rel_target, None)
            return

        if target_path.is_file() or target_path.is_symlink():
            target_path.unlink(missing_ok=True)
        # Clean empty parent dirs up to (but not including) Addons or system/
        self._cleanup_empty_parents(target_path.parent)

    def _cleanup_empty_parents(self, directory: pathlib.Path) -> None:
        stop_dirs = {
            self.game_dir.resolve(),
            (self.game_dir / "system").resolve(),
            (self.game_dir / "system" / "gui").resolve(),
            (self.game_dir / "system" / "gui" / "components").resolve(),
            (self.game_dir / "system" / "gui" / "components" / "MainUI").resolve(),
            self.addons_dir.resolve(),
        }
        cur = directory.resolve()
        while cur not in stop_dirs:
            try:
                cur.relative_to(self.game_dir)
            except ValueError:
                break
            if not cur.is_dir():
                break
            try:
                next(cur.iterdir())
                break  # not empty
            except StopIteration:
                try:
                    cur.rmdir()
                except OSError:
                    break
                cur = cur.parent

    # ------------------------------------------------------------------
    # Import ZIP
    # ------------------------------------------------------------------

    def import_zip(self, zip_path: pathlib.Path, enable: bool = True) -> Tuple[ModRecord, Dict[str, List[str]]]:
        """
        DE: Importiert ein Mod-.zip-Archiv in die lokale Bibliothek und aktiviert es optional.
        EN: Import a mod .zip archive into the local library and optionally enable it.
        """
        zip_path = zip_path.expanduser().resolve()
        if not zip_path.is_file():
            raise FileNotFoundError(f"ZIP file not found: {zip_path}")

        with zipfile.ZipFile(zip_path, "r") as zf:
            entries: List[Tuple[str, bytes]] = []
            for info in zf.infolist():
                if info.is_dir():
                    continue
                norm = normalize_zip_path(info.filename)
                if not norm or norm.endswith("/"):
                    continue
                parts = pathlib.PurePosixPath(norm).parts
                if any(p == "__MACOSX" or p.startswith("._") for p in parts):
                    continue
                if not is_safe_rel_path(norm):
                    raise ValueError(f"Unsafe path in ZIP '{zip_path.name}': {info.filename}")
                entries.append((norm, zf.read(info)))

        if not entries:
            raise ValueError(f"ZIP-Archiv ist leer: {zip_path.name}")

        # 1. Find melder_info.ini (at root or 1 level deep)
        melder_info: Dict[str, str] = {}
        for norm, data in entries:
            p = pathlib.PurePosixPath(norm)
            if p.name.lower() == "melder_info.ini" and len(p.parts) <= 2:
                try:
                    text = data.decode("utf-8", errors="replace")
                except Exception:
                    text = ""
                melder_info = parse_melder_ini(text)
                break

        dest = resolve_melder_dest(melder_info.get("DEST", ""))
        is_addon_dest = dest.lower() == DEFAULT_ADDON_DEST.lower()

        # 2. Classify root-level doc files vs actual mod files
        root_doc_entries: List[Tuple[str, bytes]] = []
        mod_entries: List[Tuple[str, bytes]] = []
        for norm, data in entries:
            p = pathlib.PurePosixPath(norm)
            if len(p.parts) == 1 and p.name.lower() in ROOT_DOC_IGNORE_ON_INSTALL:
                root_doc_entries.append((norm, data))
            else:
                mod_entries.append((norm, data))

        if not mod_entries:
            raise ValueError(f"No mod files found in '{zip_path.name}'.")

        # 3. Determine whether archive is folder-wrapped or flat
        top_dirs: Set[str] = set()
        has_root_mod_files = False
        for norm, _ in mod_entries:
            p = pathlib.PurePosixPath(norm)
            if len(p.parts) == 1:
                has_root_mod_files = True
            else:
                top_dirs.add(p.parts[0])

        addon_folder = ""
        wrap_in_subfolder = False

        if is_addon_dest:
            if not has_root_mod_files and len(top_dirs) == 1:
                # Folder-wrapped addon (e.g. Cartographer/Cartographer.lua)
                addon_folder = next(iter(top_dirs))
                wrap_in_subfolder = False
            else:
                # Flat addon at ZIP root (e.g. PrintLink1.0.5.zip -> PrintLink.lua, PrintLink.xml)
                wrap_in_subfolder = True
                # Infer clean folder name from .xml/.lua stem or melder TITLE or zip stem
                inferred = ""
                for norm, _ in mod_entries:
                    p = pathlib.PurePosixPath(norm)
                    if len(p.parts) == 1 and p.suffix.lower() in (".xml", ".lua"):
                        inferred = p.stem
                        break
                if not inferred and melder_info.get("TITLE"):
                    inferred = re.sub(r"[^A-Za-z0-9_! -]+", "", melder_info["TITLE"]).strip()
                if not inferred:
                    inferred = re.sub(r"[-_ ]*v?\d+(\.\d+)*$", "", zip_path.stem).strip() or zip_path.stem
                addon_folder = inferred
        else:
            # Non-Addons DEST (e.g. system/gui/components/MainUI/HUD/...)
            addon_folder = next(iter(top_dirs)) if (not has_root_mod_files and len(top_dirs) == 1) else ""

        # 4. Determine Mod Name & ID
        mod_name = melder_info.get("TITLE") or addon_folder or zip_path.stem
        mod_id = slugify_mod_id(addon_folder or mod_name)

        # If updating an existing mod with the same ID, disable old files first
        was_enabled = False
        if mod_id in self.mods:
            was_enabled = self.mods[mod_id].enabled
            if was_enabled:
                self.disable_mod(mod_id)

        # 5. Extract into .ares35-mods/library/<mod_id>/
        self._ensure_dirs()
        lib_dir = self._mod_lib_dir(mod_id)
        if lib_dir.exists():
            shutil.rmtree(lib_dir)
        lib_dir.mkdir(parents=True, exist_ok=True)

        guide_files: List[str] = []
        file_entries: List[ModFileEntry] = []

        # Save root docs into library (not installed into Addons/ root)
        for norm, data in root_doc_entries:
            out_path = lib_dir / norm
            out_path.parent.mkdir(parents=True, exist_ok=True)
            out_path.write_bytes(data)
            if pathlib.PurePosixPath(norm).name.lower() in GUIDE_FILENAMES:
                guide_files.append(norm)

        # Save mod files into library and compute target paths
        for norm, data in mod_entries:
            src_rel = f"{addon_folder}/{norm}" if wrap_in_subfolder else norm
            out_path = lib_dir / src_rel
            out_path.parent.mkdir(parents=True, exist_ok=True)
            out_path.write_bytes(data)

            if pathlib.PurePosixPath(norm).name.lower() in GUIDE_FILENAMES:
                guide_files.append(src_rel)

            target_rel = f"{dest}/{src_rel}"
            file_entries.append(
                ModFileEntry(
                    src=src_rel,
                    target=target_rel,
                    sha256=sha256_bytes(data),
                )
            )

        rec = ModRecord(
            id=mod_id,
            name=mod_name,
            author=melder_info.get("AUTHOR", ""),
            version=melder_info.get("VERSION", ""),
            compatible=melder_info.get("COMPATIBLE", ""),
            url=melder_info.get("URL", ""),
            description=melder_info.get("DESC", ""),
            dest=dest,
            addon_folder=addon_folder,
            enabled=False,
            source="zip",
            source_zip=zip_path.name,
            installed_at=datetime.datetime.now().isoformat(timespec="seconds"),
            guide_files=guide_files,
            files=file_entries,
        )
        self.mods[mod_id] = rec
        self.save()

        conflicts: Dict[str, List[str]] = {}
        if enable or was_enabled:
            conflicts = self.enable_mod(mod_id)

        return self.mods[mod_id], conflicts

    # ------------------------------------------------------------------
    # Enable / Disable / Remove
    # ------------------------------------------------------------------

    def enable_mod(self, mod_id: str) -> Dict[str, List[str]]:
        rec = self.mods.get(mod_id)
        if not rec:
            raise KeyError(f"Mod not found: {mod_id}")

        conflicts = self.check_conflicts(mod_id)
        other_owners = self.get_target_owners(exclude_mod_id=mod_id)
        lib_dir = self._mod_lib_dir(mod_id)

        for f in rec.files:
            src_path = lib_dir / f.src
            if not src_path.is_file():
                raise FileNotFoundError(f"Library file missing for {rec.name}: {src_path}")
            self._backup_if_original(f.target, other_owners)
            target_path = self._safe_game_target(f.target)
            target_path.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(src_path, target_path)

        rec.enabled = True
        self.save()
        return conflicts

    def disable_mod(self, mod_id: str) -> None:
        rec = self.mods.get(mod_id)
        if not rec:
            raise KeyError(f"Mod not found: {mod_id}")
        if not rec.enabled:
            return

        remaining_owners = self.get_target_owners(exclude_mod_id=mod_id)
        for f in rec.files:
            self._restore_or_delete(f.target, remaining_owners)

        rec.enabled = False
        self.save()

    def remove_mod(self, mod_id: str) -> None:
        rec = self.mods.get(mod_id)
        if not rec:
            raise KeyError(f"Mod not found: {mod_id}")
        if rec.enabled:
            self.disable_mod(mod_id)
        lib_dir = self._mod_lib_dir(mod_id)
        if lib_dir.exists():
            shutil.rmtree(lib_dir)
        self.mods.pop(mod_id, None)
        self.save()

    # ------------------------------------------------------------------
    # Update-Safe Re-Apply
    # ------------------------------------------------------------------

    def reapply_enabled_mods(self) -> Dict[str, object]:
        """
        DE: Prüft alle aktivierten Mods nach einem Spiel-Update/-Verify:
            - Wurde eine gesicherte Originaldatei aktualisiert, wird das Backup zuerst erneuert.
            - Fehlende oder geänderte Mod-Dateien werden aus der Bibliothek wiederhergestellt.
        EN: Verify all enabled mods after a game update/verify.
            - If a game update overwrote a backed-up official file, refresh the backup
              with the new official file before re-applying the mod.
            - Restore any missing/changed mod files from the library.
        """
        reapplied_mods: List[str] = []
        restored_files = 0
        refreshed_backups = 0

        for mid, rec in sorted(self.mods.items()):
            if not rec.enabled:
                continue
            lib_dir = self._mod_lib_dir(mid)
            mod_touched = False
            for f in rec.files:
                src_path = lib_dir / f.src
                if not src_path.is_file():
                    continue
                target_path = self._safe_game_target(f.target)
                needs_copy = False
                if not target_path.is_file():
                    needs_copy = True
                else:
                    cur_sha = sha256_file(target_path)
                    if cur_sha != f.sha256:
                        # Target differs from mod file (e.g. game update wrote a new official file)
                        if f.target in self.backups:
                            b_info = self.backups[f.target]
                            b_path = self.backups_dir / b_info["backup_file"]
                            shutil.copy2(target_path, b_path)
                            b_info["sha256"] = cur_sha
                            b_info["created_at"] = datetime.datetime.now().isoformat(timespec="seconds")
                            refreshed_backups += 1
                        needs_copy = True
                if needs_copy:
                    target_path.parent.mkdir(parents=True, exist_ok=True)
                    shutil.copy2(src_path, target_path)
                    restored_files += 1
                    mod_touched = True
            if mod_touched:
                reapplied_mods.append(rec.name)

        if refreshed_backups > 0:
            self.save()

        return {
            "enabled_count": sum(1 for m in self.mods.values() if m.enabled),
            "reapplied_mods": reapplied_mods,
            "restored_files": restored_files,
            "refreshed_backups": refreshed_backups,
        }

    # ------------------------------------------------------------------
    # Manual Addon Detection & Adoption
    # ------------------------------------------------------------------

    def scan_manual_addons(self) -> List[ManualAddonInfo]:
        """
        DE: Findet Ordner in system/gui/components/MainUI/Addons, die noch nicht in der Registry erfasst sind.
        EN: Find directories in system/gui/components/MainUI/Addons not tracked by registry.
        """
        if not self.addons_dir.is_dir():
            return []

        tracked_folders: Set[str] = set()
        for rec in self.mods.values():
            if rec.dest.lower() == DEFAULT_ADDON_DEST.lower() and rec.addon_folder:
                tracked_folders.add(rec.addon_folder.lower())
            for f in rec.files:
                prefix = DEFAULT_ADDON_DEST.lower() + "/"
                if f.target.lower().startswith(prefix):
                    rest = f.target[len(prefix):]
                    top = rest.split("/", 1)[0]
                    if top:
                        tracked_folders.add(top.lower())

        found: List[ManualAddonInfo] = []
        for child in sorted(self.addons_dir.iterdir(), key=lambda p: p.name.lower()):
            if not child.is_dir() or child.name.startswith("."):
                continue
            if child.name.lower() in tracked_folders:
                continue
            files = [p for p in child.rglob("*") if p.is_file()]
            if not files:
                continue
            minfo: Dict[str, str] = {}
            for p in child.iterdir():
                if p.is_file() and p.name.lower() == "melder_info.ini":
                    minfo = parse_melder_ini(p.read_text(encoding="utf-8", errors="replace"))
                    break
            found.append(
                ManualAddonInfo(
                    folder_name=child.name,
                    path=child,
                    file_count=len(files),
                    melder_info=minfo,
                )
            )
        return found

    def adopt_manual_addon(self, folder_name: str) -> ModRecord:
        """
        DE: Kopiert einen manuell installierten Addon-Ordner aus Addons/ in die Bibliothek und aktiviert ihn.
        EN: Copy an untracked addon folder from Addons/ into the library and track it as enabled.
        """
        addon_path = self.addons_dir / folder_name
        if not addon_path.is_dir():
            raise FileNotFoundError(f"Manual addon folder not found: {addon_path}")

        minfo: Dict[str, str] = {}
        for p in addon_path.iterdir():
            if p.is_file() and p.name.lower() == "melder_info.ini":
                minfo = parse_melder_ini(p.read_text(encoding="utf-8", errors="replace"))
                break

        mod_name = minfo.get("TITLE") or folder_name
        mod_id = slugify_mod_id(folder_name)
        if mod_id in self.mods:
            raise ValueError(f"Mod-ID '{mod_id}' wird bereits verwaltet.")

        self._ensure_dirs()
        lib_dir = self._mod_lib_dir(mod_id)
        if lib_dir.exists():
            shutil.rmtree(lib_dir)
        lib_dir.mkdir(parents=True, exist_ok=True)

        file_entries: List[ModFileEntry] = []
        guide_files: List[str] = []
        for p in sorted(addon_path.rglob("*")):
            if not p.is_file():
                continue
            rel_in_addon = p.relative_to(addon_path).as_posix()
            src_rel = f"{folder_name}/{rel_in_addon}"
            out_path = lib_dir / src_rel
            out_path.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(p, out_path)
            if p.name.lower() in GUIDE_FILENAMES:
                guide_files.append(src_rel)
            file_entries.append(
                ModFileEntry(
                    src=src_rel,
                    target=f"{DEFAULT_ADDON_DEST}/{src_rel}",
                    sha256=sha256_file(p),
                )
            )

        rec = ModRecord(
            id=mod_id,
            name=mod_name,
            author=minfo.get("AUTHOR", ""),
            version=minfo.get("VERSION", ""),
            compatible=minfo.get("COMPATIBLE", ""),
            url=minfo.get("URL", ""),
            description=minfo.get("DESC", ""),
            dest=DEFAULT_ADDON_DEST,
            addon_folder=folder_name,
            enabled=True,
            source="manual",
            source_zip="",
            installed_at=datetime.datetime.now().isoformat(timespec="seconds"),
            guide_files=guide_files,
            files=file_entries,
        )
        self.mods[mod_id] = rec
        self.save()
        return rec

    # ------------------------------------------------------------------
    # Guides / README
    # ------------------------------------------------------------------

    def read_guides(self, mod_id: str) -> List[Tuple[str, str]]:
        rec = self.mods.get(mod_id)
        if not rec:
            return []
        lib_dir = self._mod_lib_dir(mod_id)
        results: List[Tuple[str, str]] = []
        for rel in rec.guide_files:
            p = lib_dir / rel
            if p.is_file():
                try:
                    txt = p.read_text(encoding="utf-8", errors="replace").lstrip("\ufeff").strip()
                except Exception:
                    continue
                if txt:
                    results.append((rel, txt))
        return results

    def enabled_count(self) -> int:
        return sum(1 for m in self.mods.values() if m.enabled)


# ---------------------------------------------------------------------------
# Native GTK 4 Mod-Manager GUI
# ---------------------------------------------------------------------------

MODS_CSS = """
window.a35-mods-win {
    background-color: #0e141b;
    color: #e6edf3;
}
headerbar.a35-header {
    background-color: #141d27;
    color: #e6edf3;
    border-bottom: 1px solid #243447;
}
.a35-banner {
    background-color: #141d27;
    border-bottom: 1px solid #243447;
    padding: 8px 14px;
}
.a35-conflict-banner {
    background-color: #3a1d1d;
    color: #ffb4b4;
    border-bottom: 1px solid #7f2d2d;
    padding: 8px 14px;
}
.a35-badge-on {
    background-color: #1b4d2e;
    color: #8ce99a;
    border-radius: 6px;
    padding: 2px 7px;
    font-size: 11px;
    font-weight: 700;
}
.a35-badge-off {
    background-color: #27313d;
    color: #9aa7b5;
    border-radius: 6px;
    padding: 2px 7px;
    font-size: 11px;
    font-weight: 700;
}
.a35-badge-manual {
    background-color: #3b2f16;
    color: #ffd479;
    border-radius: 6px;
    padding: 2px 7px;
    font-size: 11px;
    font-weight: 700;
}
.a35-badge-warn {
    background-color: #5c1f1f;
    color: #ff9c9c;
    border-radius: 6px;
    padding: 2px 7px;
    font-size: 11px;
    font-weight: 700;
}
.a35-detail-card {
    background-color: #131c26;
    border: 1px solid #243447;
    border-radius: 8px;
    padding: 14px;
}
.a35-guide-box {
    background-color: #0b1016;
    border: 1px solid #243447;
    border-radius: 6px;
    padding: 10px;
    font-family: monospace;
}
.a35-dim {
    color: #8b9bb0;
    font-size: 12px;
}
.a35-title {
    font-size: 16px;
    font-weight: 700;
}
"""


def _load_gtk4():
    import gi  # type: ignore

    gi.require_version("Gtk", "4.0")
    gi.require_version("Gdk", "4.0")
    from gi.repository import Gdk, Gio, GLib, Gtk, Pango  # type: ignore

    return Gdk, Gio, GLib, Gtk, Pango


def open_mods_window(
    game_dir: pathlib.Path,
    application=None,
    parent=None,
    on_change: Optional[Callable[[int], None]] = None,
):
    """
    DE: Erstellt und öffnet das native GTK-4-Mod-Manager-Fenster (eigenständig oder aus ares35-linux.py).
    EN: Create and present the native GTK 4 Mod-Manager window.
        Can be attached to an existing Gtk.Application (e.g. ares35-linux.py launcher)
        or run standalone. Returns the Gtk.Window instance.
    """
    Gdk, Gio, GLib, Gtk, Pango = _load_gtk4()

    # Apply CSS once per display
    display = Gdk.Display.get_default()
    if display is not None:
        provider = Gtk.CssProvider()
        provider.load_from_data(MODS_CSS.encode("utf-8"))
        Gtk.StyleContext.add_provider_for_display(
            display, provider, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION
        )

    mgr = ModManager(game_dir)

    if application is not None:
        win = Gtk.ApplicationWindow(application=application)
    else:
        win = Gtk.Window()
    win.add_css_class("a35-mods-win")
    win.set_title("ARES-35 Mod Manager")
    win.set_default_size(940, 620)
    if parent is not None:
        win.set_transient_for(parent)

    state: Dict[str, object] = {
        "selected_kind": None,   # "managed" | "manual"
        "selected_id": None,
        "manual_map": {},
        "suppress_toggle": False,
    }

    # --- HeaderBar ---
    header = Gtk.HeaderBar()
    header.add_css_class("a35-header")
    title_lbl = Gtk.Label(label="ARES-35 Mod Manager")
    title_lbl.add_css_class("a35-title")
    header.set_title_widget(title_lbl)

    btn_add = Gtk.Button(label="+ Add Mod(s)")
    btn_add.add_css_class("suggested-action")
    header.pack_start(btn_add)

    btn_scan = Gtk.Button(label="Scan")
    btn_scan.set_tooltip_text("Scan Addons folder for manually installed mods & sync")
    header.pack_start(btn_scan)

    btn_folder = Gtk.Button(label="Addons Folder")
    btn_folder.set_tooltip_text("Open system/gui/components/MainUI/Addons in file manager")
    header.pack_end(btn_folder)

    btn_dir = Gtk.Button(label="Game Folder…")
    btn_dir.set_tooltip_text("Select a different ARES-35 game folder")
    header.pack_end(btn_dir)

    win.set_titlebar(header)

    # --- Main Layout ---
    root_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=0)

    # Status banner
    banner_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=12)
    banner_box.add_css_class("a35-banner")
    lbl_status = Gtk.Label(xalign=0.0)
    lbl_status.set_hexpand(True)
    lbl_status.set_ellipsize(Pango.EllipsizeMode.MIDDLE)
    banner_box.append(lbl_status)
    lbl_counts = Gtk.Label(xalign=1.0)
    lbl_counts.add_css_class("a35-dim")
    banner_box.append(lbl_counts)
    root_box.append(banner_box)

    # Conflict banner (hidden when no conflicts)
    conflict_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
    conflict_box.add_css_class("a35-conflict-banner")
    lbl_conflict = Gtk.Label(xalign=0.0)
    lbl_conflict.set_wrap(True)
    lbl_conflict.set_hexpand(True)
    conflict_box.append(lbl_conflict)
    conflict_box.set_visible(False)
    root_box.append(conflict_box)

    # Toast / feedback label
    msg_bar = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
    msg_bar.set_margin_start(14)
    msg_bar.set_margin_end(14)
    msg_bar.set_margin_top(6)
    msg_bar.set_margin_bottom(2)
    lbl_msg = Gtk.Label(xalign=0.0)
    lbl_msg.set_wrap(True)
    lbl_msg.set_hexpand(True)
    lbl_msg.add_css_class("a35-dim")
    msg_bar.append(lbl_msg)
    msg_bar.set_visible(False)
    root_box.append(msg_bar)

    def set_feedback(text: str) -> None:
        lbl_msg.set_text(text)
        msg_bar.set_visible(bool(text))

    # Split Paned: Left mod list, Right details + guide
    paned = Gtk.Paned(orientation=Gtk.Orientation.HORIZONTAL)
    paned.set_vexpand(True)
    paned.set_hexpand(True)
    paned.set_position(390)

    # Left: Scrollable ListBox
    left_scroll = Gtk.ScrolledWindow()
    left_scroll.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
    left_scroll.set_min_content_width(300)
    listbox = Gtk.ListBox()
    listbox.set_selection_mode(Gtk.SelectionMode.SINGLE)
    left_scroll.set_child(listbox)
    paned.set_start_child(left_scroll)

    # Right: Details + Guide
    right_scroll = Gtk.ScrolledWindow()
    right_scroll.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
    detail_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12)
    detail_box.set_margin_top(14)
    detail_box.set_margin_bottom(14)
    detail_box.set_margin_start(14)
    detail_box.set_margin_end(14)
    right_scroll.set_child(detail_box)
    paned.set_end_child(right_scroll)

    root_box.append(paned)
    win.set_child(root_box)

    def _notify_change() -> None:
        if on_change is not None:
            try:
                on_change(mgr.enabled_count())
            except Exception:
                pass

    def _clear_box(box) -> None:
        child = box.get_first_child()
        while child is not None:
            nxt = child.get_next_sibling()
            box.remove(child)
            child = nxt

    def render_details() -> None:
        _clear_box(detail_box)
        kind = state.get("selected_kind")
        sid = state.get("selected_id")

        if not kind or not sid:
            empty = Gtk.Label(
                label=(
                    "Select a mod on the left or click '+ Add Mod(s)' above\n"
                    "to import one or more .zip archives.\n\n"
                    "Tip: After enabling mods, run /reloadui in-game if needed."
                )
            )
            empty.add_css_class("a35-dim")
            empty.set_justify(Gtk.Justification.CENTER)
            empty.set_vexpand(True)
            detail_box.append(empty)
            return

        card = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        card.add_css_class("a35-detail-card")

        if kind == "manual":
            manual_map: Dict[str, ManualAddonInfo] = state["manual_map"]  # type: ignore
            info = manual_map.get(str(sid))
            if not info:
                return
            t = Gtk.Label(label=info.melder_info.get("TITLE") or info.folder_name, xalign=0.0)
            t.add_css_class("a35-title")
            card.append(t)

            meta = (
                f"Status: Manually installed (unmanaged)\n"
                f"Folder: {DEFAULT_ADDON_DEST}/{info.folder_name}\n"
                f"Files: {info.file_count}"
            )
            if info.melder_info.get("AUTHOR"):
                meta += f"\nAuthor: {info.melder_info['AUTHOR']}"
            if info.melder_info.get("VERSION"):
                meta += f"\nVersion: {info.melder_info['VERSION']}"
            ml = Gtk.Label(label=meta, xalign=0.0)
            ml.set_wrap(True)
            ml.set_selectable(True)
            ml.add_css_class("a35-dim")
            card.append(ml)

            btn_adopt = Gtk.Button(label="Adopt into Mod Manager")
            btn_adopt.add_css_class("suggested-action")

            def _on_adopt(_btn) -> None:
                try:
                    rec = mgr.adopt_manual_addon(info.folder_name)
                    state["selected_kind"] = "managed"
                    state["selected_id"] = rec.id
                    set_feedback(f"Adopted manual addon '{rec.name}'.")
                    refresh_all()
                    _notify_change()
                except Exception as exc:
                    set_feedback(f"Failed to adopt: {exc}")

            btn_adopt.connect("clicked", _on_adopt)
            card.append(btn_adopt)
            detail_box.append(card)
            return

        # Managed mod
        rec = mgr.mods.get(str(sid))
        if not rec:
            return

        top_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        t = Gtk.Label(label=rec.name, xalign=0.0)
        t.add_css_class("a35-title")
        t.set_hexpand(True)
        top_row.append(t)

        badge = Gtk.Label(label="ENABLED" if rec.enabled else "DISABLED")
        badge.add_css_class("a35-badge-on" if rec.enabled else "a35-badge-off")
        top_row.append(badge)
        card.append(top_row)

        if rec.description:
            dl = Gtk.Label(label=rec.description, xalign=0.0)
            dl.set_wrap(True)
            dl.set_selectable(True)
            card.append(dl)

        meta_lines = []
        if rec.version:
            meta_lines.append(f"Version: {rec.version}")
        if rec.author:
            meta_lines.append(f"Author: {rec.author}")
        if rec.compatible:
            meta_lines.append(f"Compatible: {rec.compatible}")
        meta_lines.append(f"Target: {rec.dest}" + (f"/{rec.addon_folder}" if rec.addon_folder else ""))
        meta_lines.append(f"Files: {len(rec.files)}")
        if rec.source_zip:
            meta_lines.append(f"Source: {rec.source_zip}")
        if rec.installed_at:
            meta_lines.append(f"Imported: {rec.installed_at}")

        ml = Gtk.Label(label="\n".join(meta_lines), xalign=0.0)
        ml.set_wrap(True)
        ml.set_selectable(True)
        ml.add_css_class("a35-dim")
        card.append(ml)

        # Conflicts for this mod
        conflicts = mgr.check_conflicts(rec.id)
        if conflicts:
            clines = ["File conflicts with other enabled mods:"]
            for other_id, paths in conflicts.items():
                other_name = mgr.mods[other_id].name if other_id in mgr.mods else other_id
                clines.append(f"  • {other_name}: {', '.join(paths[:3])}" + (" …" if len(paths) > 3 else ""))
            clbl = Gtk.Label(label="\n".join(clines), xalign=0.0)
            clbl.set_wrap(True)
            clbl.add_css_class("a35-badge-warn")
            card.append(clbl)

        # Action buttons
        act_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        btn_toggle = Gtk.Button(label="Disable" if rec.enabled else "Enable")
        if not rec.enabled:
            btn_toggle.add_css_class("suggested-action")

        def _on_toggle_btn(_btn) -> None:
            try:
                if rec.enabled:
                    mgr.disable_mod(rec.id)
                    set_feedback(f"Disabled '{rec.name}' (original files restored if backed up).")
                else:
                    c = mgr.enable_mod(rec.id)
                    if c:
                        set_feedback(f"Enabled '{rec.name}' — Warning: conflicts with {len(c)} mod(s)!")
                    else:
                        set_feedback(f"Enabled '{rec.name}'.")
                refresh_all()
                _notify_change()
            except Exception as exc:
                set_feedback(f"Error: {exc}")

        btn_toggle.connect("clicked", _on_toggle_btn)
        act_row.append(btn_toggle)

        btn_remove = Gtk.Button(label="Remove")
        btn_remove.add_css_class("destructive-action")

        def _on_remove(_btn) -> None:
            try:
                name = rec.name
                mgr.remove_mod(rec.id)
                state["selected_kind"] = None
                state["selected_id"] = None
                set_feedback(f"Completely removed '{name}'.")
                refresh_all()
                _notify_change()
            except Exception as exc:
                set_feedback(f"Failed to remove: {exc}")

        btn_remove.connect("clicked", _on_remove)
        act_row.append(btn_remove)
        card.append(act_row)
        detail_box.append(card)

        # Quick-Guide / README section
        guides = mgr.read_guides(rec.id)
        if guides:
            g_title = Gtk.Label(label="Quick-Guide / README", xalign=0.0)
            g_title.add_css_class("a35-title")
            detail_box.append(g_title)
            for fname, text in guides:
                g_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
                g_box.add_css_class("a35-guide-box")
                fl = Gtk.Label(label=fname, xalign=0.0)
                fl.add_css_class("a35-dim")
                g_box.append(fl)
                tl = Gtk.Label(label=text, xalign=0.0)
                tl.set_wrap(True)
                tl.set_selectable(True)
                g_box.append(tl)
                detail_box.append(g_box)

        # File list expander
        exp = Gtk.Expander(label=f"Installed Files ({len(rec.files)})")
        files_text = "\n".join(f.target for f in rec.files)
        flbl = Gtk.Label(label=files_text, xalign=0.0)
        flbl.set_wrap(True)
        flbl.set_selectable(True)
        flbl.add_css_class("a35-dim")
        exp.set_child(flbl)
        detail_box.append(exp)

    def refresh_all() -> None:
        mgr.load()
        manuals = mgr.scan_manual_addons()
        state["manual_map"] = {m.folder_name: m for m in manuals}

        # Banner
        valid_tag = "" if mgr.is_valid_game_dir() else "  [⚠ no system/ folder found]"
        lbl_status.set_text(f"Game folder: {mgr.game_dir}{valid_tag}")
        en = mgr.enabled_count()
        tot = len(mgr.mods)
        extra = f" · {len(manuals)} manual" if manuals else ""
        lbl_counts.set_text(f"{en} / {tot} enabled{extra}")

        # Conflicts banner
        all_c = mgr.all_active_conflicts()
        if all_c:
            names = ", ".join(mgr.mods[m].name for m in all_c if m in mgr.mods)
            lbl_conflict.set_text(f"⚠ File conflict detected between enabled mods: {names}")
            conflict_box.set_visible(True)
        else:
            conflict_box.set_visible(False)

        # Rebuild listbox
        state["suppress_toggle"] = True
        row = listbox.get_first_child()
        while row is not None:
            nxt = row.get_next_sibling()
            listbox.remove(row)
            row = nxt

        selected_row = None

        for mid, rec in sorted(mgr.mods.items(), key=lambda kv: kv[1].name.lower()):
            lrow = Gtk.ListBoxRow()
            lrow._a35_kind = "managed"  # type: ignore
            lrow._a35_id = mid          # type: ignore

            hbox = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
            hbox.set_margin_top(8)
            hbox.set_margin_bottom(8)
            hbox.set_margin_start(10)
            hbox.set_margin_end(10)

            sw = Gtk.Switch()
            sw.set_active(rec.enabled)
            sw.set_valign(Gtk.Align.CENTER)

            def _make_switch_cb(mod_id_local: str):
                def _on_sw(switch, _pspec) -> None:
                    if state.get("suppress_toggle"):
                        return
                    want = switch.get_active()
                    try:
                        if want:
                            c = mgr.enable_mod(mod_id_local)
                            if c:
                                set_feedback(f"Enabled '{mgr.mods[mod_id_local].name}' (conflict detected!).")
                            else:
                                set_feedback(f"Enabled '{mgr.mods[mod_id_local].name}'.")
                        else:
                            mgr.disable_mod(mod_id_local)
                            set_feedback(f"Disabled '{mgr.mods[mod_id_local].name}'.")
                        state["selected_kind"] = "managed"
                        state["selected_id"] = mod_id_local
                        GLib.idle_add(refresh_all)
                        _notify_change()
                    except Exception as exc:
                        set_feedback(f"Error: {exc}")
                        GLib.idle_add(refresh_all)

                return _on_sw

            sw.connect("notify::active", _make_switch_cb(mid))
            hbox.append(sw)

            vbox = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
            vbox.set_hexpand(True)
            name_lbl = Gtk.Label(label=rec.name, xalign=0.0)
            name_lbl.set_ellipsize(Pango.EllipsizeMode.END)
            vbox.append(name_lbl)

            sub_parts = []
            if rec.version:
                sub_parts.append(f"v{rec.version}")
            if rec.author:
                sub_parts.append(rec.author)
            sub_parts.append(f"{len(rec.files)} files")
            sub_lbl = Gtk.Label(label=" · ".join(sub_parts), xalign=0.0)
            sub_lbl.add_css_class("a35-dim")
            sub_lbl.set_ellipsize(Pango.EllipsizeMode.END)
            vbox.append(sub_lbl)
            hbox.append(vbox)

            if rec.enabled and mid in all_c:
                wb = Gtk.Label(label="CONFLICT")
                wb.add_css_class("a35-badge-warn")
                wb.set_valign(Gtk.Align.CENTER)
                hbox.append(wb)

            lrow.set_child(hbox)
            listbox.append(lrow)
            if state.get("selected_kind") == "managed" and state.get("selected_id") == mid:
                selected_row = lrow

        for m in manuals:
            lrow = Gtk.ListBoxRow()
            lrow._a35_kind = "manual"       # type: ignore
            lrow._a35_id = m.folder_name    # type: ignore

            hbox = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
            hbox.set_margin_top(8)
            hbox.set_margin_bottom(8)
            hbox.set_margin_start(10)
            hbox.set_margin_end(10)

            vbox = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
            vbox.set_hexpand(True)
            nl = Gtk.Label(label=m.melder_info.get("TITLE") or m.folder_name, xalign=0.0)
            vbox.append(nl)
            sl = Gtk.Label(label=f"Manual in Addons folder · {m.file_count} files", xalign=0.0)
            sl.add_css_class("a35-dim")
            vbox.append(sl)
            hbox.append(vbox)

            mb = Gtk.Label(label="MANUAL")
            mb.add_css_class("a35-badge-manual")
            mb.set_valign(Gtk.Align.CENTER)
            hbox.append(mb)

            lrow.set_child(hbox)
            listbox.append(lrow)
            if state.get("selected_kind") == "manual" and state.get("selected_id") == m.folder_name:
                selected_row = lrow

        state["suppress_toggle"] = False

        if selected_row is not None:
            listbox.select_row(selected_row)
        render_details()

    def _on_row_selected(_lb, row) -> None:
        if row is None:
            return
        state["selected_kind"] = getattr(row, "_a35_kind", None)
        state["selected_id"] = getattr(row, "_a35_id", None)
        render_details()

    listbox.connect("row-selected", _on_row_selected)

    # --- HeaderBar Button Callbacks ---
    def _on_add_clicked(_btn) -> None:
        dialog = Gtk.FileDialog()
        dialog.set_title("Select Mod ZIP(s)")
        ff = Gtk.FileFilter()
        ff.set_name("Mod Archives (*.zip)")
        ff.add_pattern("*.zip")
        ff.add_pattern("*.ZIP")
        filters = Gio.ListStore.new(Gtk.FileFilter)
        filters.append(ff)
        dialog.set_filters(filters)

        dl_dir = pathlib.Path.home() / "Downloads"
        if dl_dir.is_dir():
            dialog.set_initial_folder(Gio.File.new_for_path(str(dl_dir)))

        def _on_done(dlg, res) -> None:
            try:
                files_model = dlg.open_multiple_finish(res)
            except Exception:
                return
            imported: List[str] = []
            errors: List[str] = []
            last_id = None
            n = files_model.get_n_items()
            for i in range(n):
                gfile = files_model.get_item(i)
                fpath = gfile.get_path() if gfile else None
                if not fpath:
                    continue
                try:
                    rec, _c = mgr.import_zip(pathlib.Path(fpath), enable=True)
                    imported.append(rec.name)
                    last_id = rec.id
                except Exception as exc:
                    errors.append(f"{pathlib.Path(fpath).name}: {exc}")
            if last_id:
                state["selected_kind"] = "managed"
                state["selected_id"] = last_id
            parts = []
            if imported:
                parts.append(f"Imported & enabled: {', '.join(imported)}")
            if errors:
                parts.append(f"Error: {'; '.join(errors)}")
            set_feedback(" | ".join(parts))
            refresh_all()
            _notify_change()

        dialog.open_multiple(win, None, _on_done)

    btn_add.connect("clicked", _on_add_clicked)

    def _on_scan_clicked(_btn) -> None:
        res = mgr.reapply_enabled_mods()
        manuals = mgr.scan_manual_addons()
        msg = f"Scan complete ({res['enabled_count']} enabled"
        if res["restored_files"]:
            msg += f", {res['restored_files']} file(s) restored"
        if manuals:
            msg += f", {len(manuals)} manual addon(s) found"
        msg += ")."
        set_feedback(msg)
        refresh_all()
        _notify_change()

    btn_scan.connect("clicked", _on_scan_clicked)

    def _on_folder_clicked(_btn) -> None:
        if not open_in_file_manager(mgr.addons_dir):
            set_feedback(f"Addons folder: {mgr.addons_dir}")

    btn_folder.connect("clicked", _on_folder_clicked)

    def _on_dir_clicked(_btn) -> None:
        dialog = Gtk.FileDialog()
        dialog.set_title("Select ARES-35 Game Folder")
        if mgr.game_dir.is_dir():
            dialog.set_initial_folder(Gio.File.new_for_path(str(mgr.game_dir)))

        def _on_done(dlg, res) -> None:
            try:
                folder = dlg.select_folder_finish(res)
            except Exception:
                return
            if folder and folder.get_path():
                nonlocal mgr
                mgr = ModManager(pathlib.Path(folder.get_path()))
                state["selected_kind"] = None
                state["selected_id"] = None
                set_feedback(f"Switched game folder: {mgr.game_dir}")
                refresh_all()
                _notify_change()

        dialog.select_folder(win, None, _on_done)

    btn_dir.connect("clicked", _on_dir_clicked)

    refresh_all()
    win.present()
    return win


def run_mods_gui(game_dir: pathlib.Path) -> int:
    """
    DE: Startet den GTK-4-Mod-Manager als eigenständige Anwendung.
    EN: Run the GTK 4 Mod-Manager as a standalone application.
    """
    try:
        _Gdk, Gio, _GLib, Gtk, _Pango = _load_gtk4()
        if not Gtk.init_check():
            raise RuntimeError("Could not initialize GTK 4 (no display?).")
    except Exception as exc:
        print(f"GTK 4 GUI unavailable ({exc}). Use CLI commands instead (e.g. --help).", file=sys.stderr)
        return 1

    app = Gtk.Application(application_id=None, flags=Gio.ApplicationFlags.NON_UNIQUE)

    def _on_activate(application) -> None:
        open_mods_window(game_dir, application=application)

    app.connect("activate", _on_activate)
    return int(app.run([]))


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------

def _detect_default_game_dir() -> pathlib.Path:
    """
    DE: Versucht ARES35-Online automatisch zu finden, falls --dir nicht angegeben wurde.
    EN: Try to find ARES35-Online automatically if --dir is not specified.
    """
    candidates = [
        pathlib.Path.cwd(),
        pathlib.Path.cwd() / "ARES35-Online",
        pathlib.Path.cwd().parent / "ARES35-Online",
        pathlib.Path(__file__).resolve().parent.parent / "ARES35-Online",
        pathlib.Path(__file__).resolve().parent.parent.parent / "ARES35-Online",
        pathlib.Path.home() / "ARES35-Online",
    ]
    for c in candidates:
        if (c / "system" / "bin" / "FirefallClient.exe").is_file():
            return c.resolve()
    return (pathlib.Path.cwd() / "ARES35-Online").resolve()


def _print_mod_list(mgr: ModManager) -> None:
    print(f"Game folder: {mgr.game_dir}")
    print(f"Addons     : {mgr.addons_dir}")
    if not mgr.mods:
        print("No managed mods installed.")
    else:
        conflicts = mgr.all_active_conflicts()
        print(f"\nManaged mods ({mgr.enabled_count()}/{len(mgr.mods)} enabled):")
        for mid, rec in sorted(mgr.mods.items(), key=lambda kv: kv[1].name.lower()):
            status = "ENABLED " if rec.enabled else "DISABLED"
            ver = f" v{rec.version}" if rec.version else ""
            auth = f" ({rec.author})" if rec.author else ""
            warn = " [CONFLICT!]" if (rec.enabled and mid in conflicts) else ""
            print(f"  [{status}] {rec.id:22s} | {rec.name}{ver}{auth} — {len(rec.files)} files{warn}")

    manuals = mgr.scan_manual_addons()
    if manuals:
        print(f"\nManually installed addons ({len(manuals)} unmanaged):")
        for m in manuals:
            print(f"  [MANUAL] {m.folder_name} ({m.file_count} files) -> run 'scan --adopt' to manage")


def run_cli(argv: Optional[List[str]] = None, default_dir: Optional[pathlib.Path] = None) -> int:
    parser = argparse.ArgumentParser(
        prog="ares35-mods.py",
        description="ARES-35 Native Linux Mod Manager (CLI + GTK 4 GUI)",
    )
    parser.add_argument(
        "--dir",
        default=str(default_dir) if default_dir is not None else None,
        help="Path to the ARES-35 game folder (e.g. /path/to/ARES35-Online)",
    )
    parser.add_argument(
        "--gui",
        action="store_true",
        help="Open the graphical GTK 4 Mod Manager UI",
    )
    sub = parser.add_subparsers(dest="action")

    sub.add_parser("list", help="List all managed & manual mods")

    p_add = sub.add_parser("add", help="Import one or more mod ZIP archives")
    p_add.add_argument("zips", nargs="+", help="Path(s) to .zip archives")
    p_add.add_argument("--no-enable", action="store_true", help="Import only without enabling")

    p_en = sub.add_parser("enable", help="Enable a mod (ID or 'all')")
    p_en.add_argument("mod_id", help="Mod ID or 'all'")

    p_dis = sub.add_parser("disable", help="Disable a mod (ID or 'all')")
    p_dis.add_argument("mod_id", help="Mod ID or 'all'")

    p_rm = sub.add_parser("remove", help="Completely remove a mod")
    p_rm.add_argument("mod_id", help="Mod ID")

    p_scan = sub.add_parser("scan", help="Scan for manually installed addons")
    p_scan.add_argument("--adopt", action="store_true", help="Automatically adopt found manual addons")

    sub.add_parser("reapply", help="Verify enabled mods and restore them after a game update")

    p_guide = sub.add_parser("guide", help="Show a mod's Quick Guide / README")
    p_guide.add_argument("mod_id", help="Mod ID")

    args = parser.parse_args(argv)
    game_dir = pathlib.Path(args.dir).expanduser().resolve() if args.dir else _detect_default_game_dir()

    if args.gui:
        return run_mods_gui(game_dir)

    mgr = ModManager(game_dir)

    if args.action is None or args.action == "list":
        _print_mod_list(mgr)
        return 0

    if args.action == "add":
        rc = 0
        for zp in args.zips:
            try:
                rec, conflicts = mgr.import_zip(pathlib.Path(zp), enable=not args.no_enable)
                state_str = "enabled" if rec.enabled else "imported (disabled)"
                print(f"OK: {rec.name} [{rec.id}] -> {rec.dest}/{rec.addon_folder} ({len(rec.files)} files, {state_str})")
                if conflicts:
                    print(f"  WARNING: File conflict with: {', '.join(conflicts.keys())}")
            except Exception as exc:
                print(f"ERROR for {zp}: {exc}", file=sys.stderr)
                rc = 1
        return rc

    if args.action == "enable":
        ids = list(mgr.mods.keys()) if args.mod_id == "all" else [args.mod_id]
        for mid in ids:
            conflicts = mgr.enable_mod(mid)
            print(f"Enabled: {mgr.mods[mid].name} [{mid}]")
            if conflicts:
                print(f"  WARNING: File conflict with: {', '.join(conflicts.keys())}")
        return 0

    if args.action == "disable":
        ids = list(mgr.mods.keys()) if args.mod_id == "all" else [args.mod_id]
        for mid in ids:
            mgr.disable_mod(mid)
            print(f"Disabled: {mgr.mods[mid].name} [{mid}]")
        return 0

    if args.action == "remove":
        name = mgr.mods[args.mod_id].name if args.mod_id in mgr.mods else args.mod_id
        mgr.remove_mod(args.mod_id)
        print(f"Removed: {name} [{args.mod_id}]")
        return 0

    if args.action == "scan":
        manuals = mgr.scan_manual_addons()
        if not manuals:
            print("No unmanaged manual addons found.")
            return 0
        for m in manuals:
            if args.adopt:
                rec = mgr.adopt_manual_addon(m.folder_name)
                print(f"Adopted: {rec.name} [{rec.id}] ({len(rec.files)} files)")
            else:
                print(f"Found: {m.folder_name} ({m.file_count} files)")
        return 0

    if args.action == "reapply":
        res = mgr.reapply_enabled_mods()
        print(
            f"Re-apply complete: {res['enabled_count']} enabled, "
            f"{res['restored_files']} file(s) restored, "
            f"{res['refreshed_backups']} backup(s) refreshed."
        )
        if res["reapplied_mods"]:
            print(f"  Reapplied: {', '.join(res['reapplied_mods'])}")
        return 0

    if args.action == "guide":
        guides = mgr.read_guides(args.mod_id)
        if not guides:
            print(f"No Quick Guide / README available for '{args.mod_id}'.")
            return 0
        for fname, text in guides:
            print(f"=== {fname} ===\n{text}\n")
        return 0

    return 0


if __name__ == "__main__":
    try:
        sys.exit(run_cli())
    except KeyboardInterrupt:
        print("\nCancelled.")
        sys.exit(130)
    except Exception as exc:
        print(f"Error: {exc}", file=sys.stderr)
        sys.exit(1)
