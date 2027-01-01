#!/usr/bin/env python3
"""
DE: ARES-35 Community-Linux-Launcher (Python 3, ohne externe Abhängigkeiten).
    Liest die Serverkonfiguration dynamisch aus deiner persönlichen ARES35-Launcher.ps1
    (vom ARES-35-Host), führt TLS-gepinnte Authentifizierung, RSA-verifizierte
    Manifest-Prüfungen, fortsetzbare SHA-256-Downloads, Wine/Proton-Prefix-Setup
    (inkl. server.cer-Vertrauen) sowie Launch-Ticket-Abruf/-Erneuerung durch und
    startet FirefallClient.exe über Proton oder Wine.
    Keine Server-Adressen, Schlüssel, Tokens oder Tester-IDs sind fest einprogrammiert.

EN: ARES-35 Community Linux Launcher (Python 3, zero external dependencies).
    Reads the server configuration dynamically from your personal ARES35-Launcher.ps1
    (provided by the ARES-35 host), performs TLS-pinned authentication, RSA-verified
    manifest checks, resumable SHA-256-verified downloads, Wine/Proton prefix setup
    (including server.cer trust), launch-ticket acquisition/renewal, and starts
    FirefallClient.exe via Proton or Wine.
    No server addresses, keys, tokens, or tester IDs are hardcoded in this script.
"""

from __future__ import annotations

import argparse
import base64
import concurrent.futures
import datetime as dt
import getpass
import hashlib
import hmac
import json
import os
import pathlib
import re
import secrets
import shutil
import socket
import ssl
import struct
import subprocess
import sys
import tarfile
import tempfile
import threading
import time
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
import zipfile
from dataclasses import dataclass, field
from typing import Dict, List, Mapping, Optional, Tuple


# ---------------------------------------------------------------------------
# Constants matching ARES35-Launcher.ps1 protocol
# ---------------------------------------------------------------------------

MANIFEST_MAGIC = "ARES35-CLIENT-MANIFEST 1"
INVITE_PORT_DEFAULT = 4410
INVITE_INFO_PATH = "/lab/v1/invite"
INVITE_REDEEM_PATH = "/lab/v1/invite/redeem"
DOWNLOAD_TICKET_PATH = "/lab/v1/download-ticket"
LAUNCH_TICKET_PATH = "/lab/v1/launch-ticket"
STATE_DIR_NAME = ".ares35-launcher"

UID_SALT = "-red5salt-2239nknn234j290j09rjdj28fh8fnj234k"
KEY_SALT = "-red5salt-7nc9bsj4j734ughb8r8dhb8938h8by987c4f7h47b"

TOP_FILES = {
    "Play.ps1", "Play.cmd", "Play (one core).cmd",
    "Report-Problem.ps1", "Report Problem.cmd",
    "Check-Connection.ps1", "Check Connection.cmd",
    "Setup.ps1", "Setup.cmd", "TESTER-README.txt",
    "Apply-Patch.ps1", "Apply Patch.cmd", "Undo Last Patch.cmd",
    "server.cer", "server.cer.sha256.txt", "asset-manifest.json",
}
LAUNCHER_FILES = {
    "launcher/ARES35-Launcher.ps1",
    "launcher/ARES-35 Launcher.cmd",
}
FORBIDDEN_SEGMENT_RE = re.compile(
    r"^(?:SECRET.*|.*\.login|accountlogin\.json|"
    r".*\.(?:db|sqlite|sqlite3)(?:-wal|-shm|-journal)?|"
    r".*\.dmp|.*\.mdmp|.*\.pfx|.*\.p12|.*\.key|.*\.log|"
    r"lab-data|\.git|\.svn|\.hg|Update-.*|\.firefall-update|"
    r"\.patch-backup|\.patch-staging|patch-log\.txt|"
    r"\.ares35-launcher|lan-client\.json|firefall\.ini)$",
    re.IGNORECASE,
)
RESERVED_WIN_RE = re.compile(
    r"^(?:CON|PRN|AUX|NUL|COM[0-9]|LPT[0-9])(?:\..*)?$",
    re.IGNORECASE,
)

# ASN.1 DER DigestInfo prefix for SHA-256 (RFC 8017 Section 9.2)
SHA256_DIGEST_INFO_PREFIX = bytes.fromhex("3031300d060960864801650304020105000420")

# DE: Standard-Downloadquellen für empfohlenen Runner (Wine-Proton Kron4ek) und DXVK v2.6.2.
# EN: Default download sources for the recommended runner (Wine-Proton Kron4ek) and DXVK v2.6.2.
KRON4EK_RELEASES_API = "https://api.github.com/repos/Kron4ek/Wine-Builds/releases?per_page=30"
KRON4EK_RUNNER_DIR_NAME = "Wine-Proton (Kron4ek) Latest"
# DE: Empfohlener Non-Proton-Runner für Steam Deck / SteamOS (verifiziert im Gaming Mode inkl.
#     libXi.so.6-RawInput, focus-helper & gamescope-explorer @ 60 FPS).
# EN: Recommended non-Proton runner for Steam Deck / SteamOS (verified in Gaming Mode with
#     libXi.so.6 Raw Input, focus-helper & gamescope-explorer @ 60 FPS).
KRON4EK_STEAMDECK_RUNNER_DIR_NAME = "wine-11.23-staging"
KRON4EK_STEAMDECK_PREFERRED_TAG = "11.23"
KRON4EK_STEAMDECK_ASSET_NAME = "wine-11.23-staging-amd64.tar.xz"
KRON4EK_STEAMDECK_LEGACY_DIR_NAME = "wine-11.12-staging"
KRON4EK_STEAMDECK_TAG_API = f"https://api.github.com/repos/Kron4ek/Wine-Builds/releases/tags/{KRON4EK_STEAMDECK_PREFERRED_TAG}"
DXVK_VERSION = "v2.6.2"
DXVK_TARBALL_URL = "https://github.com/doitsujin/dxvk/releases/download/v2.6.2/dxvk-2.6.2.tar.gz"

# DE: Version & GitHub-Repository für den eingebauten 1-Klick-Selbst-Updater.
# EN: Version & GitHub repository for the built-in 1-click self-updater.
SCRIPT_VERSION = "1.5.15"
GITHUB_REPO = "xFrozenStormx/ARES-35-Linux"
GITHUB_RELEASES_API = f"https://api.github.com/repos/{GITHUB_REPO}/releases/latest"
GITHUB_LATEST_ZIP_URL = f"https://github.com/{GITHUB_REPO}/releases/latest/download/ARES35-Linux.zip"


# ---------------------------------------------------------------------------
# Data models
# ---------------------------------------------------------------------------

@dataclass
class LauncherConfig:
    address: str
    port: int
    path_key: str
    public_key_xml: str
    recovery_public_key_xml: str = ""
    upload_token: str = ""
    tls: bool = True
    certificate_pin: str = ""
    tickets: bool = True
    require_not_after: bool = True
    tester_id: str = ""
    launcher_version: int = 19
    invite_port: int = INVITE_PORT_DEFAULT
    website_url: str = ""
    discord_url: str = ""
    donate_url: str = ""

    @property
    def user_agent(self) -> str:
        ua = f"ARES35-Launcher/{self.launcher_version}"
        if re.fullmatch(r"[0-9a-f]{16}", self.tester_id):
            ua += f" t={self.tester_id}"
        return ua

    @property
    def base_path(self) -> str:
        return f"/{self.path_key}/"

    @property
    def public_keys(self) -> List[str]:
        keys = [self.public_key_xml]
        if self.recovery_public_key_xml:
            keys.append(self.recovery_public_key_xml)
        return keys


@dataclass
class AuthSession:
    address: str
    port: int
    pin: str
    login: str
    uid: str
    key: bytes


@dataclass
class ManifestEntry:
    path: str
    sha256: str
    size: int


@dataclass
class Manifest:
    header: Dict[str, str]
    files: List[ManifestEntry]
    launcher_files: List[ManifestEntry]
    total_bytes: int
    release: str
    not_after: str = ""


# ---------------------------------------------------------------------------
# Config parser (reads Get-A35Config from ARES35-Launcher.ps1)
# ---------------------------------------------------------------------------

def find_ps1_launcher(explicit: Optional[str] = None) -> pathlib.Path:
    candidates: List[pathlib.Path] = []
    if explicit:
        candidates.append(pathlib.Path(explicit).expanduser())
    cwd = pathlib.Path.cwd()
    script_dir = pathlib.Path(__file__).resolve().parent
    for base in (cwd, script_dir, cwd.parent, script_dir.parent):
        candidates.append(base / "ARES35-Launcher.ps1")
        candidates.append(base / "ARES-35 Launcher" / "ARES35-Launcher.ps1")
    for p in candidates:
        if p.is_file():
            return p.resolve()
    raise FileNotFoundError(
        "ARES35-Launcher.ps1 not found. Please specify the path with --launcher /path/to/ARES35-Launcher.ps1."
    )


def parse_ps1_config(ps1_path: pathlib.Path) -> LauncherConfig:
    text = ps1_path.read_text(encoding="utf-8", errors="replace")

    ver_m = re.search(r"function\s+Get-A35LauncherVersion\s*\{\s*(\d+)\s*\}", text)
    launcher_version = int(ver_m.group(1)) if ver_m else 19

    m = re.search(
        r"#\s*====\s*ARES35-CONFIG-BEGIN.*?====(.*?)#\s*====\s*ARES35-CONFIG-END",
        text,
        re.DOTALL,
    )
    if not m:
        raise ValueError(f"Configuration block ARES35-CONFIG-BEGIN/END not found in {ps1_path}")
    block = m.group(1)

    def get_str(name: str, default: str = "") -> str:
        sm = re.search(rf"\b{re.escape(name)}\s*=\s*'([^']*)'", block)
        return sm.group(1) if sm else default

    def get_int(name: str, default: int) -> int:
        im = re.search(rf"\b{re.escape(name)}\s*=\s*(\d+)", block)
        return int(im.group(1)) if im else default

    def get_bool(name: str, default: bool) -> bool:
        bm = re.search(rf"\b{re.escape(name)}\s*=\s*\$(true|false)", block, re.IGNORECASE)
        if not bm:
            return default
        return bm.group(1).lower() == "true"

    if not get_bool("Configured", False):
        raise ValueError("Diese ARES35-Launcher.ps1 ist ein unkonfiguriertes Template (Configured = $false).")

    links_match = re.search(r"function\s+Get-A35Links\s*\{([^}]*)\}", text)
    links_block = links_match.group(1) if links_match else ""

    def get_link(name: str) -> str:
        lm = re.search(rf"\b{re.escape(name)}\s*=\s*'([^']*)'", links_block)
        u = lm.group(1).strip() if lm else ""
        return u if re.fullmatch(r"https://[a-z0-9.-]+\.[a-z]{2,}(/[A-Za-z0-9._~/?#=&%+-]*)?", u) else ""

    cfg = LauncherConfig(
        address=get_str("Address"),
        port=get_int("Port", 8080),
        path_key=get_str("PathKey"),
        public_key_xml=get_str("PublicKeyXml"),
        recovery_public_key_xml=get_str("RecoveryPublicKeyXml"),
        upload_token=get_str("UploadToken"),
        tls=get_bool("Tls", True),
        certificate_pin=get_str("CertificatePin").upper(),
        tickets=get_bool("Tickets", True),
        require_not_after=get_bool("RequireNotAfter", True),
        tester_id=get_str("TesterId"),
        launcher_version=launcher_version,
        invite_port=get_int("TestInvitePort", INVITE_PORT_DEFAULT),
        website_url=get_link("Website"),
        discord_url=get_link("Discord"),
        donate_url=get_link("Donate"),
    )
    if not cfg.address or not cfg.path_key or not cfg.public_key_xml:
        raise ValueError("Incomplete configuration in ARES35-Launcher.ps1.")
    return cfg


# ---------------------------------------------------------------------------
# Crypto helpers (Pure Python RSA PKCS#1 v1.5 SHA-256 + Red5 Auth)
# ---------------------------------------------------------------------------

def verify_rsa_sha256_xml(data: bytes, sig_b64: str, pubkey_xml: str) -> bool:
    """
    DE: Prüft eine RSA-PKCS#1-v1.5-SHA-256-Signatur anhand von .NET <RSAKeyValue>-XML.
    EN: Verify RSA PKCS#1 v1.5 SHA-256 signature using .NET <RSAKeyValue> XML.
    """
    try:
        sig = base64.b64decode(sig_b64.strip(), validate=True)
        root = ET.fromstring(pubkey_xml.strip())
        mod_b64 = root.findtext("Modulus")
        exp_b64 = root.findtext("Exponent")
        if not mod_b64 or not exp_b64:
            return False
        mod_bytes = base64.b64decode(mod_b64.strip())
        exp_bytes = base64.b64decode(exp_b64.strip())
        n = int.from_bytes(mod_bytes, "big")
        e = int.from_bytes(exp_bytes, "big")
        k = (n.bit_length() + 7) // 8
        if len(sig) != k:
            return False
        s = int.from_bytes(sig, "big")
        if s >= n:
            return False
        em = pow(s, e, n).to_bytes(k, "big")
        digest = hashlib.sha256(data).digest()
        t = SHA256_DIGEST_INFO_PREFIX + digest
        ps_len = k - len(t) - 3
        if ps_len < 8:
            return False
        expected = b"\x00\x01" + (b"\xff" * ps_len) + b"\x00" + t
        return hmac.compare_digest(em, expected)
    except Exception:
        return False


def verify_signature_any(data: bytes, sig_b64: str, pubkeys: List[str]) -> bool:
    return any(k and verify_rsa_sha256_xml(data, sig_b64, k) for k in pubkeys)


def red5_account_uid(login: str) -> str:
    h = hashlib.sha1((login.lower() + UID_SALT).encode("ascii")).digest()
    return base64.b64encode(h).decode("ascii")


def red5_account_key(login: str, password: str) -> bytes:
    material = (login.lower() + "-" + password + KEY_SALT).encode("ascii")
    d = hashlib.sha1(material).digest()
    for _ in range(1, 200):
        d = hashlib.sha1(d).digest()
    return d.hex().encode("ascii")


def red5_escape(value: str) -> str:
    out = []
    for ch in value:
        code = ord(ch)
        if (
            (97 <= code <= 122)
            or (65 <= code <= 90)
            or (48 <= code <= 57)
            or ch in "-._~"
        ):
            out.append(ch)
        else:
            out.append(f"%{code:02X}")
    return "".join(out)


def red5_canonical(
    timestamp: int, nonce: str, uid: str, host: str, path: str, body: bytes
) -> str:
    hbody = hashlib.sha1(body or b"").hexdigest()
    return (
        f"ver=2&tc={timestamp}&nonce={nonce}"
        f"&uid={red5_escape(uid)}"
        f"&host={red5_escape(host.lower())}"
        f"&path={red5_escape(path)}"
        f"&hbody={hbody}&cid=0"
    )


def red5_signature_header(key: bytes, canonical: str) -> str:
    mac = hmac.new(key, canonical.encode("ascii"), hashlib.sha1).hexdigest()
    return f"Red5 {mac} {canonical}"


def new_auth(cfg: LauncherConfig, login: str, password: str) -> AuthSession:
    clean_login = login.strip().lower()
    return AuthSession(
        address=cfg.address,
        port=cfg.invite_port,
        pin=cfg.certificate_pin.upper(),
        login=clean_login,
        uid=red5_account_uid(clean_login),
        key=red5_account_key(clean_login, password),
    )


# ---------------------------------------------------------------------------
# TLS-Pinned HTTP Client (TLS 1.2+, strict DER SHA-256 certificate pin)
# ---------------------------------------------------------------------------

def _make_pinned_ssl_context() -> ssl.SSLContext:
    ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
    ctx.check_hostname = False
    ctx.verify_mode = ssl.CERT_NONE
    ctx.minimum_version = ssl.TLSVersion.TLSv1_2
    return ctx


def _connect_pinned(address: str, port: int, pin: str, timeout: float = 15.0) -> ssl.SSLSocket:
    if not re.fullmatch(r"[0-9A-Fa-f]{64}", pin):
        raise RuntimeError("Invalid certificate pin in configuration.")
    raw = socket.create_connection((address, port), timeout=timeout)
    raw.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
    ctx = _make_pinned_ssl_context()
    try:
        ssock = ctx.wrap_socket(raw, server_hostname=address)
        der = ssock.getpeercert(binary_form=True)
        if not der:
            ssock.close()
            raise RuntimeError("No server certificate received.")
        got_pin = hashlib.sha256(der).hexdigest().upper()
        if got_pin != pin.upper():
            ssock.close()
            raise RuntimeError(
                f"Certificate pin mismatch! Expected {pin.upper()}, got {got_pin}. "
                "Nothing was sent."
            )
        return ssock
    except Exception:
        try:
            raw.close()
        except Exception:
            pass
        raise


def _read_http_headers(sock: socket.socket, buf: bytearray) -> Tuple[int, Dict[str, str], bytearray]:
    while b"\r\n\r\n" not in buf:
        chunk = sock.recv(8192)
        if not chunk:
            raise ConnectionError("Connection closed prematurely by server.")
        buf.extend(chunk)
        if len(buf) > 65536:
            raise RuntimeError("HTTP header too large.")
    idx = buf.index(b"\r\n\r\n")
    head_bytes = bytes(buf[:idx])
    rest = bytearray(buf[idx + 4 :])
    lines = head_bytes.decode("ascii", errors="replace").split("\r\n")
    m = re.match(r"^HTTP/1\.[01]\s+(\d{3})", lines[0])
    if not m:
        raise RuntimeError(f"Invalid HTTP response: {lines[0]!r}")
    status = int(m.group(1))
    headers: Dict[str, str] = {}
    for line in lines[1:]:
        if ":" in line:
            k, v = line.split(":", 1)
            headers[k.strip().lower()] = v.strip()
    return status, headers, rest


def _decode_chunked(sock: socket.socket, buf: bytearray) -> bytes:
    out = bytearray()
    while True:
        while b"\r\n" not in buf:
            chunk = sock.recv(8192)
            if not chunk:
                return bytes(out)
            buf.extend(chunk)
        eol = buf.index(b"\r\n")
        size_str = buf[:eol].decode("ascii", errors="replace").split(";")[0].strip()
        del buf[: eol + 2]
        size = int(size_str, 16)
        if size == 0:
            return bytes(out)
        while len(buf) < size + 2:
            chunk = sock.recv(max(8192, size + 2 - len(buf)))
            if not chunk:
                break
            buf.extend(chunk)
        out.extend(buf[:size])
        del buf[: size + 2]


def pinned_http_request(
    cfg: LauncherConfig,
    port: int,
    method: str,
    path: str,
    body: Optional[bytes] = None,
    extra_headers: Optional[Dict[str, str]] = None,
    timeout: float = 15.0,
) -> Tuple[int, Dict[str, str], bytes]:
    ssock = _connect_pinned(cfg.address, port, cfg.certificate_pin, timeout=timeout)
    try:
        ssock.settimeout(timeout)
        req_lines = [
            f"{method} {path} HTTP/1.1",
            f"Host: {cfg.address}:{port}",
            f"User-Agent: {cfg.user_agent}",
            "Accept: application/json",
            "Connection: close",
        ]
        if method == "POST":
            req_lines.append("Content-Type: application/json")
            req_lines.append(f"Content-Length: {len(body) if body else 0}")
        if extra_headers:
            for k, v in extra_headers.items():
                req_lines.append(f"{k}: {v}")
        raw_req = ("\r\n".join(req_lines) + "\r\n\r\n").encode("ascii")
        ssock.sendall(raw_req)
        if body:
            ssock.sendall(body)

        buf = bytearray()
        status, headers, rest = _read_http_headers(ssock, buf)
        if headers.get("transfer-encoding", "").lower() == "chunked":
            data = _decode_chunked(ssock, rest)
        elif "content-length" in headers:
            need = int(headers["content-length"])
            while len(rest) < need:
                chunk = ssock.recv(min(65536, need - len(rest)))
                if not chunk:
                    break
                rest.extend(chunk)
            data = bytes(rest[:need])
        else:
            while True:
                chunk = ssock.recv(65536)
                if not chunk:
                    break
                rest.extend(chunk)
            data = bytes(rest)
        return status, headers, data
    finally:
        try:
            ssock.close()
        except Exception:
            pass


# ---------------------------------------------------------------------------
# API calls: Invite, Download Ticket, Launch Ticket
# ---------------------------------------------------------------------------

def check_invite_offered(cfg: LauncherConfig) -> bool:
    try:
        status, _, data = pinned_http_request(cfg, cfg.invite_port, "GET", INVITE_INFO_PATH, timeout=8.0)
        if status != 200:
            return False
        j = json.loads(data.decode("utf-8", errors="replace"))
        return str(j.get("invites")) == "1"
    except Exception:
        return False


def username_has_digits_or_special(login_or_name: str) -> bool:
    """
    DE: Prüft, ob ein Benutzername (bzw. bei einer E-Mail der Teil vor dem '@')
        Zahlen oder Sonderzeichen enthält (alles außer ASCII-Buchstaben A-Z/a-z).
    EN: Check whether a username (or the local part before '@' for an email address)
        contains digits or special characters (anything outside ASCII letters A-Z/a-z).
    """
    raw = str(login_or_name or "").strip()
    if not raw:
        return False
    target = raw.split("@", 1)[0] if "@" in raw else raw
    return bool(target) and re.fullmatch(r"[A-Za-z]+", target) is None


def redeem_invite(cfg: LauncherConfig, code: str, login: str, password: str) -> Tuple[bool, str]:
    payload = json.dumps(
        {"code": code.strip(), "login": login.strip(), "password": password},
        separators=(",", ":"),
    ).encode("utf-8")
    status, _, data = pinned_http_request(cfg, cfg.invite_port, "POST", INVITE_REDEEM_PATH, body=payload)
    try:
        j = json.loads(data.decode("utf-8", errors="replace"))
    except Exception:
        j = {}
    if status == 200 and j.get("ok"):
        return True, j.get("message") or f"Account erstellt: {j.get('login', login)}"
    return False, j.get("message") or f"Server response HTTP {status}"


def request_download_ticket(cfg: LauncherConfig, auth: AuthSession) -> Tuple[Optional[str], int, str]:
    nonce = secrets.token_hex(8)
    canonical = red5_canonical(int(time.time()), nonce, auth.uid, auth.address, DOWNLOAD_TICKET_PATH, b"")
    sig = red5_signature_header(auth.key, canonical)
    status, _, data = pinned_http_request(
        cfg,
        auth.port,
        "POST",
        DOWNLOAD_TICKET_PATH,
        body=b"",
        extra_headers={"X-Red5-Signature": sig},
    )
    try:
        j = json.loads(data.decode("utf-8", errors="replace"))
    except Exception:
        j = {}
    if status == 200 and j.get("ok") and re.fullmatch(r"[A-Za-z0-9_-]{43}", str(j.get("ticket", ""))):
        return str(j["ticket"]), status, ""
    if status == 401:
        return None, status, "Email or password was not accepted."
    if status == 403:
        return None, status, "Your access has been revoked. Please contact the host."
    if status == 404:
        return None, status, "Server does not require download tickets (404)."
    return None, status, j.get("message") or f"Server response HTTP {status}"


def request_launch_ticket(
    cfg: LauncherConfig,
    auth: AuthSession,
    renew: bool = False,
    spent: bool = False,
) -> Dict[str, object]:
    body = b""
    nonce = secrets.token_hex(8)
    canonical = red5_canonical(int(time.time()), nonce, auth.uid, auth.address, LAUNCH_TICKET_PATH, body)
    headers = {"X-Red5-Signature": red5_signature_header(auth.key, canonical)}
    if renew or spent:
        headers["X-Ares-Renew"] = "1"
    if spent:
        headers["X-Ares-Renew-Spent"] = "1"
    status, resp_headers, data = pinned_http_request(
        cfg, auth.port, "POST", LAUNCH_TICKET_PATH, body=body, extra_headers=headers
    )
    try:
        j = json.loads(data.decode("utf-8", errors="replace"))
    except Exception:
        j = {}
    return {
        "status": status,
        "ok": bool(status == 200 and j.get("ok")),
        "ticket": j.get("ticket", ""),
        "mode": j.get("mode", ""),
        "queue": j.get("queue"),
        "error": j.get("error", ""),
        "message": j.get("message", ""),
        "handoff": resp_headers.get("x-ares-login-handoff", "").strip() == "1",
        "renew_offer": resp_headers.get("x-ares-ticket-renew", "").strip() == "1",
    }


# ---------------------------------------------------------------------------
# Manifest parsing & path safety
# ---------------------------------------------------------------------------

def is_safe_manifest_path(rel: str, kind: str) -> bool:
    if not rel or len(rel) > 200 or rel.startswith("/") or re.search(r'[\\:*?"<>|\x00-\x1F]', rel):
        return False
    parts = rel.split("/")
    for idx, seg in enumerate(parts):
        if seg in ("", ".", "..") or seg.endswith(".") or seg.endswith(" ") or seg.startswith(" "):
            return False
        if RESERVED_WIN_RE.match(seg):
            return False
        if idx == len(parts) - 1 and parts[0] == "system" and seg.lower().endswith(".pfx"):
            continue
        if FORBIDDEN_SEGMENT_RE.match(seg) or (idx == 0 and seg == "reports"):
            return False
    if kind == "L":
        return rel in LAUNCHER_FILES
    return (len(parts) >= 2 and parts[0] == "system") or (len(parts) == 1 and rel in TOP_FILES)


def parse_and_verify_manifest(
    manifest_bytes: bytes,
    sig_text: str,
    cfg: LauncherConfig,
) -> Manifest:
    if not verify_signature_any(manifest_bytes, sig_text, cfg.public_keys):
        raise RuntimeError(
            "Manifest signature invalid! The file list was not signed by the host or was modified in transit."
        )
    text = manifest_bytes.decode("utf-8")
    lines = text.split("\n")
    if not lines or lines[0] != MANIFEST_MAGIC:
        raise RuntimeError("Invalid manifest format.")
    if lines[-1] != "":
        raise RuntimeError("Manifest is truncated (missing trailing newline).")

    header: Dict[str, str] = {}
    files: List[ManifestEntry] = []
    launcher_files: List[ManifestEntry] = []
    seen = set()
    end_seen = False
    total = 0
    exe_entry: Optional[ManifestEntry] = None
    cer_entry: Optional[ManifestEntry] = None

    for i, line in enumerate(lines[1:-1], start=2):
        if end_seen:
            raise RuntimeError("Text after END line in manifest.")
        if line.startswith("F\t") or line.startswith("L\t"):
            parts = line.split("\t", 3)
            if (
                len(parts) != 4
                or not re.fullmatch(r"[0-9A-F]{64}", parts[1])
                or not re.fullmatch(r"[0-9]{1,13}", parts[2])
            ):
                raise RuntimeError(f"Invalid manifest line {i}.")
            kind, sha, size_s, rel = parts
            if not is_safe_manifest_path(rel, kind):
                raise RuntimeError(f"Disallowed path in manifest: {rel}")
            key_lower = rel.lower()
            if key_lower in seen:
                raise RuntimeError(f"Duplicate file entry in manifest: {rel}")
            seen.add(key_lower)
            entry = ManifestEntry(path=rel, sha256=sha, size=int(size_s))
            if kind == "F":
                files.append(entry)
                total += entry.size
                if rel == "system/bin/FirefallClient.exe":
                    exe_entry = entry
                elif rel == "server.cer":
                    cer_entry = entry
            else:
                launcher_files.append(entry)
            continue
        em = re.fullmatch(r"END ([0-9]+)", line)
        if em:
            if int(em.group(1)) != len(files) + len(launcher_files):
                raise RuntimeError("END count in manifest does not match.")
            end_seen = True
            continue
        hm = re.fullmatch(r"([A-Za-z][A-Za-z0-9]*) (\S+)", line)
        if hm:
            header[hm.group(1)] = hm.group(2)
            continue
        raise RuntimeError(f"Invalid manifest line {i}: {line!r}")

    if not end_seen:
        raise RuntimeError("Manifest missing END line.")
    if header.get("address") != cfg.address:
        raise RuntimeError(f"Manifest is for a different server ({header.get('address')}).")
    if header.get("transport") != "direct":
        raise RuntimeError("Manifest has an invalid transport type.")
    if str(len(files)) != header.get("files") or str(total) != header.get("bytes"):
        raise RuntimeError("File count or total size in manifest does not match.")
    if not exe_entry or exe_entry.sha256 != header.get("clientSha256"):
        raise RuntimeError("FirefallClient.exe SHA-256 does not match manifest header.")
    if not cer_entry or cer_entry.sha256 != header.get("certificateSha256"):
        raise RuntimeError("server.cer SHA-256 does not match manifest header.")

    not_after = header.get("notAfter", "")
    if not_after:
        exp = dt.datetime.strptime(not_after, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=dt.timezone.utc)
        if dt.datetime.now(dt.timezone.utc) > exp:
            raise RuntimeError(f"Manifest has expired ({not_after}). Please check your system clock or ask the host.")
    elif cfg.require_not_after:
        raise RuntimeError("Manifest is missing notAfter expiration date.")

    return Manifest(
        header=header,
        files=files,
        launcher_files=launcher_files,
        total_bytes=total,
        release=header["release"],
        not_after=not_after,
    )


# ---------------------------------------------------------------------------
# Parallel resumable TLS-pinned downloader
# ---------------------------------------------------------------------------

class TicketManager:
    def __init__(self, cfg: LauncherConfig, auth: Optional[AuthSession], initial_ticket: str = ""):
        self.cfg = cfg
        self.auth = auth
        self._lock = threading.Lock()
        self._ticket = initial_ticket
        self._gen = 1 if initial_ticket else 0

    def get(self) -> Tuple[str, int]:
        with self._lock:
            return self._ticket, self._gen

    def refresh(self, seen_gen: int) -> str:
        with self._lock:
            if self._gen != seen_gen and self._ticket:
                return self._ticket
            if not self.auth:
                raise RuntimeError("Login required for download ticket.")
            ticket, status, msg = request_download_ticket(self.cfg, self.auth)
            if not ticket:
                raise RuntimeError(f"Download ticket rejected ({status}): {msg}")
            self._ticket = ticket
            self._gen += 1
            return self._ticket


class PinnedDownloader:
    """
    DE: Eine Keep-Alive-TLS-Verbindung pro Worker-Thread.
    EN: One keep-alive TLS connection per worker thread.
    """

    def __init__(self, cfg: LauncherConfig, tickets: TicketManager):
        self.cfg = cfg
        self.tickets = tickets
        self.sock: Optional[ssl.SSLSocket] = None

    def close(self) -> None:
        if self.sock:
            try:
                self.sock.close()
            except Exception:
                pass
            self.sock = None

    def _ensure_conn(self) -> ssl.SSLSocket:
        if self.sock is None:
            self.sock = _connect_pinned(self.cfg.address, self.cfg.port, self.cfg.certificate_pin, timeout=20.0)
            self.sock.settimeout(60.0)
        return self.sock

    def _encode_rel_url(self, rel: str) -> str:
        encoded = "/".join(urllib.parse.quote(seg, safe="") for seg in rel.split("/"))
        return self.cfg.base_path + encoded

    def fetch_bytes(self, rel: str) -> bytes:
        for attempt in range(4):
            ticket, gen = self.tickets.get()
            try:
                sock = self._ensure_conn()
                target = self._encode_rel_url(rel)
                lines = [
                    f"GET {target} HTTP/1.1",
                    f"Host: {self.cfg.address}:{self.cfg.port}",
                    f"User-Agent: {self.cfg.user_agent}",
                    "Accept: */*",
                    "Connection: keep-alive",
                ]
                if ticket:
                    lines.append(f"X-Ares-Ticket: {ticket}")
                sock.sendall(("\r\n".join(lines) + "\r\n\r\n").encode("ascii"))
                status, headers, rest = _read_http_headers(sock, bytearray())
                if headers.get("transfer-encoding", "").lower() == "chunked":
                    data = _decode_chunked(sock, rest)
                elif "content-length" in headers:
                    need = int(headers["content-length"])
                    while len(rest) < need:
                        chunk = sock.recv(min(262144, need - len(rest)))
                        if not chunk:
                            raise ConnectionError("Connection interrupted during download.")
                        rest.extend(chunk)
                    data = bytes(rest[:need])
                else:
                    self.close()
                    raise RuntimeError("Server did not send Content-Length.")
                if headers.get("connection", "").lower() == "close":
                    self.close()
                if status == 401 and self.cfg.tickets:
                    self.tickets.refresh(gen)
                    continue
                if status != 200:
                    raise RuntimeError(f"HTTP {status} for {rel}")
                return data
            except Exception:
                self.close()
                if attempt == 3:
                    raise
                time.sleep(1.0 * (attempt + 1))
        raise RuntimeError(f"Download failed: {rel}")

    def download_to_part(
        self,
        rel: str,
        part_path: pathlib.Path,
        expected_size: int,
        progress_cb,
    ) -> None:
        have = part_path.stat().st_size if part_path.is_file() else 0
        if have > expected_size:
            part_path.unlink(missing_ok=True)
            have = 0
        if expected_size == 0:
            part_path.write_bytes(b"")
            return
        if have == expected_size:
            return

        for attempt in range(4):
            ticket, gen = self.tickets.get()
            try:
                sock = self._ensure_conn()
                target = self._encode_rel_url(rel)
                lines = [
                    f"GET {target} HTTP/1.1",
                    f"Host: {self.cfg.address}:{self.cfg.port}",
                    f"User-Agent: {self.cfg.user_agent}",
                    "Accept: */*",
                    "Connection: keep-alive",
                ]
                if have > 0:
                    lines.append(f"Range: bytes={have}-")
                if ticket:
                    lines.append(f"X-Ares-Ticket: {ticket}")
                sock.sendall(("\r\n".join(lines) + "\r\n\r\n").encode("ascii"))
                status, headers, rest = _read_http_headers(sock, bytearray())

                if status == 401 and self.cfg.tickets:
                    # Drain small error body or close
                    self.close()
                    self.tickets.refresh(gen)
                    continue
                if status == 416:
                    self.close()
                    part_path.unlink(missing_ok=True)
                    have = 0
                    continue
                if status not in (200, 206):
                    self.close()
                    raise RuntimeError(f"HTTP {status} for {rel}")

                content_len = int(headers.get("content-length", "-1"))
                if content_len < 0:
                    self.close()
                    raise RuntimeError(f"No Content-Length for {rel}")

                content_range = headers.get("content-range", "")
                if have > 0 and (status != 206 or not content_range.startswith(f"bytes {have}-")):
                    have = 0
                if have + content_len > expected_size:
                    self.close()
                    raise RuntimeError(f"Server sent more data than expected for {rel}")

                mode = "ab" if have > 0 else "wb"
                written = 0
                with open(part_path, mode) as fh:
                    if rest:
                        take = min(len(rest), content_len)
                        fh.write(rest[:take])
                        written += take
                        progress_cb(take)
                    while written < content_len:
                        chunk = sock.recv(min(262144, content_len - written))
                        if not chunk:
                            raise ConnectionError("Connection aborted during download.")
                        fh.write(chunk)
                        written += len(chunk)
                        progress_cb(len(chunk))

                if headers.get("connection", "").lower() == "close":
                    self.close()
                return
            except Exception:
                self.close()
                have = part_path.stat().st_size if part_path.is_file() else 0
                if attempt == 3:
                    raise
                time.sleep(1.5 * (attempt + 1))


def sha256_file(path: pathlib.Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        while True:
            chunk = fh.read(1024 * 1024)
            if not chunk:
                break
            h.update(chunk)
    return h.hexdigest().upper()


def format_bytes(n: int) -> str:
    units = ("B", "KB", "MB", "GB", "TB")
    v = float(n)
    for u in units:
        if v < 1024.0 or u == units[-1]:
            return f"{v:.1f} {u}"
        v /= 1024.0
    return f"{n} B"


def write_lan_client_json(install_dir: pathlib.Path, manifest: Manifest, upload_token: str) -> None:
    obj = {
        "schema": 1,
        "address": manifest.header["address"],
        "transport": "direct",
        "certificateSha256": manifest.header["certificateSha256"],
        "clientSha256": manifest.header["clientSha256"],
        "accountsIncluded": False,
        "nativeLanAccepted": False,
        "uploadToken": upload_token,
    }
    target = install_dir / "lan-client.json"
    target.write_text(json.dumps(obj, indent=2) + "\n", encoding="ascii")


def install_or_update(
    cfg: LauncherConfig,
    install_dir: pathlib.Path,
    auth: AuthSession,
    progress_cb: Optional[object] = None,
) -> Manifest:
    def _emit(status_text: str, overall: Optional[float] = None, file_frac: Optional[float] = None, label: str = "") -> None:
        if callable(progress_cb):
            try:
                progress_cb(status_text, overall, file_frac, label)
            except Exception:
                pass

    install_dir.mkdir(parents=True, exist_ok=True)
    state_dir = install_dir / STATE_DIR_NAME
    parts_dir = state_dir / "downloads"
    parts_dir.mkdir(parents=True, exist_ok=True)

    ticket = ""
    if cfg.tickets:
        print("Requesting download ticket...")
        _emit("REQUESTING DOWNLOAD TICKET...", 0.0, None, "Authenticating with server...")
        t, status, msg = request_download_ticket(cfg, auth)
        if not t:
            raise RuntimeError(f"Login failed ({status}): {msg}")
        ticket = t

    tm = TicketManager(cfg, auth, ticket)
    dl = PinnedDownloader(cfg, tm)
    try:
        print("Downloading signed manifest from server...")
        _emit("LOADING MANIFEST...", 0.02, None, "Downloading signed manifest from server...")
        manifest_bytes = dl.fetch_bytes("manifest.txt")
        sig_bytes = dl.fetch_bytes("manifest.txt.sig")
    finally:
        dl.close()

    manifest = parse_and_verify_manifest(manifest_bytes, sig_bytes.decode("ascii"), cfg)
    print(
        f"Manifest OK! Release {manifest.release} "
        f"({len(manifest.files)} files, {format_bytes(manifest.total_bytes)})"
    )

    # Load hash cache
    cache_file = state_dir / "linux-hash-cache.json"
    cache: Dict[str, Dict[str, object]] = {}
    if cache_file.is_file():
        try:
            cache = json.loads(cache_file.read_text(encoding="utf-8"))
        except Exception:
            cache = {}

    todo: List[ManifestEntry] = []
    todo_bytes = 0
    ok_count = 0
    print("Verifying existing files...")
    _emit("VERIFYING FILES...", 0.05, 0.0, f"0 / {len(manifest.files)} files")
    for idx, entry in enumerate(manifest.files, start=1):
        target = install_dir / entry.path
        good = False
        if target.is_file():
            st = target.stat()
            if st.st_size == entry.size:
                cached = cache.get(entry.path)
                if (
                    cached
                    and cached.get("size") == st.st_size
                    and cached.get("mtime_ns") == st.st_mtime_ns
                ):
                    sha = str(cached.get("sha256", ""))
                else:
                    sha = sha256_file(target)
                    cache[entry.path] = {
                        "size": st.st_size,
                        "mtime_ns": st.st_mtime_ns,
                        "sha256": sha,
                    }
                good = sha == entry.sha256
        if good:
            ok_count += 1
        else:
            todo.append(entry)
            todo_bytes += entry.size
        if idx % 250 == 0 or idx == len(manifest.files):
            print(f"  Verified: {idx}/{len(manifest.files)} (OK: {ok_count}, pending: {len(todo)})", end="\r")
            frac = idx / max(1, len(manifest.files))
            _emit(f"VERIFYING FILES... {int(frac * 100)}%", frac, frac, f"{idx}/{len(manifest.files)} verified ({len(todo)} pending)")
    print()
    cache_file.write_text(json.dumps(cache), encoding="utf-8")

    if not todo:
        print("All game files are complete and up to date!")
        _emit("ALL FILES UP TO DATE", 1.0, 1.0, "All game files are complete and up to date.")
    else:
        print(f"Downloading {len(todo)} files ({format_bytes(todo_bytes)})...")
        _emit(f"DOWNLOADING {len(todo)} FILES...", 0.0, 0.0, f"0 / {format_bytes(todo_bytes)}")
        done_bytes = 0
        done_files = 0
        prog_lock = threading.Lock()
        start_time = time.monotonic()
        last_print = 0.0

        def on_bytes(n: int) -> None:
            nonlocal done_bytes, last_print
            with prog_lock:
                done_bytes += n
                now = time.monotonic()
                if now - last_print >= 0.4:
                    elapsed = max(0.1, now - start_time)
                    speed = done_bytes / elapsed
                    pct = (done_bytes / todo_bytes * 100.0) if todo_bytes else 100.0
                    print(
                        f"  [{pct:5.1f}%] {format_bytes(done_bytes)} / {format_bytes(todo_bytes)} "
                        f"({format_bytes(int(speed))}/s) | Files: {done_files}/{len(todo)}   ",
                        end="\r",
                        flush=True,
                    )
                    frac = min(1.0, done_bytes / todo_bytes) if todo_bytes else 1.0
                    _emit(
                        f"UPDATING… {int(pct)}%",
                        frac,
                        min(1.0, done_files / max(1, len(todo))),
                        f"{format_bytes(done_bytes)} / {format_bytes(todo_bytes)} ({format_bytes(int(speed))}/s) · {done_files}/{len(todo)}",
                    )
                    last_print = now

        tls_local = threading.local()

        def worker(entry: ManifestEntry) -> None:
            nonlocal done_files
            if not hasattr(tls_local, "dl"):
                tls_local.dl = PinnedDownloader(cfg, tm)
            downloader: PinnedDownloader = tls_local.dl
            path_tag = hashlib.sha1(entry.path.encode("utf-8")).hexdigest()[:12]
            part = parts_dir / f"{entry.sha256}.{path_tag}.part"
            target = install_dir / entry.path
            target.parent.mkdir(parents=True, exist_ok=True)
            for attempt in range(4):
                downloader.download_to_part(entry.path, part, entry.size, on_bytes)
                if part.stat().st_size != entry.size:
                    continue
                sha = sha256_file(part)
                if sha != entry.sha256:
                    part.unlink(missing_ok=True)
                    if attempt == 3:
                        raise RuntimeError(f"SHA-256 mismatch for {entry.path}")
                    continue
                if entry.path.lower().endswith(".pfx"):
                    head = part.read_bytes()[:32].lstrip(b"\xef\xbb\xbf")
                    if not head.startswith(b"<particleSystem"):
                        part.unlink(missing_ok=True)
                        raise RuntimeError(f"Invalid particle file: {entry.path}")
                os.replace(part, target)
                st = target.stat()
                with prog_lock:
                    done_files += 1
                    cache[entry.path] = {
                        "size": st.st_size,
                        "mtime_ns": st.st_mtime_ns,
                        "sha256": entry.sha256,
                    }
                return
            raise RuntimeError(f"Failed to download file: {entry.path}")

        with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:
            futs = [pool.submit(worker, e) for e in todo]
            for f in concurrent.futures.as_completed(futs):
                f.result()
        print()
        cache_file.write_text(json.dumps(cache), encoding="utf-8")
        print(f"Download complete ({len(todo)} files verified).")

    # Write lan-client.json & save verified manifest
    write_lan_client_json(install_dir, manifest, cfg.upload_token)
    (state_dir / "manifest.txt").write_bytes(manifest_bytes)
    (state_dir / "manifest.txt.sig").write_bytes(sig_bytes)
    print(f"Wrote lan-client.json -> {install_dir / 'lan-client.json'}")

    # Update protection: check enabled mods and reapply them after patching if needed
    mods_mod = _load_mod_manager_module()
    if mods_mod is not None:
        try:
            mk_mgr = getattr(mods_mod, "create_mod_manager", mods_mod.ModManager)
            mgr_inst = mk_mgr(install_dir)
            if mgr_inst.registry_path.is_file():
                res = mgr_inst.reapply_enabled_mods()
                if res.get("restored_files"):
                    print(
                        f"Mod update protection: restored {res['restored_files']} mod file(s) "
                        f"({', '.join(res['reapplied_mods'])})."
                    )
        except Exception as exc:
            print(f"Note (mod update protection): {exc}")

    return manifest


def _load_mod_manager_module():
    """
    DE: Lädt mod-manager/ares35-mods.py dynamisch, sofern neben diesem Skript vorhanden.
    EN: Dynamically load mod-manager/ares35-mods.py if available next to this script.
    """
    import importlib.util

    here = pathlib.Path(__file__).resolve().parent
    candidates = [
        here / "mod-manager" / "ares35-mods.py",
        here / "ares35-mods.py",
    ]
    for path in candidates:
        if path.is_file():
            try:
                spec = importlib.util.spec_from_file_location("ares35_mods", str(path))
                if spec and spec.loader:
                    mod = importlib.util.module_from_spec(spec)
                    sys.modules["ares35_mods"] = mod
                    spec.loader.exec_module(mod)
                    return mod
            except Exception:
                return None
    return None


def _load_hardware_config_module():
    """
    DE: Lädt ares35-configure-hardware.py dynamisch, sofern neben diesem Skript vorhanden.
    EN: Dynamically load ares35-configure-hardware.py if available next to this script.
    """
    import importlib.util

    here = pathlib.Path(__file__).resolve().parent
    path = here / "ares35-configure-hardware.py"
    if not path.is_file():
        return None
    try:
        spec = importlib.util.spec_from_file_location("ares35_configure_hardware", str(path))
        if spec and spec.loader:
            mod = importlib.util.module_from_spec(spec)
            sys.modules["ares35_configure_hardware"] = mod
            spec.loader.exec_module(mod)
            return mod
    except Exception as exc:
        print(f"Note: Could not load ares35-configure-hardware.py: {exc}", file=sys.stderr)
    return None


def _download_url_with_progress(url: str, dest_path: pathlib.Path, label: str = "") -> pathlib.Path:
    """
    DE: Lädt eine Datei per HTTPS mit Fortschrittsanzeige herunter.
    EN: Download a file over HTTPS with inline progress output.
    """
    req = urllib.request.Request(
        url,
        headers={
            "User-Agent": "ARES35-Linux-Launcher/1.0",
            "Accept": "*/*",
        },
    )
    title = label or dest_path.name
    with urllib.request.urlopen(req, timeout=60) as resp:
        total_hdr = resp.headers.get("Content-Length")
        total = int(total_hdr) if total_hdr and total_hdr.isdigit() else 0
        downloaded = 0
        last_print = 0.0
        with open(dest_path, "wb") as f:
            while True:
                chunk = resp.read(256 * 1024)
                if not chunk:
                    break
                f.write(chunk)
                downloaded += len(chunk)
                now = time.monotonic()
                if now - last_print >= 0.25:
                    if total > 0:
                        pct = min(100.0, downloaded * 100.0 / total)
                        print(
                            f"\r  {title}: {downloaded / (1024 * 1024):.1f} / {total / (1024 * 1024):.1f} MB ({pct:5.1f}%)",
                            end="",
                            flush=True,
                        )
                    else:
                        print(
                            f"\r  {title}: {downloaded / (1024 * 1024):.1f} MB",
                            end="",
                            flush=True,
                        )
                    last_print = now
        if total > 0:
            print(f"\r  {title}: {downloaded / (1024 * 1024):.1f} / {total / (1024 * 1024):.1f} MB (100.0%)")
        else:
            print(f"\r  {title}: {downloaded / (1024 * 1024):.1f} MB (done)")
    return dest_path


def _verify_file_sha256(path: pathlib.Path, expected_hex: str) -> None:
    """
    DE: Prüft die SHA-256-Prüfsumme einer Datei.
    EN: Verify the SHA-256 checksum of a file.
    """
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    actual = h.hexdigest().lower()
    if actual != expected_hex.lower():
        raise RuntimeError(
            f"SHA-256 checksum mismatch for {path.name} "
            f"(expected {expected_hex[:16]}..., got {actual[:16]}...)."
        )


def _fetch_latest_kron4ek_proton_asset() -> Tuple[str, str, str, Optional[str]]:
    """
    DE: Ermittelt über die GitHub-API das neueste 32-Bit-fähige Wine-Proton-amd64-Archiv
        (ohne wow64) von Kron4ek/Wine-Builds.
    EN: Query GitHub Releases API for the latest non-wow64 Wine-Proton amd64 archive
        from Kron4ek/Wine-Builds.
    """
    req = urllib.request.Request(
        KRON4EK_RELEASES_API,
        headers={
            "User-Agent": "ARES35-Linux-Launcher/1.0",
            "Accept": "application/vnd.github+json",
        },
    )
    with urllib.request.urlopen(req, timeout=30) as resp:
        releases = json.loads(resp.read().decode("utf-8"))

    if not isinstance(releases, list):
        raise RuntimeError("Unexpected response from GitHub API (Kron4ek/Wine-Builds).")

    for rel in releases:
        if not isinstance(rel, dict):
            continue
        if rel.get("draft") or rel.get("prerelease"):
            continue
        tag = str(rel.get("tag_name") or "")
        assets = rel.get("assets") or []
        if not isinstance(assets, list):
            continue

        # DE: Bevorzuge explizite Proton-Releases und amd64-Archive OHNE wow64.
        # EN: Prefer Proton releases and amd64 archives WITHOUT wow64.
        tag_is_proton = "proton" in tag.lower()
        for require_proton_in_name in (True, False):
            for asset in assets:
                if not isinstance(asset, dict):
                    continue
                name = str(asset.get("name") or "")
                low = name.lower()
                if not low.endswith("-amd64.tar.xz"):
                    continue
                if "wow64" in low:
                    continue
                if require_proton_in_name and "proton" not in low:
                    continue
                if not require_proton_in_name and not tag_is_proton:
                    continue
                url = str(asset.get("browser_download_url") or "")
                if not url:
                    continue
                digest_raw = str(asset.get("digest") or "")
                sha256_hex: Optional[str] = None
                if digest_raw.lower().startswith("sha256:"):
                    sha256_hex = digest_raw.split(":", 1)[1].strip()
                return tag, name, url, sha256_hex

    raise RuntimeError(
        "No matching Wine-Proton (Kron4ek) amd64 archive (non-wow64) found in GitHub releases."
    )


def _pick_staging_asset_from_release(
    rel: dict,
    preferred_asset_low: str = "",
) -> Optional[Tuple[str, str, str, Optional[str]]]:
    """
    DE: Sucht in einem einzelnen Kron4ek-Release nach einem 32-Bit-fähigen Non-Proton
        Wine-Staging-amd64-Archiv (ohne wow64).
    EN: Finds a non-wow64, non-Proton Wine Staging amd64 archive inside a single
        Kron4ek release dict.
    """
    if not isinstance(rel, dict) or rel.get("draft") or rel.get("prerelease"):
        return None
    tag = str(rel.get("tag_name") or "")
    if "proton" in tag.lower():
        return None
    assets = rel.get("assets") or []
    if not isinstance(assets, list):
        return None
    fallback: Optional[Tuple[str, str, str, Optional[str]]] = None
    for asset in assets:
        if not isinstance(asset, dict):
            continue
        name = str(asset.get("name") or "")
        low = name.lower()
        if not low.endswith("-amd64.tar.xz"):
            continue
        if "wow64" in low or "proton" in low or "staging" not in low:
            continue
        url = str(asset.get("browser_download_url") or "")
        if not url:
            continue
        digest_raw = str(asset.get("digest") or "")
        sha256_hex: Optional[str] = None
        if digest_raw.lower().startswith("sha256:"):
            sha256_hex = digest_raw.split(":", 1)[1].strip()
        cand = (tag, name, url, sha256_hex)
        if preferred_asset_low and low == preferred_asset_low:
            return cand
        if fallback is None:
            fallback = cand
    return fallback


def _fetch_kron4ek_staging_asset(
    preferred_tag: str = KRON4EK_STEAMDECK_PREFERRED_TAG,
) -> Tuple[str, str, str, Optional[str]]:
    """
    DE: Ermittelt über die GitHub-API das 32-Bit-fähige Non-Proton Wine-Staging-amd64-Archiv
        (ohne wow64) von Kron4ek/Wine-Builds für das Steam Deck.
        Fragt zuerst exakt den Release-Tag (z. B. `11.23` -> `wine-11.23-staging-amd64.tar.xz`)
        ab und überspringt beim Fallback experimentelle `-rc`-Vorabversionen.
    EN: Query GitHub Releases API for the non-wow64, non-Proton Wine Staging amd64 archive
        from Kron4ek/Wine-Builds for Steam Deck. Queries the exact release tag first
        (e.g. `11.23` -> `wine-11.23-staging-amd64.tar.xz`) and skips experimental `-rc`
        builds during fallback.
    """
    headers = {
        "User-Agent": "ARES35-Linux-Launcher/1.0",
        "Accept": "application/vnd.github+json",
    }
    preferred_raw = preferred_tag.strip()
    preferred_low = preferred_raw.lower()
    if preferred_low.startswith("wine-") and preferred_low.endswith("-staging"):
        preferred_ver = preferred_low[len("wine-") : -len("-staging")]
    else:
        preferred_ver = preferred_low
    preferred_asset_low = f"wine-{preferred_ver}-staging-amd64.tar.xz" if preferred_ver else ""

    # 1. Exact release tag lookup (works even if older than the latest 30 releases)
    if preferred_ver:
        tag_url = f"https://api.github.com/repos/Kron4ek/Wine-Builds/releases/tags/{urllib.parse.quote(preferred_ver)}"
        try:
            req_tag = urllib.request.Request(tag_url, headers=headers)
            with urllib.request.urlopen(req_tag, timeout=30) as resp:
                rel = json.loads(resp.read().decode("utf-8"))
            exact = _pick_staging_asset_from_release(rel, preferred_asset_low=preferred_asset_low)
            if exact is not None:
                return exact
        except Exception:
            pass

    # 2. Fallback: scan releases list, preferring exact asset match and skipping -rc builds
    req = urllib.request.Request(KRON4EK_RELEASES_API, headers=headers)
    with urllib.request.urlopen(req, timeout=30) as resp:
        releases = json.loads(resp.read().decode("utf-8"))

    if not isinstance(releases, list):
        raise RuntimeError("Unexpected response from GitHub API (Kron4ek/Wine-Builds).")

    fallback_match: Optional[Tuple[str, str, str, Optional[str]]] = None
    for rel in releases:
        if not isinstance(rel, dict):
            continue
        tag = str(rel.get("tag_name") or "").lower()
        cand = _pick_staging_asset_from_release(rel, preferred_asset_low=preferred_asset_low)
        if cand is None:
            continue
        cand_tag, cand_name, _, _ = cand
        if preferred_ver and (cand_tag.lower() == preferred_ver or cand_name.lower() == preferred_asset_low):
            return cand
        # Skip experimental release candidates (e.g. 12.0-rc2) for automatic Steam Deck fallback
        if "-rc" in tag or "-rc" in cand_name.lower():
            continue
        if fallback_match is None:
            fallback_match = cand

    if fallback_match is not None:
        return fallback_match

    raise RuntimeError(
        "No matching Wine-Staging (Kron4ek, non-Proton, non-wow64) amd64 archive found in GitHub releases."
    )


def _safe_extract_strip_top_tar(archive_path: pathlib.Path, dest_dir: pathlib.Path) -> None:
    """
    DE: Entpackt ein .tar.xz/.tar.gz-Archiv sicher (ohne Path-Traversal) und entfernt
        den gemeinsamen obersten Archiv-Ordner, sodass bin/lib/share direkt in dest_dir liegen.
    EN: Safely extract a .tar.xz/.tar.gz archive (blocking path traversal) and strip the
        common top-level directory so bin/lib/share land directly inside dest_dir.
    """
    dest_dir.mkdir(parents=True, exist_ok=True)
    dest_resolved = dest_dir.resolve()

    with tarfile.open(archive_path, "r:*") as tf:
        members = tf.getmembers()
        # Determine common single top-level directory
        top_parts = set()
        for m in members:
            clean = m.name.lstrip("./")
            if clean:
                top_parts.add(clean.split("/", 1)[0])
        strip_prefix = (next(iter(top_parts)) + "/") if len(top_parts) == 1 else ""

        for m in members:
            raw_name = m.name.lstrip("./")
            if strip_prefix and raw_name.startswith(strip_prefix):
                rel_name = raw_name[len(strip_prefix):]
            elif strip_prefix and raw_name == strip_prefix.rstrip("/"):
                continue
            else:
                rel_name = raw_name
            rel_name = rel_name.strip("/")
            if not rel_name:
                continue

            rel_path = pathlib.PurePosixPath(rel_name)
            if rel_path.is_absolute() or ".." in rel_path.parts:
                raise RuntimeError(f"Unsafe path blocked in archive: {m.name}")

            target = (dest_resolved / rel_name).resolve()
            if target != dest_resolved and dest_resolved not in target.parents:
                raise RuntimeError(f"Archive target outside destination directory blocked: {m.name}")

            if m.isdir():
                target.mkdir(parents=True, exist_ok=True)
            elif m.issym():
                target.parent.mkdir(parents=True, exist_ok=True)
                if target.exists() or target.is_symlink():
                    target.unlink()
                os.symlink(m.linkname, target)
            elif m.islnk():
                link_raw = m.linkname.lstrip("./")
                if strip_prefix and link_raw.startswith(strip_prefix):
                    link_raw = link_raw[len(strip_prefix):]
                link_target = (dest_resolved / link_raw).resolve()
                if link_target != dest_resolved and dest_resolved not in link_target.parents:
                    raise RuntimeError(f"Unsicherer Hardlink im Archiv blockiert: {m.linkname}")
                target.parent.mkdir(parents=True, exist_ok=True)
                if target.exists() or target.is_symlink():
                    target.unlink()
                os.link(link_target, target)
            elif m.isfile():
                target.parent.mkdir(parents=True, exist_ok=True)
                src = tf.extractfile(m)
                if src is None:
                    continue
                with src, open(target, "wb") as out_f:
                    shutil.copyfileobj(src, out_f)
                try:
                    os.chmod(target, m.mode & 0o777)
                except OSError:
                    pass


def default_kron4ek_runner_dir() -> pathlib.Path:
    """
    DE: Gibt den Standard-Installationsordner für 'Wine-Proton (Kron4ek) Latest' zurück:
        Nutzt den Lutris-Runner-Ordner, falls Lutris (~/.local/share/lutris) existiert,
        andernfalls den Lutris-unabhängigen Ordner ~/.local/share/ares35-linux/runners/.
    EN: Return the default install directory for 'Wine-Proton (Kron4ek) Latest':
        uses Lutris' runner folder if ~/.local/share/lutris exists, otherwise the
        Lutris-independent folder ~/.local/share/ares35-linux/runners/.
    """
    home = pathlib.Path.home()
    lutris_root = home / ".local/share/lutris"
    if lutris_root.is_dir():
        return lutris_root / "runners/wine" / KRON4EK_RUNNER_DIR_NAME
    return home / ".local/share/ares35-linux/runners" / KRON4EK_RUNNER_DIR_NAME


def default_steamdeck_runner_dir() -> pathlib.Path:
    """
    DE: Gibt den Standard-Installationsordner für den empfohlenen Steam-Deck-Runner zurück
        (~/.local/share/ares35-linux/runners/wine-11.23-staging).
    EN: Return the default install directory for the recommended Steam Deck runner
        (~/.local/share/ares35-linux/runners/wine-11.23-staging).
    """
    return pathlib.Path.home() / ".local/share/ares35-linux/runners" / KRON4EK_STEAMDECK_RUNNER_DIR_NAME


def _get_wine_runner_version(wine_bin: pathlib.Path) -> str:
    """
    DE: Liest die tatsächliche Wine-Version über `wine --version` aus.
        Gibt bei Fehlern oder fehlendem Binary einen leeren String zurück.
    EN: Reads the actual Wine version via `wine --version`.
        Returns an empty string on errors or when the binary is missing.
    """
    if not wine_bin.is_file():
        return ""
    try:
        proc = subprocess.run(
            [str(wine_bin), "--version"],
            capture_output=True,
            text=True,
            timeout=10,
            check=False,
        )
        return (proc.stdout or "").strip()
    except Exception:
        return ""


def _version_token_matches(text: str, expected_version: str) -> bool:
    """
    DE: Prüft per Wort-/Versionsgrenze, ob `expected_version` exakt als Token in `text`
        vorkommt (verhindert Fehlmatches wie `11.23` in `11.230` oder `11.23.1`).
    EN: Checks using version boundaries whether `expected_version` appears as an exact
        token in `text` (avoids false matches like `11.23` inside `11.230` or `11.23.1`).
    """
    if not text or not expected_version:
        return False
    return re.search(rf"(?<![0-9.]){re.escape(expected_version)}(?![0-9.])", text, re.IGNORECASE) is not None


def _steamdeck_runner_mismatch_reason(runner_dir: pathlib.Path) -> Optional[str]:
    """
    DE: Prüft, ob ein als Steam-Deck-Empfehlung (z. B. wine-11.23-staging) installierter
        Runner-Ordner eine falsche oder experimentelle Wine-Version enthält (z. B. das in
        v1.5.2 versehentlich geladene wine-12.0-rc2-staging).
        Gibt einen lesbaren Grund zurück oder None, wenn die Version passt.
    EN: Checks whether a runner directory installed as the recommended Steam Deck runner
        (e.g. wine-11.23-staging) contains a wrong or experimental Wine version (such as
        wine-12.0-rc2-staging mistakenly downloaded by v1.5.2).
        Returns a human-readable reason string, or None if the version matches.
    """
    expected_tag = KRON4EK_STEAMDECK_PREFERRED_TAG.lower()
    meta_path = runner_dir / ".ares35-runner.json"
    meta_ok = False
    if meta_path.is_file():
        try:
            meta = json.loads(meta_path.read_text(encoding="utf-8"))
            if isinstance(meta, dict):
                meta_ok = True
                inst_tag = str(meta.get("tag") or "").strip()
                inst_asset = str(meta.get("asset") or "").strip()
                inst_tag_low = inst_tag.lower()
                inst_asset_low = inst_asset.lower()
                label = inst_asset or inst_tag or "unknown"
                if "-rc" in inst_tag_low or "-rc" in inst_asset_low:
                    return f"experimental build '{label}' in metadata"
                if expected_tag and (inst_tag_low or inst_asset_low):
                    tag_ok = inst_tag_low == expected_tag
                    asset_ok = _version_token_matches(inst_asset_low, expected_tag)
                    if not tag_ok and not asset_ok:
                        return f"version mismatch in metadata ('{label}', expected {KRON4EK_STEAMDECK_RUNNER_DIR_NAME})"
                inst_ver = str(meta.get("wine_version") or "").strip()
                inst_ver_low = inst_ver.lower()
                if inst_ver:
                    if "-rc" in inst_ver_low:
                        return f"experimental Wine version '{inst_ver}' in metadata"
                    if expected_tag and not _version_token_matches(inst_ver_low, expected_tag):
                        return f"unexpected Wine version '{inst_ver}' in metadata (expected {expected_tag})"
        except Exception:
            meta_ok = False

    # DE: Tatsächliche Binary-Version prüfen (fängt fehlende/defekte Metadaten sowie falsch verpackte Archive ab).
    # EN: Verify the actual binary version (catches missing/corrupt metadata and mispackaged archives).
    wine_ver = _get_wine_runner_version(runner_dir / "bin" / "wine")
    if wine_ver:
        ver_low = wine_ver.lower()
        if "-rc" in ver_low:
            return f"experimental Wine binary '{wine_ver}'"
        if expected_tag and not _version_token_matches(ver_low, expected_tag):
            return f"unexpected Wine binary '{wine_ver}' (expected {expected_tag})"
    elif not meta_ok:
        return None
    return None


def _maybe_repair_steamdeck_runner(
    runner_path: pathlib.Path,
    auto_install: bool = True,
) -> pathlib.Path:
    """
    DE: Erkennt sowohl den fehlerhaft getesteten `wine-11.12-staging` (aus v1.5.7) als auch
        falsch bestückte Ordner (z. B. wine-12.0-rc2 in wine-11.23-staging), auch wenn sie über
        ares35-local.json direkt ausgewählt wurden. Bei `auto_install=True` wird automatisch
        `wine-11.23-staging` installiert bzw. verwendet (der alte 11.12-Ordner bleibt unangetastet).
    EN: Detects both the broken-on-Deck `wine-11.12-staging` (from v1.5.7) and mismatched
        folders (e.g. wine-12.0-rc2 inside wine-11.23-staging), even when selected directly
        via ares35-local.json. When `auto_install=True`, installs/uses `wine-11.23-staging`
        automatically (leaving the old 11.12 folder untouched).
    """
    if runner_path.parent.name == "bin" and KRON4EK_STEAMDECK_LEGACY_DIR_NAME.lower() in runner_path.parent.parent.name.lower():
        new_dir = default_steamdeck_runner_dir()
        new_bin = new_dir / "bin" / "wine"
        if new_bin.is_file() and not _steamdeck_runner_mismatch_reason(new_dir):
            print(
                f"[Steam Deck] Switching from {KRON4EK_STEAMDECK_LEGACY_DIR_NAME} "
                f"(input/UI issues on Deck) back to verified {new_bin}."
            )
            return new_bin
        if auto_install:
            print(
                f"[Steam Deck] {KRON4EK_STEAMDECK_LEGACY_DIR_NAME} detected "
                "(input/UI issues on Steam Deck) – installing verified "
                f"{KRON4EK_STEAMDECK_ASSET_NAME} side-by-side into {new_dir}..."
            )
            try:
                return install_kron4ek_wine_staging(target_dir=new_dir, force=False)
            except Exception as exc:
                print(
                    f"Warning: Automatic Steam Deck runner switch failed ({exc}). "
                    "Continuing with existing runner...",
                    file=sys.stderr,
                )
                return runner_path
        print(
            f"[Steam Deck] WARNING: {KRON4EK_STEAMDECK_LEGACY_DIR_NAME} had input/UI issues on Steam Deck. "
            f"Recommended: python3 ares35-linux.py install-runner ({KRON4EK_STEAMDECK_RUNNER_DIR_NAME})",
            file=sys.stderr,
        )
        return runner_path

    if not _is_steamdeck_recommended_runner_path(runner_path):
        return runner_path
    bad_dir = runner_path.parent.parent
    mismatch = _steamdeck_runner_mismatch_reason(bad_dir)
    if not mismatch:
        return runner_path
    if auto_install:
        print(
            f"[Steam Deck] Detected mismatched runner in {bad_dir} ({mismatch}) – "
            f"automatically replacing with {KRON4EK_STEAMDECK_ASSET_NAME}..."
        )
        try:
            return install_kron4ek_wine_staging(target_dir=bad_dir, force=True)
        except Exception as exc:
            print(
                f"Warning: Automatic Steam Deck runner repair failed ({exc}). "
                "Continuing with existing runner...",
                file=sys.stderr,
            )
            return runner_path
    print(
        f"[Steam Deck] WARNING: Runner in {bad_dir} has a version mismatch ({mismatch}). "
        "Repair with: python3 ares35-linux.py install-runner",
        file=sys.stderr,
    )
    return runner_path


def _is_steamdeck_recommended_runner_path(runner_path: pathlib.Path) -> bool:
    """
    DE: Prüft, ob ein Wine-Binary-Pfad auf den empfohlenen Steam-Deck-Runner-Ordner
        (`wine-11.23-staging`) zeigt.
    EN: Checks whether a Wine binary path points inside the recommended Steam Deck
        runner directory (`wine-11.23-staging`).
    """
    if runner_path.parent.name != "bin":
        return False
    runner_dir = runner_path.parent.parent
    try:
        if runner_dir.resolve() == default_steamdeck_runner_dir().resolve():
            return True
    except Exception:
        pass
    return KRON4EK_STEAMDECK_RUNNER_DIR_NAME.lower() in runner_dir.name.lower()


def _install_kron4ek_archive(
    target_dir: pathlib.Path,
    tag: str,
    asset_name: str,
    download_url: str,
    sha256_hex: Optional[str],
    reject_rc: bool = False,
) -> pathlib.Path:
    """
    DE: Lädt ein Kron4ek-Wine-Archiv herunter, prüft optional SHA-256 sowie die
        tatsächliche Wine-Version und installiert es atomar.
    EN: Downloads a Kron4ek Wine archive, optionally verifies SHA-256 and the
        actual Wine version, and installs it atomically.
    """
    target_dir.parent.mkdir(parents=True, exist_ok=True)
    staging_dir = target_dir.parent / f".tmp-ares35-runner-{os.getpid()}"
    backup_dir = target_dir.parent / f".old-ares35-runner-{os.getpid()}"

    try:
        with tempfile.TemporaryDirectory(prefix="ares35-kron4ek-") as tmp_str:
            archive_path = pathlib.Path(tmp_str) / asset_name
            print(f"Downloading {asset_name}...")
            _download_url_with_progress(download_url, archive_path, label=asset_name)
            if sha256_hex:
                print("Verifying SHA-256 checksum...")
                _verify_file_sha256(archive_path, sha256_hex)

            print(f"Extracting runner to {target_dir} ...")
            if staging_dir.exists():
                shutil.rmtree(staging_dir)
            _safe_extract_strip_top_tar(archive_path, staging_dir)

        staged_wine = staging_dir / "bin" / "wine"
        if not staged_wine.is_file():
            raise RuntimeError("Extracted runner archive does not contain bin/wine.")
        os.chmod(staged_wine, staged_wine.stat().st_mode | 0o111)

        # DE: Vor dem Austausch prüfen, ob das entpackte Binary wirklich kein -rc-Build ist.
        # EN: Verify before swapping that the extracted binary is not an -rc build when forbidden.
        wine_version = _get_wine_runner_version(staged_wine)
        if reject_rc and wine_version and "-rc" in wine_version.lower():
            raise RuntimeError(
                f"Refusing to install experimental Wine build '{wine_version}' "
                f"from {asset_name} into {target_dir}."
            )

        meta = {
            "source": "Kron4ek/Wine-Builds",
            "tag": tag,
            "asset": asset_name,
            "url": download_url,
            "wine_version": wine_version,
            "installed_at": dt.datetime.now(dt.timezone.utc).isoformat(),
        }
        (staging_dir / ".ares35-runner.json").write_text(json.dumps(meta, indent=2) + "\n", encoding="utf-8")

        if target_dir.exists():
            if backup_dir.exists():
                shutil.rmtree(backup_dir)
            os.replace(target_dir, backup_dir)
        os.replace(staging_dir, target_dir)
        if backup_dir.exists():
            shutil.rmtree(backup_dir, ignore_errors=True)
    except Exception:
        if staging_dir.exists():
            shutil.rmtree(staging_dir, ignore_errors=True)
        raise

    wine_bin = target_dir / "bin" / "wine"
    os.chmod(wine_bin, wine_bin.stat().st_mode | 0o111)
    print(f"Recommended runner installed: {wine_bin}")
    return wine_bin


def install_kron4ek_wine_staging(
    target_dir: Optional[pathlib.Path] = None,
    force: bool = False,
) -> pathlib.Path:
    """
    DE: Lädt den für das Steam Deck empfohlenen Non-Proton-Runner 'wine-11.23-staging'
        von GitHub (Kron4ek/Wine-Builds) herunter und installiert ihn.
    EN: Download and install the recommended non-Proton Steam Deck runner
        'wine-11.23-staging' from GitHub (Kron4ek/Wine-Builds).
    """
    if target_dir is None:
        target_dir = default_steamdeck_runner_dir()
    target_dir = target_dir.expanduser().resolve()
    wine_bin = target_dir / "bin" / "wine"

    if wine_bin.is_file() and not force:
        # DE: Falls v1.5.2 versehentlich ein falsches/experimentelles Build (z. B. 12.0-rc2)
        #     in diesen Ordner gelegt hat, automatisch durch wine-11.23-staging ersetzen.
        # EN: If v1.5.2 mistakenly installed a wrong/experimental build (e.g. 12.0-rc2)
        #     into this folder, automatically replace it with wine-11.23-staging.
        mismatch = _steamdeck_runner_mismatch_reason(target_dir)
        if mismatch:
            print(
                f"Detected mismatched Steam Deck runner ({mismatch}) "
                f"in {target_dir} – replacing with {KRON4EK_STEAMDECK_ASSET_NAME}..."
            )
        else:
            print(f"Recommended Steam Deck runner already installed: {wine_bin}")
            return wine_bin

    print(f"Checking GitHub for Steam Deck recommended runner ({KRON4EK_STEAMDECK_RUNNER_DIR_NAME})...")
    tag, asset_name, download_url, sha256_hex = _fetch_kron4ek_staging_asset()
    if "-rc" in tag.lower() or "-rc" in asset_name.lower():
        raise RuntimeError(
            f"Refusing to install experimental Wine release {tag} ({asset_name}) for Steam Deck."
        )
    print(f"Found: {tag} ({asset_name})")
    return _install_kron4ek_archive(
        target_dir,
        tag,
        asset_name,
        download_url,
        sha256_hex,
        reject_rc=True,
    )


def install_recommended_runner(
    target_dir: Optional[pathlib.Path] = None,
    force: bool = False,
    *,
    env: Optional[Mapping[str, str]] = None,
    prefer_staging: bool = False,
) -> pathlib.Path:
    """
    DE: Installiert den passenden empfohlenen Runner:
        - Steam Deck, COSMIC Wayland (z. B. Pop!_OS 26.04) oder prefer_staging=True:
          Kron4ek wine-11.23-staging (ohne Proton-Patches)
        - Sonstiges Desktop-Linux: Wine-Proton (Kron4ek) Latest (unverändert)
    EN: Installs the platform-appropriate recommended runner:
        - Steam Deck, COSMIC Wayland (e.g. Pop!_OS 26.04), or prefer_staging=True:
          Kron4ek wine-11.23-staging (non-Proton)
        - Other Desktop Linux: Wine-Proton (Kron4ek) Latest (unchanged)
    """
    if prefer_staging or detect_steam_deck(env=env)[0] or detect_cosmic_wayland(env=env)[0]:
        return install_kron4ek_wine_staging(target_dir=target_dir, force=force)
    return install_kron4ek_wine_proton(target_dir=target_dir, force=force)


def is_kron4ek_proton_runner(runner_path: pathlib.Path) -> bool:
    """
    DE: Erkennt, ob ein Runner-Pfad zu 'Wine-Proton (Kron4ek)' (Proton-gepatchtes Wine) gehört.
    EN: Detects whether a runner path belongs to 'Wine-Proton (Kron4ek)' (Proton-patched Wine).
    """
    low = str(runner_path).lower()
    return "wine-proton" in low or ("kron4ek" in low and "proton" in low)


def is_steamdeck_staging_runner_name(name_or_path: str) -> bool:
    """
    DE: Erkennt einen 32-Bit-fähigen Non-Proton Wine-Staging-Runner für das Steam Deck.
    EN: Detects a 32-bit-capable non-Proton Wine Staging runner suitable for Steam Deck.
    """
    low = name_or_path.lower()
    return "staging" in low and "wow64" not in low and "proton" not in low


def install_kron4ek_wine_proton(
    target_dir: Optional[pathlib.Path] = None,
    force: bool = False,
) -> pathlib.Path:
    """
    DE: Lädt den empfohlenen 32-Bit-fähigen Runner 'Wine-Proton (Kron4ek) Latest'
        von GitHub (Kron4ek/Wine-Builds) herunter und installiert ihn (Lutris-Ordner
        falls Lutris vorhanden, sonst ~/.local/share/ares35-linux/runners/).
    EN: Download and install the recommended 32-bit-capable 'Wine-Proton (Kron4ek) Latest'
        runner from GitHub (Kron4ek/Wine-Builds) into Lutris' runner directory if Lutris
        is present, or ~/.local/share/ares35-linux/runners/ otherwise.
    """
    if target_dir is None:
        target_dir = default_kron4ek_runner_dir()
    target_dir = target_dir.expanduser().resolve()
    wine_bin = target_dir / "bin" / "wine"

    if wine_bin.is_file() and not force:
        print(f"Recommended runner already installed: {wine_bin}")
        return wine_bin

    print("Checking GitHub for the latest Wine-Proton (Kron4ek) release...")
    tag, asset_name, download_url, sha256_hex = _fetch_latest_kron4ek_proton_asset()
    print(f"Found: {tag} ({asset_name})")

    target_dir.parent.mkdir(parents=True, exist_ok=True)
    staging_dir = target_dir.parent / f".tmp-ares35-runner-{os.getpid()}"
    backup_dir = target_dir.parent / f".old-ares35-runner-{os.getpid()}"

    try:
        with tempfile.TemporaryDirectory(prefix="ares35-kron4ek-") as tmp_str:
            archive_path = pathlib.Path(tmp_str) / asset_name
            print(f"Downloading {asset_name}...")
            _download_url_with_progress(download_url, archive_path, label=asset_name)
            if sha256_hex:
                print("Verifying SHA-256 checksum...")
                _verify_file_sha256(archive_path, sha256_hex)

            print(f"Extracting runner to {target_dir} ...")
            if staging_dir.exists():
                shutil.rmtree(staging_dir)
            _safe_extract_strip_top_tar(archive_path, staging_dir)

        staged_wine = staging_dir / "bin" / "wine"
        if not staged_wine.is_file():
            raise RuntimeError("Extracted runner archive does not contain bin/wine.")

        # Write small metadata file for version tracking
        meta = {
            "source": "Kron4ek/Wine-Builds",
            "tag": tag,
            "asset": asset_name,
            "url": download_url,
            "installed_at": dt.datetime.now(dt.timezone.utc).isoformat(),
        }
        (staging_dir / ".ares35-runner.json").write_text(json.dumps(meta, indent=2) + "\n", encoding="utf-8")

        # Atomic swap into target_dir
        if target_dir.exists():
            if backup_dir.exists():
                shutil.rmtree(backup_dir)
            os.replace(target_dir, backup_dir)
        try:
            os.replace(staging_dir, target_dir)
        except Exception:
            if backup_dir.exists() and not target_dir.exists():
                os.replace(backup_dir, target_dir)
            raise
        if backup_dir.exists():
            shutil.rmtree(backup_dir, ignore_errors=True)

        print(f"Runner installed successfully: {wine_bin}")
        return wine_bin
    finally:
        if staging_dir.exists():
            shutil.rmtree(staging_dir, ignore_errors=True)


def install_dxvk(
    install_dir: pathlib.Path,
    prefix_dir: pathlib.Path,
    force: bool = False,
) -> bool:
    """
    DE: Installiert DXVK v2.6.2 (32-Bit x32/d3d9.dll) in das 32-Bit-Wine-Prefix,
        benennt den lokalen system/bin/d3d9.dll-Shim automatisch um und leert
        einen eventuell vorhandenen alten shaders.shdpak-Cache.
    EN: Install DXVK v2.6.2 (32-bit x32/d3d9.dll) into the 32-bit Wine prefix,
        automatically rename the local system/bin/d3d9.dll shim, and clear any
        stale shaders.shdpak cache.
    """
    sys32_dir = prefix_dir / "drive_c" / "windows" / "system32"
    target_dll = sys32_dir / "d3d9.dll"

    if not force and target_dll.is_file() and target_dll.stat().st_size > 1_000_000:
        print(f"DXVK (32-bit d3d9.dll) is already installed in prefix: {target_dll}")
        _disable_d3d9_shim_if_dxvk(install_dir, prefix_dir)
        return True

    sys32_dir.mkdir(parents=True, exist_ok=True)
    print(f"Installing DXVK {DXVK_VERSION} (32-bit d3d9.dll) to {target_dll} ...")

    with tempfile.TemporaryDirectory(prefix="ares35-dxvk-") as tmp_str:
        archive_path = pathlib.Path(tmp_str) / f"dxvk-{DXVK_VERSION.lstrip('v')}.tar.gz"
        _download_url_with_progress(DXVK_TARBALL_URL, archive_path, label=f"DXVK {DXVK_VERSION}")

        with tarfile.open(archive_path, "r:gz") as tf:
            d3d9_member = None
            for m in tf.getmembers():
                norm = m.name.replace("\\", "/").lstrip("./")
                if m.isfile() and norm.endswith("/x32/d3d9.dll"):
                    d3d9_member = m
                    break
            if d3d9_member is None:
                raise RuntimeError("x32/d3d9.dll was not found in the DXVK archive.")

            src = tf.extractfile(d3d9_member)
            if src is None:
                raise RuntimeError("Could not read x32/d3d9.dll from the DXVK archive.")

            tmp_dll = target_dll.with_name("d3d9.dll.tmp")
            with src, open(tmp_dll, "wb") as out_f:
                shutil.copyfileobj(src, out_f)
            os.replace(tmp_dll, target_dll)

    try:
        (prefix_dir / ".ares35-dxvk-version").write_text(f"{DXVK_VERSION}\n", encoding="utf-8")
    except OSError:
        pass

    # DE: Lokalen Gatefix-Shim sofort umbenennen, damit DXVK nicht abstürzt.
    # EN: Immediately disable local gatefix shim so DXVK does not crash on startup.
    _disable_d3d9_shim_if_dxvk(install_dir, prefix_dir)

    # DE: Eventuell alten WineD3D-Shader-Cache entfernen, damit Shader sauber unter DXVK kompiliert werden.
    # EN: Remove any stale WineD3D shader cache so shaders compile cleanly under DXVK.
    users_dir = prefix_dir / "drive_c" / "users"
    if users_dir.is_dir():
        for cache_file in users_dir.glob("*/AppData/Local/Red 5 Studios/ARES35-Online/cache/shaders.shdpak"):
            try:
                cache_file.unlink()
                print(f"[DXVK] Removed stale shader cache -> {cache_file}")
            except OSError:
                pass

    print(f"DXVK {DXVK_VERSION} installed successfully.")
    return True


def run_hardware_and_dxvk_setup(
    install_dir: pathlib.Path,
    ps1_path: pathlib.Path,
    prefix_dir: pathlib.Path,
    runner_path: pathlib.Path,
    auto_dxvk: bool = True,
    hud: Optional[bool] = None,
) -> str:
    """
    DE: Führt die Hardware-Erkennung (GPU, 32-Bit-Vulkan-ICD) aus, schreibt eine saubere
        ares35-local.json + dxvk.conf und installiert danach automatisch DXVK v2.6.2,
        sofern DXVK für die erkannte Hardware aktiv ist.
    EN: Run hardware detection (GPU, 32-bit Vulkan ICD), write a clean ares35-local.json
        + dxvk.conf, and then automatically install DXVK v2.6.2 when DXVK mode is active.
    """
    hw_mod = _load_hardware_config_module()
    if hw_mod is None:
        print(
            "Note: ares35-configure-hardware.py not found – skipping automatic "
            "hardware detection and DXVK installation."
        )
        return "unknown"

    cfg_path = install_dir / "ares35-local.json"
    existing: Dict[str, object] = {}
    if cfg_path.is_file():
        try:
            raw = json.loads(cfg_path.read_text(encoding="utf-8"))
            if isinstance(raw, dict):
                existing = raw
        except Exception:
            existing = {}

    gpus = hw_mod.detect_gpus()
    icds = hw_mod.detect_vulkan_icds()
    target_gpu, is_hybrid = hw_mod.select_target_gpu(gpus, forced_gpu="auto")
    icd = hw_mod.select_32bit_icd(icds, target_gpu)
    dxvk_already = hw_mod._detect_dxvk_in_prefix(prefix_dir)

    effective_mode = "dxvk" if (dxvk_already or icd is not None) else "wined3d"

    hw_env, notes = hw_mod.build_hardware_env(
        install_dir=install_dir,
        target_gpu=target_gpu,
        is_hybrid=is_hybrid,
        icd=icd,
        mode=effective_mode,
        all_gpus=gpus,
    )
    gs_rec = check_gamescope_recommendation()
    if gs_rec:
        notes.append(gs_rec)
    audio_rec = check_32bit_audio_libs()
    if audio_rec:
        notes.append(audio_rec)
    new_cfg = hw_mod.merge_local_json(
        existing=existing,
        launcher_path=ps1_path,
        prefix_dir=prefix_dir,
        runner_path=runner_path,
        hw_env=hw_env,
        hud=hud,
    )

    print("\n=== Hardware Configuration & Graphics Setup ===")
    if target_gpu is not None:
        role = "iGPU" if target_gpu.is_igpu else "dGPU"
        print(f"Target GPU   : {target_gpu.name} ({role}, {'Hybrid' if is_hybrid else 'Single'})")
    else:
        print("Target GPU   : not clearly detected")
    print(f"Vulkan 32-bit: {icd.path if icd is not None else 'not found'}")
    print(f"Graphics mode: {effective_mode.upper()}")

    for note in notes:
        print(f"  * {note}")

    hw_mod._write_json_atomic(cfg_path, new_cfg)
    print(f"Hardware configuration saved -> {cfg_path}")

    # Copy dxvk.conf into install_dir when DXVK mode is active
    if effective_mode == "dxvk":
        target_dxvk_conf = install_dir / "dxvk.conf"
        source_dxvk_conf = pathlib.Path(__file__).resolve().parent / "dxvk.conf"
        if not target_dxvk_conf.is_file() and source_dxvk_conf.is_file():
            shutil.copy2(source_dxvk_conf, target_dxvk_conf)
            print(f"Copied dxvk.conf -> {target_dxvk_conf}")

        if auto_dxvk:
            try:
                install_dxvk(install_dir, prefix_dir)
            except Exception as exc:
                print(
                    f"Warning: Automatic DXVK installation failed ({exc}).\n"
                    f"You can install it later with: python3 ares35-linux.py install-dxvk --dir \"{install_dir}\"",
                    file=sys.stderr,
                )
    else:
        print(
            "Note: DXVK was not installed because no 32-bit Vulkan driver was found (WineD3D active).\n"
            "Once 32-bit Vulkan is installed, run:\n"
            f"  python3 ares35-linux.py configure-hardware --dir \"{install_dir}\""
        )

    return effective_mode


# ---------------------------------------------------------------------------
# Proton / Wine detection, certificate bundle & launching
# ---------------------------------------------------------------------------

def detect_runners() -> List[Tuple[str, pathlib.Path, str]]:
    """
    DE: Gibt eine Liste von (Anzeigename, ausführbarer Pfad, Typ: 'proton'|'wine') zurück.
    EN: Returns list of (display_name, executable_path, kind: 'proton'|'wine').
    """
    found: List[Tuple[str, pathlib.Path, str]] = []
    home = pathlib.Path.home()

    # 1. ARES-35 own runners, Lutris wine runners, GE-Proton / UMU-Proton / custom compatibilitytools
    compat_dirs = [
        home / ".local/share/ares35-linux/runners",
        home / ".local/share/lutris/runners/wine",
        home / ".steam/root/compatibilitytools.d",
        home / ".local/share/Steam/compatibilitytools.d",
    ]
    seen_paths = set()
    for base in compat_dirs:
        if not base.is_dir():
            continue
        for child in sorted(base.iterdir(), reverse=True):
            proton_bin = child / "proton"
            if proton_bin.is_file():
                rp = proton_bin.resolve()
                if rp not in seen_paths:
                    seen_paths.add(rp)
                    found.append((f"Proton: {child.name}", rp, "proton"))
            wine_bin = child / "bin/wine"
            if wine_bin.is_file() and not proton_bin.is_file():
                rp = wine_bin.resolve()
                if rp not in seen_paths:
                    seen_paths.add(rp)
                    found.append((f"Wine: {child.name}", rp, "wine"))

    # 2. Official Steam Proton
    steam_common = home / ".local/share/Steam/steamapps/common"
    if steam_common.is_dir():
        for child in sorted(steam_common.glob("Proton*"), reverse=True):
            proton_bin = child / "proton"
            if proton_bin.is_file():
                rp = proton_bin.resolve()
                if rp not in seen_paths:
                    seen_paths.add(rp)
                    found.append((f"Steam {child.name}", rp, "proton"))

    # 3. System wine
    sys_wine = shutil.which("wine")
    if sys_wine:
        rp = pathlib.Path(sys_wine).resolve()
        if rp not in seen_paths:
            found.append(("System Wine", rp, "wine"))

    return found


def find_steam_client_dir() -> pathlib.Path:
    home = pathlib.Path.home()
    for candidate in (
        home / ".local/share/Steam",
        home / ".steam/steam",
        home / ".steam/root",
    ):
        if candidate.is_dir():
            return candidate
    return home / ".local/share/Steam"


# ---------------------------------------------------------------------------
# DE: Automatische Steam-Deck-Erkennung & zielgerichtete Steam-Deck-Fixes
#     (bleiben auf normalem Desktop-Linux vollständig inaktiv)
# EN: Automatic Steam Deck detection & targeted Steam Deck fixes
#     (completely inactive on regular Desktop Linux)
# ---------------------------------------------------------------------------

_STEAMDECK_PRODUCTS = ("jupiter", "galileo")
_STEAMDECK_RES_RE = re.compile(r"^\d{3,5}x\d{3,5}$")


def _read_small_text(path: pathlib.Path) -> str:
    try:
        return path.read_text(encoding="utf-8", errors="ignore").strip()
    except OSError:
        return ""


def _parse_os_release(path: pathlib.Path) -> Dict[str, str]:
    values: Dict[str, str] = {}
    text = _read_small_text(path)
    if not text:
        return values
    for raw_line in text.splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        k, v = line.split("=", 1)
        v = v.strip().strip('"').strip("'")
        values[k.strip()] = v.lower()
    return values


def detect_steam_deck(
    *,
    env: Optional[Mapping[str, str]] = None,
    dmi_dir: Optional[pathlib.Path] = None,
    os_release_path: Optional[pathlib.Path] = None,
) -> Tuple[bool, str]:
    """
    DE: Erkennt zuverlässig, ob das Skript auf einem Steam Deck (LCD/Jupiter oder OLED/Galileo) läuft.
        Auf normalem Desktop-Linux (auch mit AMD-GPU oder Gamescope) wird False zurückgegeben.
        Über ARES35_FORCE_STEAMDECK=1/0 lässt sich die Erkennung explizit überschreiben.
    EN: Reliably detects whether the script is running on a Steam Deck (LCD/Jupiter or OLED/Galileo).
        Returns False on regular Desktop Linux (including AMD GPUs or standalone Gamescope).
        Can be explicitly overridden via ARES35_FORCE_STEAMDECK=1/0.
    """
    active_env = os.environ if env is None else env
    override = str(active_env.get("ARES35_FORCE_STEAMDECK", "")).strip().lower()
    if override in ("1", "true", "yes", "on"):
        return True, "env:ARES35_FORCE_STEAMDECK=1"
    if override in ("0", "false", "no", "off"):
        return False, "env:ARES35_FORCE_STEAMDECK=0"

    dmi = pathlib.Path("/sys/devices/virtual/dmi/id") if dmi_dir is None else dmi_dir
    product = _read_small_text(dmi / "product_name")
    board_vendor = _read_small_text(dmi / "board_vendor")
    sys_vendor = _read_small_text(dmi / "sys_vendor")
    is_valve = any(v.lower() == "valve" for v in (board_vendor, sys_vendor))
    if is_valve and product.lower().startswith(_STEAMDECK_PRODUCTS):
        vendor = "Valve"
        return True, f"dmi:{vendor}/{product}"

    os_rel_file = pathlib.Path("/etc/os-release") if os_release_path is None else os_release_path
    os_rel = _parse_os_release(os_rel_file)
    if os_rel.get("ID") == "steamos" and os_rel.get("VARIANT_ID") == "steamdeck":
        return True, "os-release:steamos/steamdeck"

    return False, ""


def is_steam_deck() -> bool:
    """
    DE: Kurzform von detect_steam_deck() -> bool.
    EN: Shorthand for detect_steam_deck() -> bool.
    """
    return detect_steam_deck()[0]


def is_steam_deck_gaming_mode(env: Optional[Mapping[str, str]] = None) -> bool:
    """
    DE: Prüft, ob die aktuelle Sitzung im Steam Gaming Mode (nativem Gamescope / GamepadUI) läuft.
    EN: Checks whether the current session runs inside Steam Gaming Mode (native Gamescope / GamepadUI).
    """
    active_env = os.environ if env is None else env
    return bool(active_env.get("GAMESCOPE_WAYLAND_DISPLAY")) or str(active_env.get("STEAM_GAMEPADUI", "")).strip() == "1"


def _steamdeck_x11_marker_is_current(marker_path: pathlib.Path) -> bool:
    """
    DE: Prüft, ob der Steam-Deck-X11-Marker bereits die verifizierten Werte
        (UseTakeFocus=N, GrabFullscreen=N) enthält. Ältere Y/Y-Marker (z. B. v1.5.7)
        lösen einmalig eine automatische Migration zurück auf N/N aus.
    EN: Checks whether the Steam Deck X11 marker already records the verified values
        (UseTakeFocus=N, GrabFullscreen=N). Older Y/Y markers (e.g. v1.5.7) trigger
        a one-time migration back to N/N.
    """
    if not marker_path.is_file():
        return False
    try:
        text = marker_path.read_text(encoding="utf-8", errors="ignore")
    except OSError:
        return False
    return "UseTakeFocus=N" in text and "GrabFullscreen=N" in text


def detect_cosmic_wayland(
    *,
    env: Optional[Mapping[str, str]] = None,
) -> Tuple[bool, str]:
    """
    DE: Erkennt den COSMIC-Wayland-Desktop (z. B. Pop!_OS 26.04+), bei dem
        Multi-Monitor-XWayland-Sitzungen sonst Klick-/Scroll-Probleme zeigen können.
    EN: Detects the COSMIC Wayland desktop (e.g. Pop!_OS 26.04+), where multi-monitor
        XWayland sessions can otherwise lose click/scroll input.
    """
    active_env = os.environ if env is None else env
    is_wayland = bool(active_env.get("WAYLAND_DISPLAY")) or str(active_env.get("XDG_SESSION_TYPE", "")).strip().lower() == "wayland"
    desktop = f"{active_env.get('XDG_CURRENT_DESKTOP', '')} {active_env.get('DESKTOP_SESSION', '')}".lower()
    if is_wayland and "cosmic" in desktop:
        return True, "cosmic-wayland"
    return False, ""


def should_use_gamescope(
    *,
    env: Optional[Mapping[str, str]] = None,
) -> Tuple[bool, str]:
    """
    DE: Entscheidet, ob FirefallClient.exe in `gamescope` gekapselt gestartet werden soll.
        Verhindert doppeltes Nesting, wenn GAMESCOPE_WAYLAND_DISPLAY bereits gesetzt ist.
        Steuerbar per ARES35_GAMESCOPE=1/0 (bzw. --gamescope / --no-gamescope).
    EN: Decides whether FirefallClient.exe should launch inside `gamescope`.
        Avoids double nesting when GAMESCOPE_WAYLAND_DISPLAY is already set.
        Controllable via ARES35_GAMESCOPE=1/0 (or --gamescope / --no-gamescope).
    """
    active_env = os.environ if env is None else env
    if active_env.get("GAMESCOPE_WAYLAND_DISPLAY"):
        return False, "already-in-gamescope"
    override = str(active_env.get("ARES35_GAMESCOPE", "")).strip().lower()
    if override in ("1", "true", "yes", "on"):
        return True, "env:ARES35_GAMESCOPE=1"
    if override in ("0", "false", "no", "off"):
        return False, "env:ARES35_GAMESCOPE=0"
    is_cosmic, reason = detect_cosmic_wayland(env=active_env)
    if is_cosmic:
        return True, reason
    return False, ""


def detect_gamescope_resolution(
    *,
    env: Optional[Mapping[str, str]] = None,
    xrandr_output: Optional[str] = None,
) -> Tuple[int, int]:
    """
    DE: Ermittelt eine sinnvolle Gamescope-Auflösung (ARES35_GAMESCOPE_RES, primärer
        `xrandr`-Monitor oder Fallback 1920x1080).
    EN: Resolves a sensible Gamescope resolution (ARES35_GAMESCOPE_RES, primary
        `xrandr` monitor, or 1920x1080 fallback).
    """
    active_env = os.environ if env is None else env
    override = str(active_env.get("ARES35_GAMESCOPE_RES", "")).strip().lower()
    m_ov = re.fullmatch(r"(\d{3,5})x(\d{3,5})", override)
    if m_ov:
        return int(m_ov.group(1)), int(m_ov.group(2))

    raw = xrandr_output
    if raw is None and shutil.which("xrandr"):
        try:
            proc = subprocess.run(["xrandr", "--current"], capture_output=True, text=True, env=dict(active_env), timeout=3)
            if proc.returncode == 0:
                raw = proc.stdout
        except Exception:
            raw = None
    if raw:
        m_prim = re.search(r"connected\s+primary\s+(\d{3,5})x(\d{3,5})\+", raw)
        if m_prim:
            return int(m_prim.group(1)), int(m_prim.group(2))
        m_any = re.search(r"connected\s+(\d{3,5})x(\d{3,5})\+", raw)
        if m_any:
            return int(m_any.group(1)), int(m_any.group(2))
    return 1920, 1080


def _gamescope_install_hint(os_release_path: Optional[pathlib.Path] = None) -> str:
    """
    DE: Gibt den passenden Paketbefehl zur Installation von `gamescope` zurück.
    EN: Returns the distro-appropriate package command to install `gamescope`.
    """
    os_rel_file = pathlib.Path("/etc/os-release") if os_release_path is None else os_release_path
    os_rel = _parse_os_release(os_rel_file)
    distro_id = os_rel.get("ID", "").lower()
    distro_like = os_rel.get("ID_LIKE", "").lower().split()
    if distro_id in ("debian", "ubuntu", "pop", "linuxmint") or "debian" in distro_like or "ubuntu" in distro_like:
        return "sudo apt install gamescope"
    if distro_id in ("arch", "steamos", "endeavouros", "cachyos", "manjaro", "garuda", "artix") or "arch" in distro_like:
        return "sudo pacman -S gamescope"
    if distro_id in ("fedora", "bazzite", "nobara") or "fedora" in distro_like:
        return "sudo dnf install gamescope"
    return "Install gamescope (Pop!_OS/Ubuntu/Debian: sudo apt install gamescope | Arch: sudo pacman -S gamescope | Fedora: sudo dnf install gamescope)"


def check_gamescope_recommendation(
    *,
    env: Optional[Mapping[str, str]] = None,
    os_release_path: Optional[pathlib.Path] = None,
    gamescope_path: Optional[str] = None,
) -> Optional[str]:
    """
    DE: Gibt eine klare DE/EN-Empfehlung zur Installation von `gamescope` zurück,
        sobald es auf diesem System empfohlen wird (z. B. COSMIC Wayland / Pop!_OS
        oder ARES35_GAMESCOPE=1), aber noch nicht installiert ist.
    EN: Returns a clear DE/EN recommendation to install `gamescope` when it is
        recommended on this system (e.g. COSMIC Wayland / Pop!_OS or ARES35_GAMESCOPE=1)
        but not installed yet.
    """
    use_gs, reason = should_use_gamescope(env=env)
    if not use_gs:
        return None
    gs_bin = shutil.which("gamescope") if gamescope_path is None else gamescope_path
    if gs_bin:
        return None
    hint = _gamescope_install_hint(os_release_path=os_release_path)
    return (
        f"[Gamescope] RECOMMENDED / EMPFOHLEN ({reason}): gamescope is not installed yet. "
        f"Install it to avoid click/scroll issues under Wayland/COSMIC (especially multi-monitor): {hint}"
    )


def check_32bit_audio_libs(
    *,
    os_release_path: Optional[pathlib.Path] = None,
) -> Optional[str]:
    """
    DE: Prüft auf Debian/Ubuntu/Pop!_OS, ob 32-Bit-Audio-Bibliotheken für Wine vorhanden sind,
        und gibt bei Fehlen einen freundlichen Installationshinweis zurück.
    EN: Checks on Debian/Ubuntu/Pop!_OS whether 32-bit audio libraries for Wine are installed,
        returning a friendly install hint if missing.
    """
    os_rel_file = pathlib.Path("/etc/os-release") if os_release_path is None else os_release_path
    os_rel = _parse_os_release(os_rel_file)
    distro_id = os_rel.get("ID", "").lower()
    distro_like = os_rel.get("ID_LIKE", "").lower().split()
    if not (distro_id in ("debian", "ubuntu", "pop", "linuxmint") or "debian" in distro_like or "ubuntu" in distro_like):
        return None
    candidates = (
        pathlib.Path("/usr/lib/i386-linux-gnu/libpulse.so.0"),
        pathlib.Path("/usr/lib/i386-linux-gnu/alsa-lib/libasound_module_pcm_pulse.so"),
    )
    if any(p.exists() for p in candidates):
        return None
    return (
        "[Audio 32-bit] NOTE / HINWEIS: 32-bit audio libraries not found – if game audio is silent, run: "
        "sudo apt install libpulse0:i386 libasound2-plugins:i386"
    )


def check_nested_wine_prefix_path(install_dir: pathlib.Path) -> Optional[str]:
    """
    DE: Warnt (nicht blockierend), wenn der Spielordner innerhalb eines Wine-Prefix-`drive_c`-Ordners
        liegt (z. B. `~/Games/ARES-35/drive_c/Program Files (x86)/...`), da dies zu verschachtelten
        Prefixen, doppelten Installationen und sehr langen Pfaden führt.
    EN: Returns a non-blocking warning when the game folder is located inside a Wine prefix
        `drive_c` directory (e.g. `~/Games/ARES-35/drive_c/Program Files (x86)/...`), which causes
        nested prefixes, duplicate installs, and overly long paths.
    """
    parts_low = [p.lower() for p in install_dir.parts]
    if "drive_c" in parts_low:
        return (
            f"WARNING / HINWEIS: Game folder '{install_dir}' is inside a Wine 'drive_c' directory. "
            "Avoid nesting ARES35-Linux inside another Wine prefix – use a short standalone path like ~/ARES35-Online. "
            "(Bitte nicht in einem anderen Wine-Prefix verschachteln, sondern kurz z. B. unter ~/ARES35-Online ablegen.)"
        )
    return None


def should_apply_x11_focus_fix(
    *,
    env: Optional[Mapping[str, str]] = None,
    dmi_dir: Optional[pathlib.Path] = None,
    os_release_path: Optional[pathlib.Path] = None,
) -> Tuple[bool, str]:
    """
    DE: Entscheidet, ob der Wine-X11-Driver-Fokus-Fix (UseTakeFocus="N", GrabFullscreen="N")
        gesetzt werden soll. Aktiv auf Steam Deck, Arch + KDE Plasma Wayland,
        Bazzite + KDE Plasma Wayland sowie COSMIC Wayland (z. B. Pop!_OS 26.04+).
        Per ARES35_X11_FOCUS_FIX=1/0 überschreibbar.
    EN: Decides whether to apply the Wine X11 Driver focus fix (UseTakeFocus="N", GrabFullscreen="N").
        Active on Steam Deck, Arch + KDE Plasma Wayland, Bazzite + KDE Plasma Wayland,
        and COSMIC Wayland (e.g. Pop!_OS 26.04+). Explicitly overridable via ARES35_X11_FOCUS_FIX=1/0.
    """
    active_env = os.environ if env is None else env
    override = str(active_env.get("ARES35_X11_FOCUS_FIX", "")).strip().lower()
    if override in ("1", "true", "yes", "on"):
        return True, "env:ARES35_X11_FOCUS_FIX=1"
    if override in ("0", "false", "no", "off"):
        return False, ""

    is_deck, _deck_reason = detect_steam_deck(
        env=active_env,
        dmi_dir=dmi_dir,
        os_release_path=os_release_path,
    )
    if is_deck:
        return True, "steamdeck"

    is_cosmic, cosmic_reason = detect_cosmic_wayland(env=active_env)
    if is_cosmic:
        return True, cosmic_reason

    os_rel_file = pathlib.Path("/etc/os-release") if os_release_path is None else os_release_path
    os_rel = _parse_os_release(os_rel_file)
    distro_id = os_rel.get("ID", "").lower()
    distro_like = os_rel.get("ID_LIKE", "").lower().split()
    is_arch = distro_id in ("arch", "endeavouros", "cachyos", "manjaro", "garuda", "artix") or "arch" in distro_like
    is_bazzite = distro_id == "bazzite"
    is_wayland = bool(active_env.get("WAYLAND_DISPLAY")) or str(active_env.get("XDG_SESSION_TYPE", "")).strip().lower() == "wayland"
    desktop = f"{active_env.get('XDG_CURRENT_DESKTOP', '')} {active_env.get('DESKTOP_SESSION', '')}".lower()
    is_kde = "kde" in desktop or "plasma" in desktop
    if is_arch and is_wayland and is_kde:
        return True, "arch-kde-wayland"
    if is_bazzite and is_wayland and is_kde:
        return True, "bazzite-kde-wayland"

    return False, ""


def _libxi32_install_hint(os_release_path: Optional[pathlib.Path] = None) -> str:
    """
    DE: Gibt den passenden Paketbefehl zur Installation der 32-Bit-libXi.so.6 zurück.
    EN: Returns the distro-appropriate package command to install 32-bit libXi.so.6.
    """
    os_rel_file = pathlib.Path("/etc/os-release") if os_release_path is None else os_release_path
    os_rel = _parse_os_release(os_rel_file)
    distro_id = os_rel.get("ID", "").lower()
    distro_like = os_rel.get("ID_LIKE", "").lower().split()
    if distro_id in ("arch", "steamos", "endeavouros", "cachyos", "manjaro", "garuda", "artix") or "arch" in distro_like:
        return "sudo pacman -S lib32-libxi"
    if distro_id in ("debian", "ubuntu", "pop", "linuxmint") or "debian" in distro_like or "ubuntu" in distro_like:
        return "sudo apt install libxi6:i386"
    if distro_id in ("fedora", "bazzite", "nobara") or "fedora" in distro_like:
        return "sudo dnf install libXi.i686"
    return "Install the 32-bit libXi package (Arch: lib32-libxi | Debian/Ubuntu/Pop!_OS: libxi6:i386 | Fedora: libXi.i686)"


def ensure_libxi32(
    *,
    env: Optional[Mapping[str, str]] = None,
    lib_dir: Optional[pathlib.Path] = None,
    steam_common_dir: Optional[pathlib.Path] = None,
    os_release_path: Optional[pathlib.Path] = None,
) -> Optional[pathlib.Path]:
    """
    DE: Prüft systemweit auf 32-Bit-`libXi.so.6`. Falls sie fehlt (z. B. SteamOS oder Arch
        ohne `lib32-libxi`), wird sie nach Möglichkeit lokal aus SteamLinuxRuntime nach
        `~/.local/share/ares35-linux/lib32/` kopiert – sonst erscheint eine klare Warnung.
        Ist sie systemweit vorhanden: No-op.
    EN: Checks system-wide for 32-bit `libXi.so.6`. If missing (e.g. SteamOS or Arch without
        `lib32-libxi`), provisions a local copy from SteamLinuxRuntime into
        `~/.local/share/ares35-linux/lib32/` when available – otherwise prints a clear warning.
        No-op when already present system-wide.
    """
    sys_candidates = (
        pathlib.Path("/usr/lib32/libXi.so.6"),
        pathlib.Path("/lib32/libXi.so.6"),
        pathlib.Path("/usr/lib/i386-linux-gnu/libXi.so.6"),
        pathlib.Path("/lib/i386-linux-gnu/libXi.so.6"),
    )
    if any(p.exists() for p in sys_candidates):
        return None
    target_dir = lib_dir or (pathlib.Path.home() / ".local" / "share" / "ares35-linux" / "lib32")
    local_link = target_dir / "libXi.so.6"
    if local_link.exists():
        return target_dir
    tag = "[Steam Deck]" if detect_steam_deck(env=env, os_release_path=os_release_path)[0] else "[libXi 32-bit]"
    common = steam_common_dir or (pathlib.Path.home() / ".local" / "share" / "Steam" / "steamapps" / "common")
    candidates: List[pathlib.Path] = []
    if common.is_dir():
        preferred = common / "SteamLinuxRuntime_4"
        search_roots = [preferred] + sorted(p for p in common.glob("SteamLinuxRuntime*") if p != preferred)
        for root in search_roots:
            if not root.is_dir():
                continue
            for hit in sorted(root.glob("**/files/lib/i386-linux-gnu/libXi.so.6*")):
                if hit.is_file() and not hit.is_symlink():
                    candidates.append(hit)
                    break
            if candidates:
                break
    if not candidates:
        hint = _libxi32_install_hint(os_release_path=os_release_path)
        print(
            f"{tag} WARNING: 32-bit libXi.so.6 not found in system or SteamLinuxRuntime – "
            f"camera look (XInput 2.0 Raw Input) may not work. Install with: {hint}",
            file=sys.stderr,
        )
        return None
    src = candidates[0]
    try:
        target_dir.mkdir(parents=True, exist_ok=True)
        dst = target_dir / src.name
        shutil.copy2(src, dst)
        os.chmod(dst, 0o755)
        if local_link.is_symlink() or local_link.exists():
            local_link.unlink()
        if dst.name != "libXi.so.6":
            local_link.symlink_to(dst.name)
        print(f"{tag} Provisioned 32-bit libXi.so.6 from {src.parent} -> {local_link}")
        return target_dir
    except OSError as exc:
        print(f"{tag} Note: Could not copy 32-bit libXi.so.6 ({exc}).", file=sys.stderr)
        return None


def ensure_steamdeck_libxi32(
    *,
    env: Optional[Mapping[str, str]] = None,
    lib_dir: Optional[pathlib.Path] = None,
    steam_common_dir: Optional[pathlib.Path] = None,
) -> Optional[pathlib.Path]:
    """
    DE: Abwärtskompatibler Wrapper um ensure_libxi32().
    EN: Backwards-compatible wrapper around ensure_libxi32().
    """
    return ensure_libxi32(env=env, lib_dir=lib_dir, steam_common_dir=steam_common_dir)


def _start_steamdeck_focus_helper(game_pid: int, orig_ld_library_path: str, env: Mapping[str, str]) -> Optional[subprocess.Popen]:
    """
    DE: Startet im Steam-Deck-Gaming-Mode (`gamescope-explorer`) einen schlanken
        X11-Hintergrundhelfer, der das gemappte Firefall-Fenster per `xdotool windowfocus`
        fokussiert, damit `STEAM + X` nicht im `explorer.exe`-Container hängen bleibt.
    EN: In Steam Deck Gaming Mode (`gamescope-explorer`), starts a lightweight background
        X11 helper that focuses the mapped Firefall window via `xdotool windowfocus` so
        `STEAM + X` keyboard input reaches the game instead of the `explorer.exe` container.
    """
    if not env.get("DISPLAY"):
        return None
    if not (shutil.which("xdotool") and shutil.which("xwininfo")):
        print("[Steam Deck] Note: xdotool/xwininfo missing – skipping Gaming Mode focus helper.")
        return None
    helper_script = r"""
set +e
FIRE_WID=""
for _i in $(seq 1 90); do
    kill -0 "$1" 2>/dev/null || exit 0
    for _wid in $(xdotool search --name "Firefall" 2>/dev/null); do
        case "$_wid" in ''|*[!0-9]*) continue ;; esac
        _name="$(xdotool getwindowname "$_wid" 2>/dev/null || true)"
        _class="$(xprop -id "$_wid" WM_CLASS 2>/dev/null || true)"
        case "$_name" in *[Ll]auncher*|*"Wine Desktop"*|*[Ee]xplorer*) continue ;; esac
        case "$_class" in *[Ee]xplorer*|*[Pp]ython*|*[Ll]auncher*) continue ;; esac
        _low="$(printf '%s' "$_name" | tr 'A-Z' 'a-z')"
        case "$_low" in *firefall*) ;; *) continue ;; esac
        _info="$(xwininfo -id "$_wid" 2>/dev/null || true)"
        case "$_info" in
            *"Map State:"*"IsViewable"*) ;;
            *"Map State:"*) continue ;;
        esac
        _w="$(printf '%s\n' "$_info" | sed -n 's/.*Width:[[:space:]]*\([0-9]*\).*/\1/p' | head -n1)"
        if [ -n "$_w" ] && [ "$_w" -lt 200 ]; then continue; fi
        FIRE_WID="$_wid"
        break 2
    done
    sleep 1
done
[ -n "$FIRE_WID" ] || exit 0
sleep 2
kill -0 "$1" 2>/dev/null || exit 0
xdotool windowfocus "$FIRE_WID" >/dev/null 2>&1 || true
"""
    helper_env = dict(env)
    helper_env.pop("LD_PRELOAD", None)
    if orig_ld_library_path:
        helper_env["LD_LIBRARY_PATH"] = orig_ld_library_path
    else:
        helper_env.pop("LD_LIBRARY_PATH", None)
    try:
        return subprocess.Popen(
            ["bash", "-c", helper_script, "ares35-focus-helper", str(game_pid)],
            env=helper_env,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
    except OSError:
        return None


def ensure_steamdeck_x11_driver_reg(
    install_dir: pathlib.Path,
    prefix_dir: pathlib.Path,
    runner_path: pathlib.Path,
    runner_kind: str,
    env: Dict[str, str],
) -> bool:
    """
    DE: Setzt UseTakeFocus="N" und GrabFullscreen="N" in der Wine-Registry auf Steam Deck
        sowie auf Arch + KDE Plasma Wayland (oder bei ARES35_X11_FOCUS_FIX=1).
        Migriert ältere Y/Y-Marker automatisch zurück auf N/N.
    EN: Sets UseTakeFocus="N" and GrabFullscreen="N" in the Wine registry on Steam Deck
        and on Arch + KDE Plasma Wayland (or when ARES35_X11_FOCUS_FIX=1).
        Automatically migrates older Y/Y markers back to N/N.
    """
    apply_fix, fix_reason = should_apply_x11_focus_fix(env=env)
    if not apply_fix:
        return False
    marker = prefix_dir / ".ares35-steamdeck-x11-reg-installed"
    if _steamdeck_x11_marker_is_current(marker):
        return False
    tag = "[Steam Deck]" if fix_reason == "steamdeck" else f"[X11 Focus Fix ({fix_reason})]"

    reg_file = prefix_dir / "ares35-steamdeck-x11-driver.reg"
    reg_text = (
        "Windows Registry Editor Version 5.00\r\n\r\n"
        "[HKEY_CURRENT_USER\\Software\\Wine\\X11 Driver]\r\n"
        '"UseTakeFocus"="N"\r\n'
        '"GrabFullscreen"="N"\r\n'
    )
    try:
        prefix_dir.mkdir(parents=True, exist_ok=True)
        reg_file.write_text(reg_text, encoding="ascii")
        proc = run_in_prefix(
            runner_path,
            runner_kind,
            env,
            ["regedit.exe", "/s", to_wine_path(reg_file)],
            cwd=install_dir,
        )
        proc.wait()
        if proc.returncode == 0:
            marker.write_text("UseTakeFocus=N\nGrabFullscreen=N\n", encoding="utf-8")
            print(f"{tag} Applied Wine X11 Driver focus fix (UseTakeFocus=N, GrabFullscreen=N).")
            return True
        print(f"{tag} Note: Wine X11 Driver registry import exited with code {proc.returncode}.")
    except Exception as exc:
        print(f"{tag} Note: Could not apply Wine X11 Driver registry fix: {exc}", file=sys.stderr)
    return False


def ensure_steamdeck_game_configs(
    prefix_dir: pathlib.Path,
    runner_kind: str,
    *,
    env: Optional[Mapping[str, str]] = None,
) -> List[pathlib.Path]:
    """
    DE: Kopiert auf dem Steam Deck einmalig die Vorlagen settings.con und videosettings.ini
        (1280x800, Borderless) ins Wine/Proton-Benutzerprofil, falls sie dort noch fehlen.
        Bestehende Benutzereinstellungen werden niemals überschrieben.
    EN: On Steam Deck, copies the settings.con and videosettings.ini templates (1280x800, borderless)
        into the Wine/Proton user profile only if missing. Never overwrites existing user settings.
    """
    active_env = os.environ if env is None else env
    if not detect_steam_deck(env=active_env)[0]:
        return []
    src_dir = pathlib.Path(__file__).resolve().parent / "steamdeck" / "configs"
    if not src_dir.is_dir():
        return []

    if runner_kind == "proton":
        # DE: Proton legt drive_c unterhalb von pfx/ in STEAM_COMPAT_DATA_PATH ab.
        # EN: Proton stores drive_c under pfx/ inside STEAM_COMPAT_DATA_PATH.
        wine_root = prefix_dir / "pfx"
        if not wine_root.is_dir():
            return []
        win_user = "steamuser"
    else:
        wine_root = prefix_dir
        preferred_user = active_env.get("USER") or pathlib.Path.home().name or "deck"
        users_dir = wine_root / "drive_c" / "users"
        win_user = preferred_user
        if users_dir.is_dir() and not (users_dir / preferred_user).is_dir():
            existing_users = sorted(
                p.name
                for p in users_dir.iterdir()
                if p.is_dir() and not p.is_symlink() and p.name.lower() != "public"
            )
            if existing_users:
                win_user = existing_users[0]

    dst_dir = wine_root / "drive_c" / "users" / win_user / "AppData" / "Local" / "Red 5 Studios" / "ARES35-Online"
    copied: List[pathlib.Path] = []
    for name in ("settings.con", "videosettings.ini"):
        src = src_dir / name
        dst = dst_dir / name
        if src.is_file() and not dst.is_file():
            try:
                dst_dir.mkdir(parents=True, exist_ok=True)
                shutil.copy2(src, dst)
                copied.append(dst)
                print(f"[Steam Deck] Installed default {name} -> {dst}")
            except OSError as exc:
                print(f"[Steam Deck] Note: Could not copy {name}: {exc}", file=sys.stderr)
    return copied


def _parse_kde_ini_sections(text: str) -> Dict[str, Dict[str, str]]:
    """
    DE: Minimaler sektionsbewusster Parser für KDE-INI-Dateien (kwinrc/kwinrulesrc).
        Ignoriert Kommentare (#/;) und unterstützt duplicate keys sowie [$Version]-Blöcke.
    EN: Minimal section-aware parser for KDE INI files (kwinrc/kwinrulesrc).
        Ignores comments (#/;) and handles duplicate keys and [$Version] blocks safely.
    """
    sections: Dict[str, Dict[str, str]] = {}
    current = ""
    for raw_line in text.splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or line.startswith(";"):
            continue
        if line.startswith("[") and line.endswith("]"):
            current = line[1:-1].strip()
            sections.setdefault(current, {})
            continue
        if "=" not in line:
            continue
        key, val = line.split("=", 1)
        sections.setdefault(current, {})[key.strip().lower()] = val.strip()
    return sections


def check_steamdeck_kwin_hints(
    *,
    env: Optional[Mapping[str, str]] = None,
    config_dir: Optional[pathlib.Path] = None,
    dmi_dir: Optional[pathlib.Path] = None,
    os_release_path: Optional[pathlib.Path] = None,
) -> List[str]:
    """
    DE: Reine Leseprüfung für optionale KDE/KWin-Einstellungen im Steam Deck Desktop Mode.
        Verändert keine globalen Benutzerdateien automatisch.
    EN: Read-only check for optional KDE/KWin settings in Steam Deck Desktop Mode.
        Never modifies global user config files automatically.
    """
    active_env = os.environ if env is None else env
    is_deck, _ = detect_steam_deck(env=active_env, dmi_dir=dmi_dir, os_release_path=os_release_path)
    if not is_deck or is_steam_deck_gaming_mode(active_env):
        return []
    if config_dir is not None:
        cfg_root = config_dir
    else:
        xdg_cfg = str(active_env.get("XDG_CONFIG_HOME", "")).strip()
        cfg_root = pathlib.Path(xdg_cfg) if xdg_cfg else (pathlib.Path.home() / ".config")
    hints: List[str] = []
    kwinrc_sections = _parse_kde_ini_sections(_read_small_text(cfg_root / "kwinrc"))
    xwayland_eis = kwinrc_sections.get("Xwayland", {}).get("xwaylandeisnoprompt", "").lower()
    if xwayland_eis != "true":
        hints.append(
            "[Steam Deck] Tip for STEAM+X keyboard in Desktop Mode: add XwaylandEisNoPrompt=true "
            "under [Xwayland] in ~/.config/kwinrc (see steamdeck/configs/kwinrc-xwayland.snippet.ini) "
            "and run: qdbus6 org.kde.KWin /KWin reconfigure"
        )
    kwinrules_sections = _parse_kde_ini_sections(_read_small_text(cfg_root / "kwinrulesrc"))
    has_wine_desktop_rule = any(
        sec.get("title", "") == "ARES35 - Wine Desktop"
        for name, sec in kwinrules_sections.items()
        if name not in ("", "$Version", "General")
    )
    if not has_wine_desktop_rule:
        hints.append(
            "[Steam Deck] Tip for clean 1280x800 Wine Desktop window: see "
            "steamdeck/configs/kwinrulesrc for the optional KWin window rule."
        )
    return hints


def build_game_launch_cmd(
    exe: pathlib.Path,
    game_args: List[str],
    runner_path: pathlib.Path,
    runner_kind: str,
    *,
    env: Optional[Mapping[str, str]] = None,
    dmi_dir: Optional[pathlib.Path] = None,
    os_release_path: Optional[pathlib.Path] = None,
) -> Tuple[List[str], str]:
    """
    DE: Baut die Startbefehlszeile für FirefallClient.exe.
        - Desktop-Linux: unverändert [exe, *game_args].
        - Steam Deck + manuelles wine-steamdeck-Wrapper-Skript: unverändert (kein doppeltes Wrapping).
        - Steam Deck Gaming Mode (Gamescope): direkter Start in Steams nativem Gamescope.
        - Steam Deck Desktop Mode (Wine): Start in 'explorer /desktop=ARES35,1280x800'
          (vermeidet Hochformat-XWayland-EDID 800x1280 und verschachteltes Gamescope/libei).
    EN: Builds the launch command line for FirefallClient.exe.
        - Desktop Linux: unchanged [exe, *game_args].
        - Steam Deck + manual wine-steamdeck wrapper: unchanged (avoids double wrapping).
        - Steam Deck Gaming Mode (Gamescope): direct launch inside Steam's native Gamescope.
        - Steam Deck Desktop Mode (Wine): launches inside 'explorer /desktop=ARES35,1280x800'
          (avoids portrait XWayland EDID 800x1280 and nested Gamescope/libei issues).
    """
    base_cmd = [str(exe)] + list(game_args)
    active_env = os.environ if env is None else env
    is_deck, _ = detect_steam_deck(env=active_env, dmi_dir=dmi_dir, os_release_path=os_release_path)
    if not is_deck:
        return base_cmd, "desktop-default"
    if runner_path.name == "wine-steamdeck":
        return base_cmd, "steamdeck-wrapper"
    if str(active_env.get("ARES35_STEAMDECK_DESKTOP", "1")).strip().lower() in ("0", "false", "no", "off"):
        if is_steam_deck_gaming_mode(active_env):
            return base_cmd, "steamdeck-gamescope"
        return base_cmd, "steamdeck-desktop-explorer-disabled"
    if runner_kind != "wine":
        return base_cmd, "desktop-default"
    if is_kron4ek_proton_runner(runner_path):
        # DE: Wine-Proton (Kron4ek) scheitert im Steam-Deck explorer-/desktop-Wrapper
        #     (NtUserChangeDisplaySettings -> -2, leerer blauer Wine-Desktop).
        # EN: Wine-Proton (Kron4ek) fails inside Steam Deck's explorer /desktop wrapper
        #     (NtUserChangeDisplaySettings -> -2, blank blue Wine desktop).
        return base_cmd, "steamdeck-proton-no-explorer"

    res = str(active_env.get("ARES35_STEAMDECK_RES", "1280x800")).strip()
    if _STEAMDECK_RES_RE.fullmatch(res):
        w_str, h_str = res.split("x", 1)
        if not (320 <= int(w_str) <= 7680 and 240 <= int(h_str) <= 4320):
            res = "1280x800"
    else:
        res = "1280x800"
    # DE: Im Steam-Deck-Gaming-Mode ebenfalls explorer /desktop nutzen (vermeidet Whitescreen
    #     vor Swapchain-Erstellung; kombiniert mit ENABLE_GAMESCOPE_WSI=0 + focus-helper).
    # EN: Also use explorer /desktop in Steam Deck Gaming Mode (avoids whitescreen before
    #     swapchain creation; paired with ENABLE_GAMESCOPE_WSI=0 + focus-helper).
    mode_name = "steamdeck-gamescope-explorer" if is_steam_deck_gaming_mode(active_env) else "steamdeck-desktop-explorer"
    return ["explorer", f"/desktop=ARES35,{res}"] + base_cmd, mode_name


def prepare_ca_bundle(install_dir: pathlib.Path, prefix_dir: pathlib.Path) -> Optional[pathlib.Path]:
    """
    DE: Kombiniert das Linux-System-CA-Bundle mit server.cer (DER -> PEM) für GnuTLS/Schannel.
    EN: Combine Linux system CA bundle with server.cer (DER -> PEM) for GnuTLS/Schannel.
    """
    cer_path = install_dir / "server.cer"
    if not cer_path.is_file():
        return None
    cer_bytes = cer_path.read_bytes()
    if b"-----BEGIN CERTIFICATE-----" in cer_bytes:
        pem_text = cer_bytes.decode("ascii", errors="replace")
    else:
        b64 = base64.encodebytes(cer_bytes).decode("ascii")
        pem_text = f"-----BEGIN CERTIFICATE-----\n{b64}-----END CERTIFICATE-----\n"

    sys_ca = ""
    for ca_file in (
        "/etc/pki/tls/certs/ca-bundle.crt",
        "/etc/ssl/certs/ca-certificates.crt",
        "/etc/ssl/ca-bundle.pem",
    ):
        p = pathlib.Path(ca_file)
        if p.is_file():
            sys_ca = p.read_text(encoding="utf-8", errors="replace")
            break

    prefix_dir.mkdir(parents=True, exist_ok=True)
    bundle_path = prefix_dir / "ares35-ca-bundle.pem"
    bundle_path.write_text(sys_ca + "\n" + pem_text, encoding="utf-8")
    return bundle_path


def build_runner_env(
    install_dir: pathlib.Path,
    prefix_dir: pathlib.Path,
    runner_kind: str,
    login_handoff: str = "",
    for_game: bool = False,
    debug: bool = False,
) -> Dict[str, str]:
    env = os.environ.copy()
    # DE: Gespeicherte Hardware-/Wine-/DXVK-Umgebungsvariablen nur für den Runner/Spielprozess laden,
    #     nicht für die 64-Bit-GTK4-/WebKitGTK-Launcher-Oberfläche.
    # EN: Load saved hardware/Wine/DXVK environment variables only for the runner/game process,
    #     never polluting the 64-bit GTK4/WebKitGTK launcher UI process.
    local_cfg = load_local_settings(install_dir)
    saved_env = local_cfg.get("env")
    # DE: Gespeicherte GPU-/Vulkan-Auswahl soll veraltete Shell-Umgebungsvariablen überschreiben.
    # EN: Saved GPU/Vulkan selection must override stale inherited shell environment variables.
    gpu_override_keys = {
        "VK_ICD_FILENAMES",
        "VK_DRIVER_FILES",
        "DXVK_FILTER_DEVICE_NAME",
        "DRI_PRIME",
        "__NV_PRIME_RENDER_OFFLOAD",
        "__GLX_VENDOR_LIBRARY_NAME",
    }
    if isinstance(saved_env, dict):
        for k, v in saved_env.items():
            if isinstance(k, str) and isinstance(v, str):
                if k in gpu_override_keys:
                    env[k] = v
                else:
                    env.setdefault(k, v)
        # DE: Ältere ares35-local.json-Dateien setzen nur VK_ICD_FILENAMES.
        #     Spiegeln, damit eine veraltete Shell-VK_DRIVER_FILES die Auswahl nicht überstimmt.
        # EN: Older ares35-local.json files only save VK_ICD_FILENAMES.
        #     Mirror it so a stale inherited VK_DRIVER_FILES cannot override the saved choice.
        saved_icd = saved_env.get("VK_ICD_FILENAMES")
        saved_drv = saved_env.get("VK_DRIVER_FILES")
        if isinstance(saved_icd, str) and saved_icd and not (isinstance(saved_drv, str) and saved_drv):
            env["VK_DRIVER_FILES"] = saved_icd
        elif isinstance(saved_drv, str) and saved_drv and not (isinstance(saved_icd, str) and saved_icd):
            env["VK_ICD_FILENAMES"] = saved_drv
        # DE: Im Steam-Gaming-Mode setzt Steam oft WINEDLLOVERRIDES vorab, wodurch env.setdefault
        #     d3d9=n übersprungen würde (führt zu WineD3D-Whitescreen). Gespeichertes d3d9=n erzwingen!
        # EN: In Steam Gaming Mode, Steam may pre-set WINEDLLOVERRIDES so env.setdefault would skip
        #     d3d9=n (causing a WineD3D whitescreen). Ensure saved d3d9=n is merged in!
        saved_ovr = saved_env.get("WINEDLLOVERRIDES")
        if isinstance(saved_ovr, str) and _winedlloverrides_has_native(saved_ovr, "d3d9"):
            env["WINEDLLOVERRIDES"] = _merge_winedlloverride(env.get("WINEDLLOVERRIDES", ""), "d3d9", "n")
    # DE: Steam-Deck-Laufzeit-Fixes (Gaming Mode WSI aus) sowie distro-übergreifendes 32-Bit libXi.so.6.
    # EN: Steam Deck runtime fixes (disable Gamescope WSI) plus cross-distro 32-bit libXi.so.6 check.
    if for_game:
        if detect_steam_deck(env=env)[0] and is_steam_deck_gaming_mode(env):
            env["ENABLE_GAMESCOPE_WSI"] = "0"
            env["DISABLE_GAMESCOPE_WSI"] = "1"
        libxi_dir = ensure_libxi32(env=env)
        if libxi_dir is not None:
            cur_ld = env.get("LD_LIBRARY_PATH", "")
            ld_parts = [p for p in cur_ld.split(":") if p]
            if str(libxi_dir) not in ld_parts:
                env["LD_LIBRARY_PATH"] = f"{libxi_dir}:{cur_ld}" if cur_ld else str(libxi_dir)
        audio_hint = check_32bit_audio_libs()
        if audio_hint:
            print(audio_hint, file=sys.stderr)
    prefix_dir.mkdir(parents=True, exist_ok=True)
    if runner_kind == "proton":
        env["STEAM_COMPAT_DATA_PATH"] = str(prefix_dir)
        env["STEAM_COMPAT_CLIENT_INSTALL_PATH"] = str(find_steam_client_dir())
        env["PROTONFIXES_DISABLE"] = "1"
        env.setdefault("GAMEID", "umu-0")
    else:
        env["WINEPREFIX"] = str(prefix_dir)
        env.setdefault("WINEARCH", "win32")

    bundle = prepare_ca_bundle(install_dir, prefix_dir)
    if bundle:
        env["SSL_CERT_FILE"] = str(bundle)
    if login_handoff:
        env["ARES35_LOGIN_ACCOUNT"] = login_handoff
    if debug:
        env.setdefault("WINEDEBUG", "err+all,+msgbox,fixme-all")
        env.setdefault("DXVK_LOG_LEVEL", "info")
    return env


def run_in_prefix(
    runner_path: pathlib.Path,
    runner_kind: str,
    env: Dict[str, str],
    cmd_args: List[str],
    cwd: pathlib.Path,
    wait_children: bool = False,
    log_file: Optional[pathlib.Path] = None,
    use_gamescope: bool = False,
) -> subprocess.Popen:
    if runner_kind == "proton":
        verb = "waitforexitandrun" if wait_children else "run"
        full_cmd = [str(runner_path), verb] + cmd_args
    else:
        full_cmd = [str(runner_path)] + cmd_args
    if use_gamescope:
        gs_bin = shutil.which("gamescope")
        if gs_bin:
            w, h = detect_gamescope_resolution(env=env)
            print(f"[Gamescope] Wrapping game launch at {w}x{h} (disable with --no-gamescope or ARES35_GAMESCOPE=0).")
            full_cmd = [gs_bin, "-w", str(w), "-h", str(h), "-W", str(w), "-H", str(h), "--"] + full_cmd
        else:
            gs_rec = check_gamescope_recommendation(env=env, gamescope_path="")
            if gs_rec:
                print(gs_rec)
    if log_file is not None:
        fh = open(log_file, "wb")
        proc = subprocess.Popen(full_cmd, cwd=str(cwd), env=env, stdout=fh, stderr=subprocess.STDOUT)
        proc._ares35_log_fh = fh  # type: ignore[attr-defined]
        return proc
    return subprocess.Popen(full_cmd, cwd=str(cwd), env=env)


def install_cert_in_wine_registry(
    install_dir: pathlib.Path,
    prefix_dir: pathlib.Path,
    runner_path: pathlib.Path,
    runner_kind: str,
    env: Dict[str, str],
) -> int:
    """
    DE: Importiert server.cer per regedit in den Wine-CryptoAPI-Speicher (CurrentUser\\Root).
    EN: Import server.cer into Wine's CurrentUser\\Root CryptoAPI registry store via regedit.
    """
    cer_path = install_dir / "server.cer"
    if not cer_path.is_file():
        return 1
    raw = cer_path.read_bytes()
    if b"-----BEGIN CERTIFICATE-----" in raw:
        b64_lines = [
            ln.strip()
            for ln in raw.decode("ascii", errors="ignore").splitlines()
            if ln.strip() and not ln.strip().startswith("-----")
        ]
        der_bytes = base64.b64decode("".join(b64_lines))
    else:
        der_bytes = raw

    sha1_bytes = hashlib.sha1(der_bytes).digest()
    thumb = sha1_bytes.hex().upper()
    blob = (
        struct.pack("<III", 0x03, 1, len(sha1_bytes))
        + sha1_bytes
        + struct.pack("<III", 0x20, 1, len(der_bytes))
        + der_bytes
    )
    hex_bytes = [f"{b:02x}" for b in blob]
    # Format as wrapped REGEDIT4 hex: value
    lines: List[str] = []
    chunk_size = 20
    for i in range(0, len(hex_bytes), chunk_size):
        chunk = ",".join(hex_bytes[i : i + chunk_size])
        if i == 0:
            prefix = '"Blob"=hex:'
        else:
            prefix = "  "
        suffix = ",\\" if i + chunk_size < len(hex_bytes) else ""
        lines.append(f"{prefix}{chunk}{suffix}")

    reg_text = (
        "REGEDIT4\r\n\r\n"
        f"[HKEY_CURRENT_USER\\Software\\Microsoft\\SystemCertificates\\Root\\Certificates\\{thumb}]\r\n"
        + "\r\n".join(lines)
        + "\r\n\r\n"
    )
    reg_file = prefix_dir / "ares35-server-cert.reg"
    reg_file.write_text(reg_text, encoding="ascii")
    proc = run_in_prefix(
        runner_path,
        runner_kind,
        env,
        ["regedit.exe", "/s", to_wine_path(reg_file)],
        cwd=install_dir,
    )
    proc.wait()
    if proc.returncode == 0:
        try:
            (prefix_dir / ".ares35-cert-reg-installed").write_text(thumb + "\n", encoding="utf-8")
        except OSError:
            pass
    return proc.returncode


def _is_protontricks_flatpak_installed() -> bool:
    """
    DE: Prüft, ob das Protontricks-Flatpak (z. B. aus Discover auf SteamOS/Steam Deck) installiert ist.
    EN: Check whether the Protontricks Flatpak (e.g. from Discover on SteamOS/Steam Deck) is installed.
    """
    flatpak = shutil.which("flatpak")
    if not flatpak:
        return False
    try:
        res = subprocess.run(
            [flatpak, "info", "com.github.Matoking.protontricks"],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            timeout=6,
            check=False,
        )
        return res.returncode == 0
    except Exception:
        return False


def _install_protontricks_flatpak() -> bool:
    """
    DE: Installiert das Protontricks-Flatpak automatisch über Flathub (ideal für SteamOS / Steam Deck
        mit schreibgeschütztem Root-Dateisystem, da es winetricks + cabextract mitbringt).
    EN: Automatically install the Protontricks Flatpak from Flathub (ideal for SteamOS / Steam Deck
        with read-only rootfs, as it bundles both winetricks and cabextract).
    """
    flatpak = shutil.which("flatpak")
    if not flatpak:
        return False
    print("Installing Protontricks Flatpak (com.github.Matoking.protontricks) via Flathub...")
    # DE: Erst --user versuchen (Standard auf SteamOS/Discover), sonst ohne --user (System-Remote).
    # EN: Try --user first (default on SteamOS/Discover), then fall back to system remote.
    for extra in (["--user"], []):
        try:
            res = subprocess.run(
                [flatpak, "install", "-y", *extra, "flathub", "com.github.Matoking.protontricks"],
                check=False,
            )
            if res.returncode == 0 and _is_protontricks_flatpak_installed():
                print("Protontricks Flatpak installed successfully.")
                return True
        except Exception:
            continue
    return _is_protontricks_flatpak_installed()


def _resolve_winetricks_command(
    prefix_dir: pathlib.Path,
    runner_path: pathlib.Path,
    auto_install_protontricks: bool = True,
) -> Tuple[Optional[List[str]], str]:
    """
    DE: Ermittelt den besten verfügbaren winetricks-Aufruf:
        1. Natives 'winetricks' + 'cabextract' im PATH
        2. Protontricks-Flatpak (com.github.Matoking.protontricks) – enthält winetricks & cabextract
        3. Falls Flatpak vorhanden (z. B. Steam Deck / SteamOS): automatische Installation von Protontricks
        4. Fallback auf natives 'winetricks' (auch ohne cabextract, mit Hinweis)
    EN: Resolve the best available winetricks command:
        1. Native 'winetricks' + 'cabextract' in PATH
        2. Protontricks Flatpak (com.github.Matoking.protontricks) - bundles winetricks & cabextract
        3. If Flatpak is available (e.g. Steam Deck / SteamOS): auto-install Protontricks Flatpak
        4. Fallback to native 'winetricks' (even without cabextract, with warning)
    """
    wt_bin = shutil.which("winetricks")
    cab_bin = shutil.which("cabextract")
    if wt_bin and cab_bin:
        return [wt_bin], "native winetricks"

    def _build_protontricks_cmd() -> List[str]:
        flatpak = shutil.which("flatpak") or "flatpak"
        # DE: Runner-Wurzelverzeichnis (z. B. ~/.local/share/ares35-linux/runners/wine-...) freigeben
        # EN: Expose runner root directory (e.g. ~/.local/share/ares35-linux/runners/wine-...)
        runner_res = runner_path.resolve()
        runner_root = runner_res.parent.parent if runner_res.parent.name == "bin" else runner_res.parent
        return [
            flatpak,
            "run",
            f"--filesystem={prefix_dir.resolve()}",
            f"--filesystem={runner_root}",
            "--filesystem=xdg-cache",
            f"--env=WINE={runner_res}",
            f"--env=WINEPREFIX={prefix_dir.resolve()}",
            "--env=WINEARCH=win32",
            "--command=winetricks",
            "com.github.Matoking.protontricks",
        ]

    if _is_protontricks_flatpak_installed():
        return _build_protontricks_cmd(), "Protontricks Flatpak (winetricks)"

    if auto_install_protontricks and shutil.which("flatpak"):
        print("Native winetricks/cabextract not found – checking Protontricks Flatpak (SteamOS/Flatpak)...")
        if _install_protontricks_flatpak():
            return _build_protontricks_cmd(), "Protontricks Flatpak (winetricks)"

    if wt_bin:
        print("Warning: 'cabextract' not found – native winetricks may fail extracting DirectX/VC++ archives.")
        return [wt_bin], "native winetricks (without cabextract)"

    return None, "none"


def _prefix_windows_32_dir(prefix_dir: pathlib.Path, runner_kind: str = "wine") -> Optional[pathlib.Path]:
    """
    DE: Gibt das 32-Bit-Windows-Systemverzeichnis eines Wine-/Proton-Prefix zurück
        (syswow64 bei 64-Bit-Prefix, sonst system32; berücksichtigt pfx/ für Proton).
    EN: Return the 32-bit Windows system directory of a Wine/Proton prefix
        (syswow64 on 64-bit prefixes, otherwise system32; handles pfx/ for Proton).
    """
    roots: List[pathlib.Path] = []
    if runner_kind == "proton":
        roots.append(prefix_dir / "pfx" / "drive_c" / "windows")
        roots.append(prefix_dir / "drive_c" / "windows")
    else:
        roots.append(prefix_dir / "drive_c" / "windows")
        roots.append(prefix_dir / "pfx" / "drive_c" / "windows")
    for win_dir in roots:
        if not win_dir.is_dir():
            continue
        syswow64 = win_dir / "syswow64"
        if syswow64.is_dir():
            return syswow64
        sys32 = win_dir / "system32"
        if sys32.is_dir():
            return sys32
    return None


def _is_native_windows_dll(dll_path: pathlib.Path, min_size: int = 200_000) -> bool:
    """
    DE: Prüft, ob eine DLL-Datei eine echte native Windows-PE-DLL ist (kein Wine-Builtin/Placeholder).
    EN: Check whether a DLL file is a genuine native Windows PE DLL (not a Wine builtin/placeholder).
    """
    try:
        if not dll_path.is_file():
            return False
        if dll_path.stat().st_size < min_size:
            return False
        with dll_path.open("rb") as fh:
            head = fh.read(4096)
        if not head.startswith(b"MZ"):
            return False
        if b"Wine builtin DLL" in head or b"Wine placeholder DLL" in head:
            return False
        return True
    except OSError:
        return False


def _winedlloverrides_get_mode(overrides_val: str, dll_stem: str) -> Optional[str]:
    """
    DE: Gibt den konfigurierten Modus für eine DLL in WINEDLLOVERRIDES zurück (oder None, falls nicht gesetzt).
    EN: Return the configured mode for a DLL in WINEDLLOVERRIDES (or None if not present).
    """
    target = dll_stem.strip().lower().removesuffix(".dll")
    for entry in str(overrides_val or "").split(";"):
        entry = entry.strip()
        if not entry or "=" not in entry:
            continue
        names_part, mode_part = entry.split("=", 1)
        mode_clean = mode_part.strip().lower().replace(" ", "")
        for raw_name in names_part.split(","):
            norm_name = raw_name.strip().lower().lstrip("*").removesuffix(".dll")
            if norm_name == target:
                return mode_clean
    return None


def _winedlloverrides_has_native(overrides_val: str, dll_stem: str) -> bool:
    """
    DE: Prüft, ob WINEDLLOVERRIDES die angegebene DLL auf 'native' (n oder n,b) setzt.
    EN: Check whether WINEDLLOVERRIDES configures the given DLL as 'native' (n or n,b).
    """
    mode_clean = _winedlloverrides_get_mode(overrides_val, dll_stem)
    return mode_clean in ("n", "native", "n,b", "native,builtin")


def _merge_winedlloverride(existing: str, dll_stem: str, mode: str = "n,b") -> str:
    """
    DE: Ergänzt oder ersetzt einen Eintrag in WINEDLLOVERRIDES, ohne andere Overrides (z. B. d3d9=n)
        oder bereits native Einträge (z. B. d3dcompiler_43=n) zu überschreiben.
    EN: Append or replace an entry in WINEDLLOVERRIDES without overwriting other overrides (e.g. d3d9=n)
        or existing native entries (e.g. d3dcompiler_43=n).
    """
    target = dll_stem.strip().lower().removesuffix(".dll")
    current = str(existing or "").strip().strip(";")
    if not current:
        return f"{target}={mode}"
    if _winedlloverrides_has_native(current, target):
        return current
    # DE: Konfliktierende nicht-native Einträge (z. B. d3dcompiler_43=b oder d3d9,d3dcompiler_43=b)
    #     bereinigen, damit der angehängte native-Override in Wine eindeutig greift.
    # EN: Strip conflicting non-native entries (e.g. d3dcompiler_43=b or d3d9,d3dcompiler_43=b)
    #     so the appended native override takes effect unambiguously in Wine.
    kept_entries: List[str] = []
    for entry in current.split(";"):
        entry_stripped = entry.strip()
        if not entry_stripped:
            continue
        if "=" not in entry_stripped:
            kept_entries.append(entry_stripped)
            continue
        names_part, mode_part = entry_stripped.split("=", 1)
        remaining_names = [
            raw_name.strip()
            for raw_name in names_part.split(",")
            if raw_name.strip()
            and raw_name.strip().lower().lstrip("*").removesuffix(".dll") != target
        ]
        if remaining_names:
            kept_entries.append(f"{','.join(remaining_names)}={mode_part.strip()}")
    kept_entries.append(f"{target}={mode}")
    return ";".join(kept_entries)


def _has_dll_override_in_user_reg(
    prefix_dir: pathlib.Path,
    dll_stem: str,
    runner_kind: str = "wine",
) -> bool:
    """
    DE: Prüft in user.reg unter [Software\\Wine\\DllOverrides], ob die DLL auf native steht.
    EN: Check user.reg under [Software\\Wine\\DllOverrides] for a native override of the DLL.
    """
    candidates = (
        [prefix_dir / "pfx" / "user.reg", prefix_dir / "user.reg"]
        if runner_kind == "proton"
        else [prefix_dir / "user.reg", prefix_dir / "pfx" / "user.reg"]
    )
    target = dll_stem.strip().lower().removesuffix(".dll")
    for reg_path in candidates:
        if not reg_path.is_file():
            continue
        try:
            text = reg_path.read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        in_section = False
        matched_val: Optional[str] = None
        for line in text.splitlines():
            stripped = line.strip()
            if stripped.startswith("[") and "]" in stripped:
                header = stripped.split("]", 1)[0][1:].strip().lower()
                in_section = header == "software\\\\wine\\\\dlloverrides"
                continue
            if not in_section or "=" not in stripped or stripped.startswith(";"):
                continue
            key_part, val_part = stripped.split("=", 1)
            key_norm = key_part.strip().strip('"').lstrip("*").lower().removesuffix(".dll")
            val_norm = val_part.strip().strip('"').lower().replace(" ", "")
            if key_norm == target:
                matched_val = val_norm
        if matched_val is not None:
            return matched_val in ("native", "native,builtin", "n", "n,b")
    return False


def check_prefix_native_dx9_dlls(
    prefix_dir: pathlib.Path,
    runner_kind: str = "wine",
    *,
    env: Optional[Mapping[str, str]] = None,
) -> Dict[str, object]:
    """
    DE: Prüft, ob die nativen 32-Bit-DX9-Shader-DLLs (d3dcompiler_43.dll, d3dx9_43.dll)
        im Prefix installiert sind und ob d3dcompiler_43 auf 'native' steht.
        WINEDLLOVERRIDES hat dabei wie in Wine Vorrang vor user.reg.
        Fehlt natives d3dcompiler_43, nutzt Wine seinen Builtin-Compiler über vkd3d-shader
        (D3DCompile2VKD3D), was beim Spielstart zu 'd3dbc_operand_from_vsir' / OOM-Crash führt.
    EN: Check whether native 32-bit DX9 shader DLLs (d3dcompiler_43.dll, d3dx9_43.dll)
        are installed in the prefix and whether d3dcompiler_43 is overridden to 'native'.
        WINEDLLOVERRIDES takes precedence over user.reg, matching Wine's runtime behavior.
        Without native d3dcompiler_43, Wine falls back to its builtin vkd3d-shader compiler
        (D3DCompile2VKD3D), causing 'd3dbc_operand_from_vsir' / OOM crashes on startup.
    """
    sys_dir = _prefix_windows_32_dir(prefix_dir, runner_kind)
    has_d3dcompiler = bool(sys_dir and _is_native_windows_dll(sys_dir / "d3dcompiler_43.dll"))
    has_d3dx9 = bool(sys_dir and _is_native_windows_dll(sys_dir / "d3dx9_43.dll"))
    active_env = os.environ if env is None else env
    env_overrides = str(active_env.get("WINEDLLOVERRIDES", ""))
    env_mode = _winedlloverrides_get_mode(env_overrides, "d3dcompiler_43")
    if env_mode is not None:
        has_override = env_mode in ("n", "native", "n,b", "native,builtin")
    else:
        has_override = _has_dll_override_in_user_reg(prefix_dir, "d3dcompiler_43", runner_kind)
    missing_verbs: List[str] = []
    if not has_d3dcompiler:
        missing_verbs.append("d3dcompiler_43")
    if not has_d3dx9:
        missing_verbs.append("d3dx9")
    return {
        "system_dir": sys_dir,
        "has_d3dcompiler_43": has_d3dcompiler,
        "has_d3dx9_43": has_d3dx9,
        "has_d3dcompiler_43_override": has_override,
        "missing_verbs": missing_verbs,
        "needs_override_env": has_d3dcompiler and not has_override,
    }


def _ensure_prefix_winetricks_verbs(
    prefix_dir: pathlib.Path,
    runner_path: pathlib.Path,
    env: Dict[str, str],
    verbs: List[str],
    *,
    auto_install_protontricks: bool = True,
) -> bool:
    """
    DE: Installiert fehlende winetricks-Verbs (über natives winetricks oder Protontricks-Flatpak)
        und aktualisiert die Marker-Datei .ares35-winetricks-done ohne bestehende Einträge zu verlieren.
    EN: Install missing winetricks verbs (via native winetricks or Protontricks Flatpak)
        and update .ares35-winetricks-done without losing previously recorded entries.
    """
    unique_verbs = [v for i, v in enumerate(verbs) if v and v not in verbs[:i]]
    if not unique_verbs:
        return True
    wt_cmd, wt_label = _resolve_winetricks_command(
        prefix_dir,
        runner_path,
        auto_install_protontricks=auto_install_protontricks,
    )
    if not wt_cmd:
        print(
            "Note: Neither 'winetricks' (+ cabextract) nor Protontricks Flatpak was found.\n"
            "  • Steam Deck / SteamOS: Install 'Protontricks' from Discover (or run:\n"
            "    flatpak install --user flathub com.github.Matoking.protontricks)\n"
            "  • Desktop Linux: Install 'winetricks' and 'cabextract', then run:\n"
            f"    WINE=\"{runner_path}\" WINEARCH=win32 WINEPREFIX=\"{prefix_dir}\" winetricks -q {' '.join(unique_verbs)}"
        )
        return False

    print(f"Installing {' '.join(unique_verbs)} via {wt_label} (fixes DX9 shader & culling issues)...")
    wt_env = env.copy()
    wt_env["WINE"] = str(runner_path)
    wt_res = subprocess.run([*wt_cmd, "-q", *unique_verbs], env=wt_env)
    if wt_res.returncode == 0:
        wt_marker = prefix_dir / ".ares35-winetricks-done"
        existing: List[str] = []
        if wt_marker.is_file():
            try:
                existing = wt_marker.read_text(encoding="utf-8", errors="replace").split()
            except OSError:
                existing = []
        merged = existing + [v for v in unique_verbs if v not in existing]
        try:
            wt_marker.write_text(" ".join(merged) + "\n", encoding="utf-8")
        except OSError:
            pass
        print(f"{wt_label} completed successfully.")
        return True
    print(
        f"Note: {wt_label} exited with code {wt_res.returncode}. "
        f"If graphics/shader issues occur, run manually: winetricks -q {' '.join(unique_verbs)}"
    )
    return False


def setup_prefix(install_dir: pathlib.Path, prefix_dir: pathlib.Path, runner_path: pathlib.Path, runner_kind: str) -> None:
    print(f"Setting up prefix at: {prefix_dir}")
    print(f"Using runner: {runner_path} ({runner_kind})")
    env = build_runner_env(install_dir, prefix_dir, runner_kind)

    cer_path = install_dir / "server.cer"
    if cer_path.is_file():
        print("Installing server.cer into the certificate bundle and Wine registry (CurrentUser\\Root)...")
        rc = install_cert_in_wine_registry(install_dir, prefix_dir, runner_path, runner_kind, env)
        print(f"Certificate import finished (code {rc}; SSL_CERT_FILE bundle is also active).")
    else:
        print("Note: server.cer not present yet – please run 'install' first.")

    # Install d3dcompiler_43, d3dx9 & vcrun2008 via winetricks for 32-bit Wine
    # - d3dcompiler_43 & d3dx9 fix the DX9 tex2Dlod / vkd3d-shader compilation crash
    # - vcrun2008 (native msvcr90/msvcp90/vcomp90 OpenMP) fixes angle-dependent disappearing entities
    wt_marker = prefix_dir / ".ares35-winetricks-done"
    wt_done_text = ""
    if wt_marker.is_file():
        try:
            wt_done_text = wt_marker.read_text(encoding="utf-8", errors="replace")
        except OSError:
            wt_done_text = ""
    needed_verbs = [v for v in ("d3dcompiler_43", "d3dx9", "vcrun2008") if v not in wt_done_text]
    if runner_kind == "wine":
        # DE: Auch echte DLL-Präsenz prüfen, falls der Marker veraltet ist oder winetricks fehlgeschlagen war.
        # EN: Also verify actual DLL presence in case the marker is stale or a previous winetricks run failed.
        dx9_check = check_prefix_native_dx9_dlls(prefix_dir, runner_kind, env=env)
        for verb in dx9_check["missing_verbs"]:  # type: ignore[union-attr]
            if verb not in needed_verbs:
                needed_verbs.append(verb)
    if runner_kind == "wine" and needed_verbs:
        _ensure_prefix_winetricks_verbs(prefix_dir, runner_path, env, needed_verbs, auto_install_protontricks=True)

    # DE: Steam-Deck-Fixes sowie X11-Driver-Fokus-Fix (auch Arch + KDE Plasma Wayland).
    # EN: Steam Deck fixes plus X11 Driver focus fix (also on Arch + KDE Plasma Wayland).
    is_deck, deck_reason = detect_steam_deck(env=env)
    if is_deck:
        print(f"[Steam Deck] Detected ({deck_reason}) – applying Steam Deck prefix defaults.")
        ensure_steamdeck_x11_driver_reg(install_dir, prefix_dir, runner_path, runner_kind, env)
        ensure_steamdeck_game_configs(prefix_dir, runner_kind, env=env)
    else:
        apply_x11, x11_reason = should_apply_x11_focus_fix(env=env)
        if apply_x11:
            print(f"[X11 Focus Fix] Detected ({x11_reason}) – applying Wine X11 Driver focus fix.")
            ensure_steamdeck_x11_driver_reg(install_dir, prefix_dir, runner_path, runner_kind, env)

    # Check if Play.ps1 / Setup.ps1 exist and show any notable launch args
    play_ps1 = install_dir / "Play.ps1"
    if play_ps1.is_file():
        print(f"Note: Found {play_ps1.name} – extra launch parameters will be checked on launch.")


def to_wine_path(p: pathlib.Path) -> str:
    """
    DE: Wandelt einen absoluten Linux-Pfad in einen Wine-Z:-Pfad um.
    EN: Convert a Linux absolute path to a Wine Z: path.
    """
    resolved = str(p.resolve())
    return "Z:" + resolved.replace("/", "\\")


def write_firefall_ini(install_dir: pathlib.Path, address: str, handoff_email: str = "") -> pathlib.Path:
    """
    DE: Schreibt firefall.ini passend zu Play.ps1, damit FirefallClient.exe zu ARES-35 verbindet.
    EN: Write firefall.ini matching Play.ps1 so FirefallClient.exe connects to ARES-35.
    """
    asset_path = "Z:" + str((install_dir / "system" / "assetdb").resolve())
    auto_login_lines = ["[AutoLogin]", "MaxTimes = 0"]
    if handoff_email and "@" in handoff_email:
        auto_login_lines.append(f'Account = "{handoff_email}"')
    ini_text = "\r\n".join(
        [
            "[Config]",
            'PreCacheAssets = "false"',
            'RegistryBase = "ARES35-Online"',
            f'OperatorHost = "{address}:4410"',
            "[Engine]",
            "maxFpsLimit = 60",
            "[VOIP]",
            'PortRange = "19295-19301"',
            "[FilePaths]",
            'DBPath = "system/db"',
            f'AssetPath = "{asset_path}"',
            'ZonePath = "system/maps"',
            'WorldPath = "system/maps"',
            'VTLocalPath = "system/vt/static.vtex"',
            f'VTRemotePath = "http://{address}/vtex/%ENVMNEMONIC%-%BUILDNUM%/static.vtex"',
            'VGLocalPath = "system/vg/static.vgeo"',
            f'AssetStreamPath = "http://{address}/AssetStream/%ENVMNEMONIC%-%BUILDNUM%/"',
            'WritePath = "%LOCALAPPDATA%/Red 5 Studios/ARES35-Online/"',
            *auto_login_lines,
            "[Development]",
            "EnableDevMode = true",
            "showConsole = false",
            "[UI]",
            "PlayIntroMovie = false",
            "[Debug]",
            'LogLevel-GAME = "debug"',
            "",
        ]
    )
    ini_path = install_dir / "firefall.ini"
    ini_path.write_text(ini_text, encoding="ascii")
    return ini_path


def clear_firefall_ini_account(install_dir: pathlib.Path) -> None:
    ini_path = install_dir / "firefall.ini"
    if not ini_path.is_file():
        return
    try:
        lines = ini_path.read_text(encoding="ascii", errors="replace").splitlines()
        out: List[str] = []
        section = ""
        for line in lines:
            t = line.strip()
            if t.startswith("[") and t.endswith("]"):
                section = t[1:-1]
            if section == "AutoLogin" and re.match(r"^Account\s*=", t):
                continue
            out.append(line)
        ini_path.write_text("\r\n".join(out) + "\r\n", encoding="ascii")
    except Exception:
        pass


def _disable_d3d9_shim_if_dxvk(install_dir: pathlib.Path, prefix_dir: pathlib.Path) -> bool:
    """
    DE: Wenn DXVKs 32-Bit-d3d9.dll im Wine-Prefix liegt, kollidiert Firefalls lokale
        system/bin/d3d9.dll (d3d9shim/gatefix, ~19 KB) mit DXVK und führt zum sofortigen
        Start-Crash. Wird hier automatisch in d3d9.dll.gatefix.bak umbenannt.
    EN: When DXVK's 32-bit d3d9.dll is installed in the Wine prefix, Firefall's local
        system/bin/d3d9.dll (d3d9shim/gatefix, ~19 KB) collides with DXVK and causes an
        immediate crash on startup. Rename it to d3d9.dll.gatefix.bak automatically.
    """
    dxvk_dll = prefix_dir / "drive_c" / "windows" / "system32" / "d3d9.dll"
    shim_dll = install_dir / "system" / "bin" / "d3d9.dll"
    try:
        if (
            dxvk_dll.is_file()
            and dxvk_dll.stat().st_size > 1_000_000
            and shim_dll.is_file()
            and shim_dll.stat().st_size < 200_000
        ):
            bak = shim_dll.with_name("d3d9.dll.gatefix.bak")
            os.replace(shim_dll, bak)
            print(f"[DXVK Guard] Renamed local d3d9.dll shim -> {bak.name}")
            return True
    except Exception as exc:
        print(f"Note: Could not rename system/bin/d3d9.dll: {exc}", file=sys.stderr)
    return False


def play_game(
    cfg: LauncherConfig,
    install_dir: pathlib.Path,
    prefix_dir: pathlib.Path,
    auth: AuthSession,
    runner_path: pathlib.Path,
    runner_kind: str,
    extra_args: List[str],
    debug: bool = False,
    on_status: Optional[object] = None,
    on_launched: Optional[object] = None,
) -> int:
    def _status(msg: str, kind: str = "info") -> None:
        if callable(on_status):
            try:
                on_status(msg, kind)
            except Exception:
                pass

    exe = install_dir / "system" / "bin" / "FirefallClient.exe"
    if not exe.is_file():
        raise FileNotFoundError(
            f"Game not found: {exe}. Please run 'install' first."
        )

    print("Requesting launch ticket from ARES-35 server...")
    _status("REQUESTING LAUNCH TICKET...", "info")
    lt = request_launch_ticket(cfg, auth)
    handoff_email = ""
    renew_offer = bool(lt.get("renew_offer"))

    if lt["ok"]:
        print("Launch ticket received!")
        q = lt.get("queue")
        if isinstance(q, dict) and q.get("position"):
            if q.get("held"):
                print("A server slot is reserved for you – please log in inside the game now!")
                _status("SLOT RESERVED – PLEASE LOG IN IN-GAME", "ok")
            else:
                qmsg = (
                    f"Server full: position {q.get('position')} in queue "
                    f"(approx. {q.get('waitMinutes', '?')} min)."
                )
                print(qmsg)
                _status(qmsg, "warn")
        if lt.get("handoff"):
            handoff_email = auth.login
    elif lt["status"] == 404:
        print("Server does not use launch tickets (404) – launching directly.")
    else:
        raise RuntimeError(
            f"Launch ticket rejected (HTTP {lt['status']}): {lt.get('message') or lt.get('error')}"
        )

    write_firefall_ini(install_dir, cfg.address, handoff_email=handoff_email)
    _disable_d3d9_shim_if_dxvk(install_dir, prefix_dir)
    orig_ld_library_path = os.environ.get("LD_LIBRARY_PATH", "")
    env = build_runner_env(install_dir, prefix_dir, runner_kind, for_game=True, debug=debug)
    env["SteamAppId"] = "227700"

    # DE: Vor dem Start prüfen, ob native DX9-Shader-DLLs (d3dcompiler_43, d3dx9) im Wine-Prefix
    #     vorhanden sind. Ohne natives d3dcompiler_43 nutzt Wine vkd3d-shader (D3DCompile2VKD3D),
    #     was zu 'd3dbc_operand_from_vsir' / OOM-Crash (+ ggf. pdh.dll.PdhExpandWildCardPathHA) führt.
    # EN: Pre-launch check for native DX9 shader DLLs (d3dcompiler_43, d3dx9) in the Wine prefix.
    #     Without native d3dcompiler_43, Wine uses vkd3d-shader (D3DCompile2VKD3D), causing
    #     'd3dbc_operand_from_vsir' / OOM crashes (often followed by pdh.dll.PdhExpandWildCardPathHA).
    if runner_kind == "wine":
        dx9_check = check_prefix_native_dx9_dlls(prefix_dir, runner_kind, env=env)
        missing_dx9: List[str] = list(dx9_check["missing_verbs"])  # type: ignore[arg-type]
        skip_autofix = str(env.get("ARES35_SKIP_DX9_AUTOFIX", "0")).strip().lower() in ("1", "true", "yes", "on")
        if missing_dx9:
            print(
                f"[DX9 Shader Check] WARNING: Native DLL(s) missing in prefix: {', '.join(missing_dx9)}. "
                "Wine's builtin d3dcompiler_43 uses vkd3d-shader and can crash with "
                "'d3dbc_operand_from_vsir' / OOM (often followed by pdh.dll.PdhExpandWildCardPathHA)."
            )
            if not skip_autofix:
                _status(f"INSTALLING {', '.join(missing_dx9).upper()}...", "info")
                _ensure_prefix_winetricks_verbs(
                    prefix_dir,
                    runner_path,
                    env,
                    missing_dx9,
                    auto_install_protontricks=True,
                )
                dx9_check = check_prefix_native_dx9_dlls(prefix_dir, runner_kind, env=env)
                missing_dx9 = list(dx9_check["missing_verbs"])  # type: ignore[arg-type]
                if missing_dx9:
                    print(
                        f"[DX9 Shader Check] WARNING: Still missing {', '.join(missing_dx9)} after auto-repair attempt. "
                        "Run 'python3 ares35-linux.py setup-prefix' or install them via winetricks/Protontricks."
                    )
        if dx9_check["needs_override_env"]:
            before_ovr = env.get("WINEDLLOVERRIDES", "")
            after_ovr = _merge_winedlloverride(before_ovr, "d3dcompiler_43", "n,b")
            if after_ovr != before_ovr:
                env["WINEDLLOVERRIDES"] = after_ovr
                action = "Updated" if _winedlloverrides_get_mode(before_ovr, "d3dcompiler_43") is not None else "Added"
                print(f"[DX9 Shader Check] {action} WINEDLLOVERRIDES entry: d3dcompiler_43=n,b")

    # Ensure server.cer is imported into this prefix's Windows Root certificate store
    cer_path = install_dir / "server.cer"
    cert_marker = prefix_dir / ".ares35-cert-reg-installed"
    if cer_path.is_file() and not cert_marker.is_file():
        print("Importing server.cer into the Wine registry (CurrentUser\\Root)...")
        _status("IMPORTING CERTIFICATE INTO WINE...", "info")
        crc = install_cert_in_wine_registry(install_dir, prefix_dir, runner_path, runner_kind, env)
        print(f"Certificate import finished (code {crc}).")
    nested_warn = check_nested_wine_prefix_path(install_dir)
    if nested_warn:
        print(nested_warn)
    win_root = to_wine_path(install_dir)
    if len(win_root) > 45:
        print(
            f"Note: Path '{win_root}' is longer than 45 chars – "
            "Firefall's audio loader prefers short paths (e.g. ~/ARES35-Online or /mnt/games/ARES35-Online)."
        )
    game_args = [
        f"--rundir={win_root}",
        "--app=Firefall",
        "--sourcerev=0",
        "--buildnumber=1688",
        "--envmnemonic=beta-1688",
        "--envname=beta",
    ] + extra_args
    # DE: Steam-Deck-Erkennung sowie Arch+KDE-Wayland-Fokus-Fix & Runner-Hinweis.
    # EN: Steam Deck detection plus Arch+KDE Wayland focus fix & runner hint.
    is_deck, deck_reason = detect_steam_deck(env=env)
    if is_deck:
        print(f"[Steam Deck] Detected ({deck_reason}).")
        if _is_steamdeck_recommended_runner_path(runner_path):
            deck_mismatch = _steamdeck_runner_mismatch_reason(runner_path.parent.parent)
            if deck_mismatch:
                print(
                    f"[Steam Deck] WARNING: Runner '{runner_path}' has a version mismatch ({deck_mismatch}). "
                    "This can cause X11 BadWindow crashes! "
                    "Repair with: python3 ares35-linux.py install-runner"
                )
        ensure_steamdeck_x11_driver_reg(install_dir, prefix_dir, runner_path, runner_kind, env)
        ensure_steamdeck_game_configs(prefix_dir, runner_kind, env=env)
        for hint in check_steamdeck_kwin_hints(env=env):
            print(hint)
    else:
        apply_x11, x11_reason = should_apply_x11_focus_fix(env=env)
        if apply_x11:
            ensure_steamdeck_x11_driver_reg(install_dir, prefix_dir, runner_path, runner_kind, env)
            if is_kron4ek_proton_runner(runner_path):
                print(
                    f"[X11 Focus Fix ({x11_reason})] NOTE / HINWEIS: 'Wine-Proton (Kron4ek)' can freeze on Options "
                    "or block typing under Wayland/KDE Plasma. If that happens, install non-Proton Staging:\n"
                    f"  python3 ares35-linux.py install-runner --staging  ({KRON4EK_STEAMDECK_RUNNER_DIR_NAME})\n"
                    "  (Bei Freeze/Options-Problemen unter Wayland/KDE bitte auf wine-11.23-staging wechseln.)"
                )

    launch_cmd, launch_mode = build_game_launch_cmd(exe, game_args, runner_path, runner_kind, env=env)
    if launch_mode == "steamdeck-proton-no-explorer":
        print(
            "[Steam Deck] WARNING: 'Wine-Proton (Kron4ek)' is not recommended on Steam Deck "
            "(can cause blank blue Wine desktop / input freeze). Skipping 'explorer /desktop' wrapper."
        )
        print(
            f"[Steam Deck] Recommended runner: Kron4ek {KRON4EK_STEAMDECK_RUNNER_DIR_NAME} (non-Proton Staging). "
            "Install with: python3 ares35-linux.py install-runner"
        )
    elif launch_mode != "desktop-default":
        print(f"[Steam Deck] Launch mode: {launch_mode}")

    use_gs, gs_reason = should_use_gamescope(env=env)
    if use_gs:
        print(f"[Gamescope] Auto-enabled ({gs_reason}).")
    log_file = (install_dir / "ares35-debug.log") if debug else None
    if log_file:
        print(f"Writing debug log to: {log_file}")
    print(f"Launching FirefallClient.exe via {runner_path.name}...")
    _status("ARES-35 RUNNING...", "ok")
    proc = run_in_prefix(
        runner_path,
        runner_kind,
        env,
        launch_cmd,
        cwd=exe.parent,
        wait_children=True,
        log_file=log_file,
        use_gamescope=use_gs,
    )
    focus_helper_proc: Optional[subprocess.Popen] = None
    if launch_mode == "steamdeck-gamescope-explorer":
        focus_helper_proc = _start_steamdeck_focus_helper(proc.pid, orig_ld_library_path, env)
    if callable(on_launched):
        try:
            on_launched()
        except Exception:
            pass

    # Background ticket renewal while the game runs (every 8 min, max 6 times)
    stop_event = threading.Event()

    def renew_loop() -> None:
        renewals = 0
        interval = 90 if renew_offer else 480
        while not stop_event.wait(interval):
            if stop_event.is_set():
                return
            try:
                res = request_launch_ticket(cfg, auth, renew=True, spent=renew_offer)
                if res.get("ok"):
                    renewals += 1
                    print("\n[Launcher] Launch-Ticket im Hintergrund erneuert.")
                elif res.get("error") == "logged_in":
                    if not renew_offer:
                        return
                if renewals >= 10:
                    return
            except Exception:
                pass

    t = threading.Thread(target=renew_loop, daemon=True)
    t.start()
    try:
        rc = proc.wait()
        if runner_kind == "wine":
            wineserver = runner_path.parent / "wineserver"
            if wineserver.is_file():
                subprocess.run([str(wineserver), "-w"], env=env)
    finally:
        stop_event.set()
        if focus_helper_proc is not None and focus_helper_proc.poll() is None:
            try:
                focus_helper_proc.terminate()
                focus_helper_proc.wait(timeout=2)
            except Exception:
                try:
                    focus_helper_proc.kill()
                except Exception:
                    pass
        fh = getattr(proc, "_ares35_log_fh", None)
        if fh is not None:
            try:
                fh.close()
            except Exception:
                pass
        if handoff_email:
            clear_firefall_ini_account(install_dir)
    print(f"FirefallClient.exe exited (code {rc}).")
    return rc


# ---------------------------------------------------------------------------
# DE: GitHub-Update-Prüfung & 1-Klick-Selbst-Updater (ohne externe Pakete)
# EN: GitHub Update Check & 1-Click Self-Updater (zero external dependencies)
# ---------------------------------------------------------------------------

_PROTECTED_UPDATE_NAMES = {
    "ares35-local.json",
    "status-notes.md",
    ".git",
    ".ares35-launcher",
    ".ares35-mods",
    ".wine32-prefix",
    ".proton-prefix",
}


def _parse_semver(version_str: str) -> Tuple[int, ...]:
    """
    DE: Parst eine Versionsnummer wie 'v1.4.0' oder '1.4.2-beta' in ein Vergleichs-Tupel.
    EN: Parse a version string such as 'v1.4.0' or '1.4.2-beta' into a comparable int tuple.
    """
    cleaned = str(version_str or "").strip().lstrip("vV")
    nums = re.findall(r"\d+", cleaned.split("-", 1)[0])
    if not nums:
        return (0,)
    return tuple(int(n) for n in nums[:4])


def _is_newer_version(latest: str, current: str) -> bool:
    """
    DE: Gibt True zurück, wenn 'latest' semantisch neuer als 'current' ist.
    EN: Return True if 'latest' is semantically newer than 'current'.
    """
    a = list(_parse_semver(latest))
    b = list(_parse_semver(current))
    max_len = max(len(a), len(b))
    a.extend([0] * (max_len - len(a)))
    b.extend([0] * (max_len - len(b)))
    return tuple(a) > tuple(b)


def _is_safe_update_relpath(raw_name: str) -> Optional[pathlib.PurePosixPath]:
    """
    DE: Prüft einen ZIP-Eintrag auf Path-Traversal und schützt lokale Benutzerdateien.
    EN: Validate a ZIP member path against path traversal and protect local user files.
    """
    norm = raw_name.replace("\\", "/").strip("/")
    if not norm or raw_name.startswith(("/", "\\")):
        return None
    p = pathlib.PurePosixPath(norm)
    parts = p.parts
    if not parts:
        return None
    for seg in parts:
        if seg in ("", ".", "..") or ":" in seg:
            return None
        if seg.lower() in _PROTECTED_UPDATE_NAMES:
            return None
    return p


def _parse_sha256_text(text: str, expected_filename: str = "ARES35-Linux.zip") -> Optional[str]:
    """
    DE: Extrahiert den 64-stelligen SHA-256-Hash aus einer .sha256- oder SHA256SUMS-Datei.
    EN: Extract the 64-char SHA-256 digest from a .sha256 or SHA256SUMS file.
    """
    fallback: Optional[str] = None
    for line in text.splitlines():
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        m = re.match(r"^([0-9a-fA-F]{64})(?:\s+\*?(.+))?$", line)
        if not m:
            continue
        digest = m.group(1).lower()
        fname = (m.group(2) or "").strip()
        if fname and pathlib.PurePosixPath(fname.replace("\\", "/")).name.lower() == expected_filename.lower():
            return digest
        if fallback is None:
            fallback = digest
    return fallback


def check_for_script_update(timeout: float = 5.0) -> Dict[str, object]:
    """
    DE: Prüft über die öffentliche GitHub-Releases-API, ob eine neuere Version
        von ARES-35-Linux verfügbar ist. Blockiert nicht lange und wirft keine Exception.
    EN: Query the public GitHub Releases API to check whether a newer version of
        ARES-35-Linux is available. Uses a short timeout and never raises.
    """
    result: Dict[str, object] = {
        "current": SCRIPT_VERSION,
        "latest": "",
        "update_available": False,
        "download_url": GITHUB_LATEST_ZIP_URL,
        "sha256_url": "",
        "release_url": f"https://github.com/{GITHUB_REPO}/releases/latest",
        "release_notes": "",
        "error": "",
    }
    req = urllib.request.Request(
        GITHUB_RELEASES_API,
        headers={
            "User-Agent": f"ARES35-Linux/{SCRIPT_VERSION}",
            "Accept": "application/vnd.github+json",
        },
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            data = json.loads(resp.read().decode("utf-8", errors="replace"))
    except urllib.error.HTTPError as exc:
        if exc.code == 404:
            result["error"] = "No GitHub release published yet."
        else:
            result["error"] = f"GitHub API HTTP {exc.code}: {exc.reason}"
        return result
    except Exception as exc:
        result["error"] = f"Update check failed: {exc}"
        return result

    tag = str(data.get("tag_name") or data.get("name") or "").strip()
    latest = tag.lstrip("vV")
    result["latest"] = latest
    result["release_url"] = str(data.get("html_url") or result["release_url"])
    result["release_notes"] = str(data.get("body") or "").strip()

    assets = data.get("assets") or []
    if isinstance(assets, list):
        for asset in assets:
            if not isinstance(asset, dict):
                continue
            name = str(asset.get("name") or "")
            url = str(asset.get("browser_download_url") or "")
            if not url:
                continue
            lname = name.lower()
            if lname == "ares35-linux.zip":
                result["download_url"] = url
            elif lname in ("ares35-linux.zip.sha256", "sha256sums.txt"):
                if not result["sha256_url"] or lname == "ares35-linux.zip.sha256":
                    result["sha256_url"] = url

    if latest:
        result["update_available"] = _is_newer_version(latest, SCRIPT_VERSION)
    return result


def self_update_scripts(
    force: bool = False,
    check_info: Optional[Dict[str, object]] = None,
    target_dir: Optional[pathlib.Path] = None,
    emit_log: Optional[object] = None,
) -> Dict[str, object]:
    """
    DE: Lädt das neueste ARES35-Linux.zip-Release von GitHub herunter, prüft (falls vorhanden)
        die SHA-256-Prüfsumme und ersetzt atomar alle Skript-/Doku-Dateien im Skriptordner.
        Spiel-Dateien, .wine32-prefix, ares35-local.json und Mods bleiben unberührt.
    EN: Download the latest ARES35-Linux.zip release from GitHub, verify SHA-256 (if published),
        and atomically replace the script/doc files in the script directory.
        Game files, .wine32-prefix, ares35-local.json, and mods are never touched.
    """
    def _log(msg: str) -> None:
        if callable(emit_log):
            emit_log(msg)
        else:
            print(msg)

    info = dict(check_info) if isinstance(check_info, dict) else check_for_script_update(timeout=10.0)
    if info.get("error") and not force:
        raise RuntimeError(str(info["error"]))

    latest = str(info.get("latest") or "")
    update_available = bool(info.get("update_available"))
    release_url = str(info.get("release_url") or f"https://github.com/{GITHUB_REPO}/releases/latest")
    if not update_available and not force:
        msg = f"Already up to date (v{SCRIPT_VERSION})."
        _log(msg)
        return {
            "updated": False,
            "from_version": SCRIPT_VERSION,
            "to_version": latest or SCRIPT_VERSION,
            "files_updated": 0,
            "release_url": release_url,
            "message": msg,
        }

    download_url = str(info.get("download_url") or GITHUB_LATEST_ZIP_URL)
    sha256_url = str(info.get("sha256_url") or "")
    dest_dir = (target_dir or pathlib.Path(__file__).resolve().parent).resolve()

    if not os.access(dest_dir, os.W_OK):
        raise RuntimeError(f"Script directory is not writable: {dest_dir}")

    _log(f"Downloading ARES-35 Linux update ({latest or 'latest'}) from {download_url} ...")

    with tempfile.TemporaryDirectory(prefix="ares35-selfupdate-") as tmp_str:
        tmp_dir = pathlib.Path(tmp_str)
        zip_path = tmp_dir / "ARES35-Linux.zip"

        req = urllib.request.Request(
            download_url,
            headers={"User-Agent": f"ARES35-Linux/{SCRIPT_VERSION}"},
        )
        hasher = hashlib.sha256()
        with urllib.request.urlopen(req, timeout=60) as resp, zip_path.open("wb") as out:
            while True:
                chunk = resp.read(65536)
                if not chunk:
                    break
                out.write(chunk)
                hasher.update(chunk)
        actual_sha = hasher.hexdigest().lower()

        if sha256_url:
            _log("Verifying SHA-256 checksum...")
            sha_req = urllib.request.Request(
                sha256_url,
                headers={"User-Agent": f"ARES35-Linux/{SCRIPT_VERSION}"},
            )
            with urllib.request.urlopen(sha_req, timeout=15) as sresp:
                sha_text = sresp.read().decode("utf-8", errors="replace")
            expected_sha = _parse_sha256_text(sha_text, "ARES35-Linux.zip")
            if not expected_sha:
                raise RuntimeError("Could not parse SHA-256 checksum from release asset.")
            if actual_sha != expected_sha:
                raise RuntimeError(
                    f"SHA-256 mismatch! Expected {expected_sha}, got {actual_sha}. Update aborted."
                )
            _log(f"SHA-256 verified: {actual_sha[:16]}...")

        updated_count = 0
        with zipfile.ZipFile(zip_path, "r") as zf:
            members = zf.infolist()
            # DE: Optionalen gemeinsamen Top-Level-Ordner (z. B. 'ARES35-Linux/') erkennen.
            # EN: Detect optional common top-level wrapper folder (e.g. 'ARES35-Linux/').
            file_members = [m for m in members if not m.is_dir()]
            if not file_members:
                raise RuntimeError("Downloaded archive contains no files.")
            top_prefixes = {
                m.filename.replace("\\", "/").split("/", 1)[0]
                for m in file_members
                if "/" in m.filename.replace("\\", "/")
            }
            strip_prefix = ""
            if len(top_prefixes) == 1 and all(
                "/" in m.filename.replace("\\", "/") for m in file_members
            ):
                candidate = next(iter(top_prefixes))
                if candidate.lower() in ("ares35-linux", "ares-35-linux"):
                    strip_prefix = candidate + "/"

            # DE: Erst alle Pfade validieren, bevor eine einzige Datei geschrieben wird.
            # EN: Validate all archive paths before writing any file to disk.
            staged: List[Tuple[zipfile.ZipInfo, pathlib.Path]] = []
            for m in file_members:
                raw = m.filename.replace("\\", "/")
                if strip_prefix and raw.startswith(strip_prefix):
                    raw = raw[len(strip_prefix):]
                rel = _is_safe_update_relpath(raw)
                if rel is None:
                    raise RuntimeError(f"Unsafe or protected path in update archive: {m.filename}")
                target_file = (dest_dir / pathlib.Path(*rel.parts)).resolve()
                try:
                    target_file.relative_to(dest_dir)
                except ValueError as exc:
                    raise RuntimeError(f"Path escapes script directory: {m.filename}") from exc
                staged.append((m, target_file))

            # DE: Atomares Ersetzen jeder Datei via temporärer Datei + os.replace().
            # EN: Atomically replace each file via temporary file + os.replace().
            for m, target_file in staged:
                target_file.parent.mkdir(parents=True, exist_ok=True)
                data = zf.read(m)
                tmp_target = target_file.parent / f".{target_file.name}.update.tmp"
                tmp_target.write_bytes(data)
                if target_file.suffix == ".py" or (m.external_attr >> 16) & 0o111:
                    os.chmod(tmp_target, 0o755)
                else:
                    os.chmod(tmp_target, 0o644)
                os.replace(tmp_target, target_file)
                updated_count += 1

    new_ver = latest or SCRIPT_VERSION
    msg = f"Updated ARES-35 Linux to v{new_ver} ({updated_count} files updated in {dest_dir})."
    _log(msg)
    return {
        "updated": True,
        "from_version": SCRIPT_VERSION,
        "to_version": new_ver,
        "files_updated": updated_count,
        "release_url": release_url,
        "message": msg,
    }


# ---------------------------------------------------------------------------
# Offline Self-Test
# ---------------------------------------------------------------------------

def run_selftest(ps1_path: Optional[pathlib.Path]) -> None:
    print(f"Running offline self-test (ARES-35 Linux v{SCRIPT_VERSION}, repo: {GITHUB_REPO})...")
    # 1. Test Red5 UID & key derivation determinism
    uid = red5_account_uid("Pilot@Example.COM")
    assert uid == red5_account_uid("pilot@example.com"), "UID must be case-insensitive"
    key = red5_account_key("pilot@example.com", "SecretPass123!")
    assert len(key) == 40 and re.fullmatch(r"[0-9a-f]{40}", key.decode("ascii")), "Key must be 40 hex chars"
    canon = red5_canonical(1700000000, "0123456789abcdef", uid, "127.0.0.1", "/lab/v1/download-ticket", b"")
    sig = red5_signature_header(key, canon)
    assert sig.startswith("Red5 ") and "cid=0" in sig, "Invalid Red5 signature format"
    print("  [OK] Red5 account key & HMAC-SHA1 signature")

    # 2. Test path safety rules
    assert is_safe_manifest_path("system/bin/FirefallClient.exe", "F")
    assert is_safe_manifest_path("server.cer", "F")
    assert is_safe_manifest_path("system/fx/test.pfx", "F")
    assert not is_safe_manifest_path("../evil.exe", "F")
    assert not is_safe_manifest_path("lan-client.json", "F")
    assert not is_safe_manifest_path("system/secret.key", "F")
    assert _is_newer_version("1.4.1", "1.4.0")
    assert not _is_newer_version("1.4.0", "1.4.0")
    assert _is_safe_update_relpath("ares35-linux.py") is not None
    assert _is_safe_update_relpath("mod-manager/ares35-mods.py") is not None
    assert _is_safe_update_relpath("../evil.py") is None
    assert _is_safe_update_relpath("ares35-local.json") is None
    print("  [OK] Manifest & self-updater path safety")

    # 3. Test config parsing if ps1 found
    if ps1_path and ps1_path.is_file():
        cfg = parse_ps1_config(ps1_path)
        assert cfg.address and cfg.path_key and cfg.certificate_pin
        # Check RSA XML parsing
        root = ET.fromstring(cfg.public_key_xml)
        assert root.findtext("Modulus") and root.findtext("Exponent")
        print(f"  [OK] Config loaded from {ps1_path.name} (Launcher v{cfg.launcher_version}, TLS={cfg.tls}, Tickets={cfg.tickets})")
    else:
        print("  [INFO] No ARES35-Launcher.ps1 specified – skipping config test.")

    # 4. Steam Deck detection & launch command gating (offline, synthetic fixtures)
    with tempfile.TemporaryDirectory() as td:
        td_path = pathlib.Path(td)
        fake_dmi_lcd = td_path / "dmi_lcd"
        fake_dmi_lcd.mkdir()
        (fake_dmi_lcd / "board_vendor").write_text("Valve\n", encoding="utf-8")
        (fake_dmi_lcd / "product_name").write_text("Jupiter\n", encoding="utf-8")

        fake_dmi_oled = td_path / "dmi_oled"
        fake_dmi_oled.mkdir()
        (fake_dmi_oled / "sys_vendor").write_text("Valve\n", encoding="utf-8")
        (fake_dmi_oled / "product_name").write_text("Galileo\n", encoding="utf-8")

        fake_dmi_desktop = td_path / "dmi_desktop"
        fake_dmi_desktop.mkdir()
        (fake_dmi_desktop / "board_vendor").write_text("ASUSTeK COMPUTER INC.\n", encoding="utf-8")
        (fake_dmi_desktop / "product_name").write_text("ROG STRIX B550\n", encoding="utf-8")

        fake_os_deck = td_path / "os_deck"
        fake_os_deck.write_text('ID=steamos\nVARIANT_ID="steamdeck"\n', encoding="utf-8")
        fake_os_desktop = td_path / "os_desktop"
        fake_os_desktop.write_text("ID=fedora\nVARIANT_ID=workstation\n", encoding="utf-8")

        assert detect_steam_deck(env={}, dmi_dir=fake_dmi_lcd, os_release_path=fake_os_desktop)[0] is True
        assert detect_steam_deck(env={}, dmi_dir=fake_dmi_oled, os_release_path=fake_os_desktop)[0] is True
        assert detect_steam_deck(env={}, dmi_dir=fake_dmi_desktop, os_release_path=fake_os_deck)[0] is True
        assert detect_steam_deck(env={}, dmi_dir=fake_dmi_desktop, os_release_path=fake_os_desktop)[0] is False
        assert detect_steam_deck(env={"ARES35_FORCE_STEAMDECK": "1"}, dmi_dir=fake_dmi_desktop, os_release_path=fake_os_desktop)[0] is True
        assert detect_steam_deck(env={"ARES35_FORCE_STEAMDECK": "0"}, dmi_dir=fake_dmi_lcd, os_release_path=fake_os_deck)[0] is False

        dummy_exe = pathlib.Path("/tmp/FirefallClient.exe")
        dummy_args = ["--app=Firefall"]
        # Desktop Linux stays untouched
        cmd_d, mode_d = build_game_launch_cmd(dummy_exe, dummy_args, pathlib.Path("/usr/bin/wine"), "wine", env={}, dmi_dir=fake_dmi_desktop, os_release_path=fake_os_desktop)
        assert mode_d == "desktop-default" and cmd_d == [str(dummy_exe), "--app=Firefall"]
        # Steam Deck Desktop Mode wraps in explorer virtual desktop
        cmd_sd, mode_sd = build_game_launch_cmd(dummy_exe, dummy_args, pathlib.Path("/usr/bin/wine"), "wine", env={}, dmi_dir=fake_dmi_oled, os_release_path=fake_os_desktop)
        assert mode_sd == "steamdeck-desktop-explorer" and cmd_sd[:2] == ["explorer", "/desktop=ARES35,1280x800"]
        # Steam Deck Gaming Mode (non-Proton Wine) uses gamescope-explorer + focus helper (avoids whitescreen)
        cmd_gm, mode_gm = build_game_launch_cmd(dummy_exe, dummy_args, pathlib.Path("/usr/bin/wine"), "wine", env={"GAMESCOPE_WAYLAND_DISPLAY": "gamescope-0"}, dmi_dir=fake_dmi_oled, os_release_path=fake_os_desktop)
        assert mode_gm == "steamdeck-gamescope-explorer" and cmd_gm[:2] == ["explorer", "/desktop=ARES35,1280x800"]
        # Steam Deck Gaming Mode with explicit opt-out launches directly in Gamescope
        cmd_gmd, mode_gmd = build_game_launch_cmd(dummy_exe, dummy_args, pathlib.Path("/usr/bin/wine"), "wine", env={"GAMESCOPE_WAYLAND_DISPLAY": "gamescope-0", "ARES35_STEAMDECK_DESKTOP": "0"}, dmi_dir=fake_dmi_oled, os_release_path=fake_os_desktop)
        assert mode_gmd == "steamdeck-gamescope" and cmd_gmd == [str(dummy_exe), "--app=Firefall"]
        # Existing manual wine-steamdeck wrapper is never double-wrapped
        cmd_wr, mode_wr = build_game_launch_cmd(dummy_exe, dummy_args, pathlib.Path("/home/deck/bin/wine-steamdeck"), "wine", env={}, dmi_dir=fake_dmi_oled, os_release_path=fake_os_desktop)
        assert mode_wr == "steamdeck-wrapper" and cmd_wr == [str(dummy_exe), "--app=Firefall"]
        # Explicit opt-out disables virtual desktop wrapper
        cmd_off, mode_off = build_game_launch_cmd(dummy_exe, dummy_args, pathlib.Path("/usr/bin/wine"), "wine", env={"ARES35_STEAMDECK_DESKTOP": "0"}, dmi_dir=fake_dmi_oled, os_release_path=fake_os_desktop)
        assert mode_off == "steamdeck-desktop-explorer-disabled" and cmd_off == [str(dummy_exe), "--app=Firefall"]
        # Wine-Proton (Kron4ek) on Steam Deck skips explorer /desktop to avoid blank blue desktop
        cmd_kp, mode_kp = build_game_launch_cmd(
            dummy_exe,
            dummy_args,
            pathlib.Path("/home/deck/.local/share/ares35-linux/runners/Wine-Proton (Kron4ek) Latest/bin/wine"),
            "wine",
            env={},
            dmi_dir=fake_dmi_lcd,
            os_release_path=fake_os_desktop,
        )
        assert mode_kp == "steamdeck-proton-no-explorer" and cmd_kp == [str(dummy_exe), "--app=Firefall"]
        # Recommended Steam Deck runner (wine-11.23-staging) uses explorer /desktop in Desktop Mode
        cmd_st, mode_st = build_game_launch_cmd(
            dummy_exe,
            dummy_args,
            pathlib.Path("/home/deck/.local/share/ares35-linux/runners/wine-11.23-staging/bin/wine"),
            "wine",
            env={},
            dmi_dir=fake_dmi_lcd,
            os_release_path=fake_os_desktop,
        )
        assert mode_st == "steamdeck-desktop-explorer" and cmd_st[:2] == ["explorer", "/desktop=ARES35,1280x800"]

        # X11 driver marker migration check (v1.5.7 Y/Y marker migrates back to verified N/N)
        x11_marker = td_path / ".ares35-steamdeck-x11-reg-installed"
        x11_marker.write_text("UseTakeFocus=Y\nGrabFullscreen=Y\n", encoding="utf-8")
        assert _steamdeck_x11_marker_is_current(x11_marker) is False
        x11_marker.write_text("UseTakeFocus=N\nGrabFullscreen=N\n", encoding="utf-8")
        assert _steamdeck_x11_marker_is_current(x11_marker) is True
        # Version boundary helper check for verified tag 11.23
        assert _version_token_matches("wine-11.23 (Staging)", "11.23") is True
        assert _version_token_matches("wine-11.230 (Staging)", "11.23") is False
        assert _version_token_matches("wine-11.12 (Staging)", "11.23") is False
        # d3d9=n override merge preserves Steam pre-set overrides
        assert _merge_winedlloverride("winemenubuilder.exe=d", "d3d9", "n") == "winemenubuilder.exe=d;d3d9=n"
        # Username digit / special-character warning check
        assert username_has_digits_or_special("PlayerName") is False
        assert username_has_digits_or_special("Player@example.com") is False
        assert username_has_digits_or_special("Player1") is True
        assert username_has_digits_or_special("Player_One") is True
        assert username_has_digits_or_special("player.one@example.com") is True
        assert username_has_digits_or_special("player123@example.com") is True

        # Cross-distro X11 focus fix (Steam Deck + Arch/KDE Wayland) & libXi.so.6 checks
        fake_os_arch = td_path / "os-release-arch"
        fake_os_arch.write_text('ID=arch\nNAME="Arch Linux"\n', encoding="utf-8")
        fake_os_fedora = td_path / "os-release-fedora"
        fake_os_fedora.write_text('ID=fedora\nNAME="Fedora Linux"\n', encoding="utf-8")
        fake_os_pop = td_path / "os-release-pop"
        fake_os_pop.write_text('ID=pop\nID_LIKE="ubuntu debian"\n', encoding="utf-8")
        assert should_apply_x11_focus_fix(
            env={"WAYLAND_DISPLAY": "wayland-0", "XDG_CURRENT_DESKTOP": "KDE"},
            dmi_dir=fake_dmi_desktop,
            os_release_path=fake_os_arch,
        ) == (True, "arch-kde-wayland")
        assert should_apply_x11_focus_fix(
            env={"XDG_SESSION_TYPE": "x11", "XDG_CURRENT_DESKTOP": "KDE"},
            dmi_dir=fake_dmi_desktop,
            os_release_path=fake_os_arch,
        ) == (False, "")
        assert should_apply_x11_focus_fix(
            env={"WAYLAND_DISPLAY": "wayland-0", "XDG_CURRENT_DESKTOP": "KDE"},
            dmi_dir=fake_dmi_desktop,
            os_release_path=fake_os_fedora,
        ) == (False, "")
        fake_os_bazzite = td_path / "os-release-bazzite"
        fake_os_bazzite.write_text("ID=bazzite\nID_LIKE=fedora\n", encoding="utf-8")
        assert should_apply_x11_focus_fix(
            env={"WAYLAND_DISPLAY": "wayland-0", "XDG_CURRENT_DESKTOP": "KDE"},
            dmi_dir=fake_dmi_desktop,
            os_release_path=fake_os_bazzite,
        ) == (True, "bazzite-kde-wayland")
        assert should_apply_x11_focus_fix(
            env={"XDG_SESSION_TYPE": "x11", "XDG_CURRENT_DESKTOP": "KDE"},
            dmi_dir=fake_dmi_desktop,
            os_release_path=fake_os_bazzite,
        ) == (False, "")
        assert should_apply_x11_focus_fix(
            env={"ARES35_X11_FOCUS_FIX": "0", "WAYLAND_DISPLAY": "wayland-0", "XDG_CURRENT_DESKTOP": "KDE"},
            dmi_dir=fake_dmi_desktop,
            os_release_path=fake_os_bazzite,
        ) == (False, "")
        assert check_nested_wine_prefix_path(pathlib.Path("/home/test/Games/ARES-35/drive_c/Program Files (x86)/ARES35-Online")) is not None
        assert check_nested_wine_prefix_path(pathlib.Path("/home/test/ARES35-Online")) is None
        assert should_apply_x11_focus_fix(
            env={"ARES35_X11_FOCUS_FIX": "1"},
            dmi_dir=fake_dmi_desktop,
            os_release_path=fake_os_fedora,
        ) == (True, "env:ARES35_X11_FOCUS_FIX=1")
        assert should_apply_x11_focus_fix(
            env={"ARES35_X11_FOCUS_FIX": "0", "WAYLAND_DISPLAY": "wayland-0", "XDG_CURRENT_DESKTOP": "KDE"},
            dmi_dir=fake_dmi_desktop,
            os_release_path=fake_os_arch,
        ) == (False, "")
        assert "lib32-libxi" in _libxi32_install_hint(os_release_path=fake_os_arch)
        assert "libxi6:i386" in _libxi32_install_hint(os_release_path=fake_os_pop)
        assert "libXi.i686" in _libxi32_install_hint(os_release_path=fake_os_fedora)

        # COSMIC Wayland detection, gamescope gating, resolution & install hints
        assert detect_cosmic_wayland(env={"WAYLAND_DISPLAY": "wayland-0", "XDG_CURRENT_DESKTOP": "COSMIC"}) == (True, "cosmic-wayland")
        assert detect_cosmic_wayland(env={"XDG_SESSION_TYPE": "x11", "XDG_CURRENT_DESKTOP": "COSMIC"}) == (False, "")
        assert should_apply_x11_focus_fix(
            env={"WAYLAND_DISPLAY": "wayland-0", "XDG_CURRENT_DESKTOP": "COSMIC"},
            dmi_dir=fake_dmi_desktop,
            os_release_path=fake_os_pop,
        ) == (True, "cosmic-wayland")
        assert should_use_gamescope(env={"WAYLAND_DISPLAY": "wayland-0", "XDG_CURRENT_DESKTOP": "COSMIC"}) == (True, "cosmic-wayland")
        assert should_use_gamescope(env={"WAYLAND_DISPLAY": "wayland-0", "XDG_CURRENT_DESKTOP": "COSMIC", "ARES35_GAMESCOPE": "0"}) == (False, "env:ARES35_GAMESCOPE=0")
        assert should_use_gamescope(env={"WAYLAND_DISPLAY": "wayland-0", "XDG_CURRENT_DESKTOP": "GNOME"}) == (False, "")
        assert should_use_gamescope(env={"WAYLAND_DISPLAY": "wayland-0", "XDG_CURRENT_DESKTOP": "GNOME", "ARES35_GAMESCOPE": "1"}) == (True, "env:ARES35_GAMESCOPE=1")
        assert should_use_gamescope(env={"GAMESCOPE_WAYLAND_DISPLAY": "gamescope-0", "ARES35_GAMESCOPE": "1"}) == (False, "already-in-gamescope")
        fake_xr = "DP-1 connected primary 2560x1440+0+0\nHDMI-1 connected 1920x1080+2560+0\n"
        assert detect_gamescope_resolution(env={}, xrandr_output=fake_xr) == (2560, 1440)
        assert detect_gamescope_resolution(env={"ARES35_GAMESCOPE_RES": "1280x720"}, xrandr_output=fake_xr) == (1280, 720)
        assert detect_gamescope_resolution(env={}, xrandr_output="") == (1920, 1080)
        assert "apt install gamescope" in _gamescope_install_hint(os_release_path=fake_os_pop)
        assert "pacman -S gamescope" in _gamescope_install_hint(os_release_path=fake_os_arch)
        assert "dnf install gamescope" in _gamescope_install_hint(os_release_path=fake_os_fedora)
        gs_hint_cosmic = check_gamescope_recommendation(
            env={"WAYLAND_DISPLAY": "wayland-0", "XDG_CURRENT_DESKTOP": "COSMIC"},
            os_release_path=fake_os_pop,
            gamescope_path="",
        )
        assert gs_hint_cosmic is not None and "sudo apt install gamescope" in gs_hint_cosmic
        assert check_gamescope_recommendation(
            env={"WAYLAND_DISPLAY": "wayland-0", "XDG_CURRENT_DESKTOP": "COSMIC"},
            os_release_path=fake_os_pop,
            gamescope_path="/usr/bin/gamescope",
        ) is None
        assert check_gamescope_recommendation(
            env={"WAYLAND_DISPLAY": "wayland-0", "XDG_CURRENT_DESKTOP": "GNOME"},
            os_release_path=fake_os_pop,
            gamescope_path="",
        ) is None

        # Multi-model AMD PCI string filter check (e.g. Navi 32 [Radeon RX 7700 XT / 7800 XT] + Raphael)
        import importlib.util
        hw_spec = importlib.util.spec_from_file_location(
            "ares35_hw_test",
            str(pathlib.Path(__file__).resolve().parent / "ares35-configure-hardware.py"),
        )
        if hw_spec and hw_spec.loader:
            hw_mod = importlib.util.module_from_spec(hw_spec)
            sys.modules["ares35_hw_test"] = hw_mod
            hw_spec.loader.exec_module(hw_mod)
            g_n32 = hw_mod.GPUInfo(
                card="card1", vendor="amd", vendor_id="1002", device_id="747e",
                pci_slot="03:00.0", name="Navi 32 [Radeon RX 7700 XT / 7800 XT]",
                boot_vga=False, is_igpu=False,
            )
            g_igpu = hw_mod.GPUInfo(
                card="card0", vendor="amd", vendor_id="1002", device_id="164e",
                pci_slot="19:00.0", name="Raphael",
                boot_vga=True, is_igpu=True,
            )
            assert hw_mod._extract_dxvk_filter_name(g_n32, [g_n32, g_igpu], vulkan_names=[]) == "Radeon RX"
            assert hw_mod._extract_dxvk_filter_name(
                g_n32,
                [g_n32, g_igpu],
                vulkan_names=["AMD Radeon RX 7800 XT (RADV NAVI32)", "AMD Radeon Graphics (RADV RAPHAEL_MENDOCINO)"],
            ) == "RX 7800"
            g_n31 = hw_mod.GPUInfo(
                card="card1", vendor="amd", vendor_id="1002", device_id="744c",
                pci_slot="03:00.0", name="Navi 31 [Radeon RX 7900 XT/7900 XTX/7900M]",
                boot_vga=False, is_igpu=False,
            )
            assert hw_mod._extract_dxvk_filter_name(g_n31, [g_n31, g_igpu], vulkan_names=[]) == "Radeon RX"
            g_6600m = hw_mod.GPUInfo(
                card="card1", vendor="amd", vendor_id="1002", device_id="73ff",
                pci_slot="03:00.0", name="Radeon RX 6600M",
                boot_vga=False, is_igpu=False,
            )
            assert hw_mod._extract_dxvk_filter_name(g_6600m, [g_6600m, g_igpu], vulkan_names=[]) == "RX 6600M"
            g_n22 = hw_mod.GPUInfo(
                card="card2", vendor="amd", vendor_id="1002", device_id="73df",
                pci_slot="05:00.0", name="Navi 22 [Radeon RX 6700/6700 XT/6750 XT / 6800M/6850M XT]",
                boot_vga=False, is_igpu=False,
            )
            assert hw_mod._extract_dxvk_filter_name(g_n22, [g_n22, g_n32], vulkan_names=[]) == "NAVI22"

        # DX9 native shader DLL & WINEDLLOVERRIDES checks (offline, synthetic prefixes)
        assert _winedlloverrides_has_native("d3d9=n;d3dcompiler_43=n", "d3dcompiler_43") is True
        assert _winedlloverrides_has_native("d3d9,d3dcompiler_43=n,b", "d3dcompiler_43") is True
        assert _winedlloverrides_has_native("d3dcompiler_43=b", "d3dcompiler_43") is False
        assert _winedlloverrides_has_native("d3d9=n", "d3dcompiler_43") is False
        assert _merge_winedlloverride("", "d3dcompiler_43", "n,b") == "d3dcompiler_43=n,b"
        assert _merge_winedlloverride("d3d9=n", "d3dcompiler_43", "n,b") == "d3d9=n;d3dcompiler_43=n,b"
        assert _merge_winedlloverride("d3d9=n;d3dcompiler_43=n", "d3dcompiler_43", "n,b") == "d3d9=n;d3dcompiler_43=n"
        assert _merge_winedlloverride("d3d9=n;d3dcompiler_43=b", "d3dcompiler_43", "n,b") == "d3d9=n;d3dcompiler_43=n,b"
        assert _merge_winedlloverride("d3d9,d3dcompiler_43=b", "d3dcompiler_43", "n,b") == "d3d9=b;d3dcompiler_43=n,b"

        fake_prefix = td_path / "wine_prefix"
        fake_sys32 = fake_prefix / "drive_c" / "windows" / "system32"
        fake_sys32.mkdir(parents=True)
        chk_empty = check_prefix_native_dx9_dlls(fake_prefix, "wine", env={})
        assert chk_empty["missing_verbs"] == ["d3dcompiler_43", "d3dx9"]
        assert chk_empty["needs_override_env"] is False

        # Wine builtin placeholder DLL or non-PE garbage (even if large) must NOT pass as native
        (fake_sys32 / "d3dcompiler_43.dll").write_bytes(b"Wine builtin DLL" + b"\x00" * 250_000)
        (fake_sys32 / "d3dx9_43.dll").write_bytes(b"MZ" + b"\x00" * 250_000)
        chk_builtin = check_prefix_native_dx9_dlls(fake_prefix, "wine", env={})
        assert chk_builtin["missing_verbs"] == ["d3dcompiler_43"]
        assert chk_builtin["needs_override_env"] is False

        (fake_sys32 / "d3dcompiler_43.dll").write_bytes(b"NOT_A_PE_FILE" + b"\x00" * 250_000)
        assert _is_native_windows_dll(fake_sys32 / "d3dcompiler_43.dll") is False

        # Native DLLs without override -> needs_override_env=True
        (fake_sys32 / "d3dcompiler_43.dll").write_bytes(b"MZ" + b"\x00" * 250_000)
        chk_no_ovr = check_prefix_native_dx9_dlls(fake_prefix, "wine", env={"WINEDLLOVERRIDES": "d3d9=n"})
        assert chk_no_ovr["missing_verbs"] == []
        assert chk_no_ovr["needs_override_env"] is True

        # Native override via user.reg clears needs_override_env, unless WINEDLLOVERRIDES overrides it to builtin
        (fake_prefix / "user.reg").write_text(
            '[Software\\\\Wine\\\\DllOverrides] 1700000000\n"d3dcompiler_43"="native"\n',
            encoding="utf-8",
        )
        chk_ok = check_prefix_native_dx9_dlls(fake_prefix, "wine", env={})
        assert chk_ok["missing_verbs"] == []
        assert chk_ok["needs_override_env"] is False

        chk_env_builtin = check_prefix_native_dx9_dlls(
            fake_prefix, "wine", env={"WINEDLLOVERRIDES": "d3d9=n;d3dcompiler_43=b"}
        )
        assert chk_env_builtin["has_d3dcompiler_43_override"] is False
        assert chk_env_builtin["needs_override_env"] is True

        # user.reg last-wins semantics inside [Software\\Wine\\DllOverrides]
        (fake_prefix / "user.reg").write_text(
            '[Software\\\\Wine\\\\DllOverrides] 1700000000\n'
            '"d3dcompiler_43"="native"\n'
            '"d3dcompiler_43"="builtin"\n',
            encoding="utf-8",
        )
        assert _has_dll_override_in_user_reg(fake_prefix, "d3dcompiler_43", "wine") is False

        # 64-bit WoW64 prefix prefers syswow64 over system32
        fake_syswow64 = fake_prefix / "drive_c" / "windows" / "syswow64"
        fake_syswow64.mkdir()
        assert _prefix_windows_32_dir(fake_prefix, "wine") == fake_syswow64
    print("  [OK] Steam Deck detection, launch-mode gating & DX9 native DLL check")

    # 5. Detect runners
    runners = detect_runners()
    print(f"  [OK] Found {len(runners)} Proton/Wine runner(s)" + (f" (default: {runners[0][0]})" if runners else ""))
    print("Self-test passed!")


# ---------------------------------------------------------------------------
# Interactive CLI
# ---------------------------------------------------------------------------

def show_gui_error(message: str, title: str = "ARES-35 Launcher") -> None:
    """
    DE: Zeigt einen Fehlerdialog über kdialog, zenity oder tkinter an (falls verfügbar).
    EN: Display an error dialog using kdialog, zenity, or tkinter if available.
    """
    kdialog = shutil.which("kdialog")
    if kdialog:
        subprocess.run([kdialog, "--title", title, "--error", message], check=False)
        return
    zenity = shutil.which("zenity")
    if zenity:
        subprocess.run([zenity, "--error", f"--title={title}", f"--text={message}"], check=False)
        return
    try:
        import tkinter as tk
        from tkinter import messagebox

        root = tk.Tk()
        root.withdraw()
        messagebox.showerror(title, message)
        root.destroy()
    except Exception:
        pass


def prompt_credentials_gui(default_login: str = "") -> Optional[Tuple[str, str]]:
    """
    DE: Fragt ARES-35 Login + Passwort in einem kleinen GUI-Dialog ab (None bei Abbruch).
    EN: Prompt for ARES-35 login + password in a small GUI dialog. Returns None if cancelled.
    """
    # 1. Try tkinter (single clean window with pre-filled email + password field)
    try:
        import tkinter as tk

        result: Dict[str, Optional[Tuple[str, str]]] = {"creds": None}
        root = tk.Tk()
        root.title("ARES-35 Login")
        root.resizable(False, False)

        frame = tk.Frame(root, padx=16, pady=14)
        frame.pack(fill="both", expand=True)

        tk.Label(frame, text="ARES-35 Login", font=("Sans", 11, "bold")).grid(
            row=0, column=0, columnspan=2, sticky="w", pady=(0, 10)
        )
        tk.Label(frame, text="Email / Login:").grid(row=1, column=0, sticky="w", padx=(0, 8), pady=4)
        email_var = tk.StringVar(value=default_login)
        email_entry = tk.Entry(frame, textvariable=email_var, width=32)
        email_entry.grid(row=1, column=1, pady=4)

        tk.Label(frame, text="Password:").grid(row=2, column=0, sticky="w", padx=(0, 8), pady=4)
        pw_var = tk.StringVar()
        pw_entry = tk.Entry(frame, textvariable=pw_var, show="*", width=32)
        pw_entry.grid(row=2, column=1, pady=4)

        def on_ok(_event: object = None) -> None:
            login = email_var.get().strip()
            pw = pw_var.get()
            if not login or not pw:
                return
            result["creds"] = (login, pw)
            root.destroy()

        def on_cancel(_event: object = None) -> None:
            result["creds"] = None
            root.destroy()

        btn_frame = tk.Frame(frame)
        btn_frame.grid(row=3, column=0, columnspan=2, sticky="e", pady=(12, 0))
        tk.Button(btn_frame, text="Cancel", width=11, command=on_cancel).pack(side="left", padx=(0, 6))
        tk.Button(btn_frame, text="Launch", width=11, command=on_ok).pack(side="left")

        root.bind("<Return>", on_ok)
        root.bind("<Escape>", on_cancel)
        root.protocol("WM_DELETE_WINDOW", on_cancel)

        if default_login:
            pw_entry.focus_set()
        else:
            email_entry.focus_set()

        root.update_idletasks()
        w, h = root.winfo_width(), root.winfo_height()
        sw, sh = root.winfo_screenwidth(), root.winfo_screenheight()
        root.geometry(f"+{(sw - w) // 2}+{(sh - h) // 2}")
        root.mainloop()
        return result["creds"]
    except Exception:
        pass

    # 2. Try kdialog (native KDE Plasma)
    kdialog = shutil.which("kdialog")
    if kdialog:
        r_email = subprocess.run(
            [kdialog, "--title", "ARES-35 Login", "--inputbox", "ARES-35 Email / Login:", default_login],
            capture_output=True,
            text=True,
        )
        if r_email.returncode != 0 or not r_email.stdout.strip():
            return None
        login = r_email.stdout.strip()
        r_pw = subprocess.run(
            [kdialog, "--title", "ARES-35 Login", "--password", f"Password for {login}:"],
            capture_output=True,
            text=True,
        )
        if r_pw.returncode != 0 or not r_pw.stdout:
            return None
        return login, r_pw.stdout.rstrip("\r\n")

    # 3. Try zenity --forms (GNOME / GTK)
    zenity = shutil.which("zenity")
    if zenity:
        r_form = subprocess.run(
            [
                zenity,
                "--forms",
                "--title=ARES-35 Login",
                "--text=Please enter your ARES-35 credentials",
                "--separator=\n",
                "--add-entry=Email / Login",
                "--add-password=Password",
            ],
            capture_output=True,
            text=True,
        )
        if r_form.returncode != 0:
            return None
        parts = r_form.stdout.splitlines()
        if len(parts) < 2 or not parts[0].strip() or not parts[1]:
            return None
        return parts[0].strip(), parts[1]

    # 4. Terminal fallback
    return prompt_credentials(default_login=default_login)


def prompt_credentials(default_login: str = "") -> Tuple[str, str]:
    prompt = f"ARES-35 Email / Login [{default_login}]: " if default_login else "ARES-35 Email / Login: "
    login = input(prompt).strip() or default_login
    password = getpass.getpass("ARES-35 Password: ")
    return login, password


def select_runner(explicit: Optional[str]) -> Tuple[pathlib.Path, str]:
    if explicit:
        p = pathlib.Path(explicit).expanduser().resolve()
        if not p.is_file():
            raise FileNotFoundError(f"Runner not found: {p}")
        kind = "proton" if p.name == "proton" else "wine"
        return p, kind
    runners = detect_runners()
    if not runners:
        raise RuntimeError(
            "No Wine or Proton runner found! Recommended: Wine-Proton (Kron4ek) Latest – "
            "install automatically with 'python3 ares35-linux.py install-runner' (or pass --runner)."
        )
    # DE: Auf dem Steam Deck zuerst Non-Proton Wine-Staging (bevorzugt wine-11.23-staging) wählen,
    #     um Proton-Eingabe-/ntsync-Probleme zu vermeiden. Auf Desktop-Linux bleibt die Reihenfolge unverändert.
    # EN: On Steam Deck, prefer non-Proton Wine Staging (preferring wine-11.23-staging) first
    #     to avoid Proton input/ntsync quirks. On Desktop Linux the order stays unchanged.
    if detect_steam_deck()[0]:
        mismatched_deck_runner: Optional[Tuple[pathlib.Path, str, str]] = None
        for name, path, kind in runners:
            if kind == "wine" and KRON4EK_STEAMDECK_RUNNER_DIR_NAME.lower() in name.lower() and "wow64" not in name.lower():
                mismatch = _steamdeck_runner_mismatch_reason(path.parent.parent) if path.parent.name == "bin" else None
                if not mismatch:
                    return path, kind
                mismatched_deck_runner = (path, kind, mismatch)
        for name, path, kind in runners:
            if kind == "wine" and is_steamdeck_staging_runner_name(name):
                if path.parent.name == "bin" and _is_steamdeck_recommended_runner_path(path):
                    if _steamdeck_runner_mismatch_reason(path.parent.parent):
                        continue
                return path, kind
        if mismatched_deck_runner is not None:
            print(
                f"[Steam Deck] WARNING: Runner '{mismatched_deck_runner[0]}' has a version mismatch "
                f"({mismatched_deck_runner[2]}). Repair with: python3 ares35-linux.py install-runner",
                file=sys.stderr,
            )
    # DE: Bevorzuge 32-Bit-fähige Wine-Runner (zuerst Wine-Proton Kron4ek, dann Staging Kron4ek, dann wine-ge),
    #     da Firefalls RedHanded ein 32-Bit-Wine-Prefix (ohne wow64) benötigt.
    # EN: Prefer 32-bit-capable Wine runners (Wine-Proton Kron4ek first, then Staging Kron4ek, then wine-ge)
    #     because Firefall's RedHanded requires a 32-bit Wine prefix (non-wow64).
    for name, path, kind in runners:
        low = name.lower()
        if kind == "wine" and "kron4ek" in low and "proton" in low and "wow64" not in low:
            return path, kind
    for name, path, kind in runners:
        low = name.lower()
        if kind == "wine" and "kron4ek" in low and "wow64" not in low:
            return path, kind
    for name, path, kind in runners:
        low = name.lower()
        if kind == "wine" and "wine-ge" in low and "wow64" not in low:
            return path, kind
    for name, path, kind in runners:
        if kind == "wine" and "wow64" not in name.lower():
            return path, kind
    for name, path, kind in runners:
        if kind == "wine":
            return path, kind
    return runners[0][1], runners[0][2]


def ensure_recommended_runner(
    explicit: Optional[str],
    auto_install: bool = True,
) -> Tuple[pathlib.Path, str]:
    """
    DE: Stellt sicher, dass ein geeigneter 32-Bit-Wine-Runner vorhanden ist.
        Wenn kein Runner explizit angegeben wurde und 'Wine-Proton (Kron4ek)' noch
        nicht installiert ist, wird dieser automatisch heruntergeladen und installiert.
    EN: Ensure a suitable 32-bit Wine runner is available. If no explicit runner was
        provided and 'Wine-Proton (Kron4ek)' is not yet installed, download and install
        it automatically.
    """
    if explicit:
        path, kind = select_runner(explicit)
        if kind == "wine" and detect_steam_deck()[0]:
            path = _maybe_repair_steamdeck_runner(path, auto_install=auto_install)
        return path, kind

    runners = detect_runners()
    on_deck = detect_steam_deck()[0]
    if on_deck:
        mismatched_target: Optional[Tuple[pathlib.Path, str]] = None
        for name, path, kind in runners:
            if kind == "wine" and KRON4EK_STEAMDECK_RUNNER_DIR_NAME.lower() in name.lower() and "wow64" not in name.lower():
                if path.parent.name == "bin":
                    mismatch = _steamdeck_runner_mismatch_reason(path.parent.parent)
                    if mismatch:
                        mismatched_target = (path.parent.parent, mismatch)
                        continue
                return path, kind
        if mismatched_target is not None:
            bad_dir, bad_reason = mismatched_target
            if auto_install:
                print(
                    f"[Steam Deck] Detected mismatched runner in {bad_dir} ({bad_reason}) – "
                    f"automatically replacing with {KRON4EK_STEAMDECK_ASSET_NAME}..."
                )
                try:
                    wine_bin = install_kron4ek_wine_staging(target_dir=bad_dir, force=True)
                    return wine_bin, "wine"
                except Exception as exc:
                    print(
                        f"Warning: Automatic Steam Deck runner repair failed ({exc}). "
                        "Falling back to another existing runner...",
                        file=sys.stderr,
                    )
            else:
                print(
                    f"[Steam Deck] WARNING: Runner in {bad_dir} has a version mismatch ({bad_reason}). "
                    "Repair with: python3 ares35-linux.py install-runner",
                    file=sys.stderr,
                )
        for name, path, kind in runners:
            if kind == "wine" and is_steamdeck_staging_runner_name(name):
                if path.parent.name == "bin" and _is_steamdeck_recommended_runner_path(path):
                    if _steamdeck_runner_mismatch_reason(path.parent.parent):
                        continue
                return path, kind
        if auto_install:
            print(
                f"[Steam Deck] Recommended runner '{KRON4EK_STEAMDECK_RUNNER_DIR_NAME}' (non-Proton) "
                "not found yet – starting automatic installation..."
            )
            try:
                wine_bin = install_kron4ek_wine_staging()
                return wine_bin, "wine"
            except Exception as exc:
                print(
                    f"Warning: Automatic Steam Deck runner installation failed ({exc}). "
                    "Falling back to existing runner...",
                    file=sys.stderr,
                )
        return select_runner(None)

    for name, path, kind in runners:
        low = name.lower()
        if kind == "wine" and "kron4ek" in low and "proton" in low and "wow64" not in low:
            return path, kind

    if auto_install:
        print("Recommended runner 'Wine-Proton (Kron4ek) Latest' not found yet – starting automatic installation...")
        try:
            wine_bin = install_kron4ek_wine_proton()
            return wine_bin, "wine"
        except Exception as exc:
            print(
                f"Warning: Automatic runner installation failed ({exc}). "
                "Falling back to existing system/Lutris runner...",
                file=sys.stderr,
            )

    return select_runner(None)


def load_local_settings(install_dir: pathlib.Path) -> Dict[str, object]:
    cfg_path = install_dir / "ares35-local.json"
    if not cfg_path.is_file():
        return {}
    try:
        data = json.loads(cfg_path.read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {}
    except Exception:
        return {}


def save_local_settings(
    install_dir: pathlib.Path,
    launcher_path: pathlib.Path,
    prefix_dir: pathlib.Path,
    runner_path: pathlib.Path,
    extra_env: Optional[Dict[str, str]] = None,
) -> pathlib.Path:
    cfg_path = install_dir / "ares35-local.json"
    install_dir.mkdir(parents=True, exist_ok=True)
    existing: Dict[str, object] = {}
    if cfg_path.is_file():
        try:
            raw = json.loads(cfg_path.read_text(encoding="utf-8"))
            if isinstance(raw, dict):
                existing = raw
        except Exception:
            existing = {}

    merged_env: Dict[str, str] = {}
    old_env = existing.get("env")
    if isinstance(old_env, dict):
        for k, v in old_env.items():
            if isinstance(k, str) and isinstance(v, str):
                merged_env[k] = v
    if extra_env:
        for k, v in extra_env.items():
            if isinstance(k, str) and isinstance(v, str):
                merged_env[k] = v

    payload: Dict[str, object] = dict(existing)
    payload["launcher"] = str(launcher_path)
    payload["prefix"] = str(prefix_dir)
    payload["runner"] = str(runner_path)
    payload["env"] = merged_env

    tmp_path = cfg_path.with_name(cfg_path.name + ".tmp")
    tmp_path.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
    os.replace(tmp_path, cfg_path)
    return cfg_path


def persist_last_login(install_dir: pathlib.Path, email: str) -> bool:
    """
    DE: Aktualisiert sicher nur 'last_login' in einer bestehenden ares35-local.json, ohne andere Einstellungen zu überschreiben.
    EN: Safely update only 'last_login' in an existing ares35-local.json without overwriting other settings.
    """
    if not email:
        return False
    cfg_path = install_dir / "ares35-local.json"
    if not cfg_path.is_file():
        return False
    try:
        raw = json.loads(cfg_path.read_text(encoding="utf-8"))
    except Exception:
        # Never overwrite a malformed/user-edited JSON file with partial data
        return False
    if not isinstance(raw, dict):
        return False
    if raw.get("last_login") == email:
        return True
    raw["last_login"] = email
    try:
        tmp_path = cfg_path.with_name(cfg_path.name + ".tmp")
        tmp_path.write_text(json.dumps(raw, indent=2) + "\n", encoding="utf-8")
        os.replace(tmp_path, cfg_path)
        return True
    except Exception:
        return False


# ---------------------------------------------------------------------------
# Original ARES-35 WebView Launcher UI (GTK 4 + WebKitGTK 6.0)
# ---------------------------------------------------------------------------

def find_webui_dir(
    ps1_path: pathlib.Path,
    install_dir: pathlib.Path,
    explicit: Optional[str] = None,
) -> Optional[pathlib.Path]:
    """
    DE: Sucht den originalen a35-launcher/ui-Ordner mit index.html.
    EN: Locate the original a35-launcher/ui folder containing index.html.
    """
    candidates: List[pathlib.Path] = []
    if explicit:
        p = pathlib.Path(explicit).expanduser()
        candidates.extend([p, p / "ui", p / "a35-launcher" / "ui"])
    script_dir = pathlib.Path(__file__).resolve().parent
    for base in (ps1_path.parent, install_dir, script_dir, pathlib.Path.cwd()):
        candidates.append(base / "a35-launcher" / "ui")
        candidates.append(base.parent / "ARES-35 Launcher" / "a35-launcher" / "ui")
    for c in candidates:
        if (c / "index.html").is_file():
            return c.resolve()
    return None


def _start_ui_http_server(ui_dir: pathlib.Path, debug: bool = False):
    """
    DE: Stellt den originalen Launcher-UI-Ordner lokal auf 127.0.0.1:<Port> bereit.
    EN: Serve the original launcher UI directory on 127.0.0.1:<ephemeral-port>.
    """
    import http.server
    import functools

    class QuietHandler(http.server.SimpleHTTPRequestHandler):
        def log_message(self, format: str, *args: object) -> None:
            if debug:
                super().log_message(format, *args)

    handler = functools.partial(QuietHandler, directory=str(ui_dir))
    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), handler)
    port = server.server_address[1]
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    return server, port


def _session_file(install_dir: pathlib.Path) -> pathlib.Path:
    return install_dir / STATE_DIR_NAME / "linux-session.json"


def _load_remembered_auth(cfg: LauncherConfig, install_dir: pathlib.Path) -> Optional[AuthSession]:
    path = _session_file(install_dir)
    if not path.is_file():
        return None
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        if (
            data.get("address") != cfg.address
            or int(data.get("port", -1)) != cfg.port
            or not data.get("login")
            or not data.get("uid")
            or not data.get("key_b64")
        ):
            return None
        key = base64.b64decode(str(data["key_b64"]))
        return AuthSession(
            address=cfg.address,
            port=cfg.port,
            pin=cfg.certificate_pin,
            login=str(data["login"]),
            uid=str(data["uid"]),
            key=key,
        )
    except Exception:
        return None


def _save_remembered_auth(install_dir: pathlib.Path, auth: AuthSession) -> None:
    path = _session_file(install_dir)
    path.parent.mkdir(parents=True, exist_ok=True)
    payload = {
        "address": auth.address,
        "port": auth.port,
        "login": auth.login,
        "uid": auth.uid,
        "key_b64": base64.b64encode(auth.key).decode("ascii"),
    }
    path.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
    try:
        os.chmod(path, 0o600)
    except Exception:
        pass


def _clear_remembered_auth(install_dir: pathlib.Path) -> None:
    try:
        _session_file(install_dir).unlink(missing_ok=True)
    except Exception:
        pass


def _build_linux_pc_check(
    install_dir: pathlib.Path,
    prefix_dir: pathlib.Path,
    runner_path: pathlib.Path,
    runner_kind: str,
) -> Tuple[str, List[Dict[str, str]]]:
    items: List[Dict[str, str]] = []
    fix_count = 0
    warn_count = 0

    # 1. Runner
    if runner_kind == "wine":
        items.append({
            "level": "ok",
            "title": "Wine Runner",
            "text": f"Active: {runner_path.name} ({runner_path.parent}).",
            "fix": "",
            "fixLabel": "",
        })
    else:
        warn_count += 1
        items.append({
            "level": "warn",
            "title": "Proton Runner",
            "text": f"Active: {runner_path.name}. A 32-bit Wine runner is recommended for ARES-35.",
            "fix": "",
            "fixLabel": "",
        })

    # 2. 32-Bit Wine Prefix
    sys_reg = prefix_dir / "system.reg"
    if sys_reg.is_file():
        items.append({
            "level": "ok",
            "title": "32-bit Wine Prefix",
            "text": f"Present at {prefix_dir}.",
            "fix": "",
            "fixLabel": "",
        })
    else:
        fix_count += 1
        items.append({
            "level": "fix",
            "title": "32-bit Wine Prefix",
            "text": "Not set up yet. Will be created automatically during Install/Update.",
            "fix": "",
            "fixLabel": "",
        })

    # 3. DXVK + local d3d9.dll shim check
    sys32 = prefix_dir / "drive_c" / "windows" / "system32"
    dxvk_dll = sys32 / "d3d9.dll"
    shim_dll = install_dir / "system" / "bin" / "d3d9.dll"
    dxvk_present = dxvk_dll.is_file() and dxvk_dll.stat().st_size > 1_000_000
    if dxvk_present and shim_dll.is_file():
        fix_count += 1
        items.append({
            "level": "fix",
            "title": "DXVK / d3d9.dll Conflict",
            "text": "DXVK is active, but system/bin/d3d9.dll still exists (may crash immediately). Please rename it!",
            "fix": "",
            "fixLabel": "",
        })
    elif dxvk_present:
        items.append({
            "level": "ok",
            "title": "DXVK (Direct3D 9)",
            "text": "DXVK d3d9.dll found in prefix and local shim is disabled.",
            "fix": "",
            "fixLabel": "",
        })
    else:
        warn_count += 1
        items.append({
            "level": "warn",
            "title": "DXVK (Direct3D 9)",
            "text": "No DXVK detected in prefix (WineD3D OpenGL). DXVK v2.6.2 is recommended for 60 FPS.",
            "fix": "",
            "fixLabel": "",
        })

    # 4. Visual C++ 2008 (vcrun2008)
    has_vc2008 = (sys32 / "vcomp90.dll").is_file() or any(
        (prefix_dir / "drive_c" / "windows" / "winsxs").glob("*vc90*crt*")
    ) if (prefix_dir / "drive_c" / "windows" / "winsxs").is_dir() else False
    if has_vc2008:
        items.append({
            "level": "ok",
            "title": "Visual C++ 2008",
            "text": "vcrun2008 files detected in Wine prefix.",
            "fix": "",
            "fixLabel": "",
        })
    else:
        warn_count += 1
        items.append({
            "level": "warn",
            "title": "Visual C++ 2008",
            "text": "vcrun2008 not detected. If characters/NPCs disappear, run 'setup-prefix'.",
            "fix": "",
            "fixLabel": "",
        })

    # 5. Certificate
    cert_marker = prefix_dir / ".ares35-cert-reg-installed"
    if cert_marker.is_file():
        items.append({
            "level": "ok",
            "title": "Server Certificate",
            "text": "server.cer is installed in the Wine registry (CurrentUser\\Root).",
            "fix": "",
            "fixLabel": "",
        })
    else:
        items.append({
            "level": "info",
            "title": "Server Certificate",
            "text": "Will be imported into the Wine registry automatically on first game launch.",
            "fix": "",
            "fixLabel": "",
        })

    # 6. Path length & Disk space
    win_root = to_wine_path(install_dir)
    if len(win_root) <= 45:
        items.append({
            "level": "ok",
            "title": "Game Path",
            "text": f"Path length OK ({len(win_root)}/45 chars): {win_root}",
            "fix": "",
            "fixLabel": "",
        })
    else:
        warn_count += 1
        items.append({
            "level": "warn",
            "title": "Game Path",
            "text": f"Path is {len(win_root)} chars long (>45). Firefall's audio loader prefers shorter paths.",
            "fix": "",
            "fixLabel": "",
        })

    try:
        usage = shutil.disk_usage(install_dir if install_dir.exists() else install_dir.parent)
        free_gb = usage.free / (1024 ** 3)
        items.append({
            "level": "ok" if free_gb >= 12.0 else "warn",
            "title": "Disk Space",
            "text": f"{free_gb:.1f} GB free on target drive.",
            "fix": "",
            "fixLabel": "",
        })
    except Exception:
        pass

    if fix_count:
        summary = f"Linux Check: please fix {fix_count} issue(s) first."
    elif warn_count:
        summary = f"Linux Check: ready to play ({warn_count} notice(s))."
    else:
        summary = "Linux Check: everything looks great – ready to play!"
    return summary, items


def _launch_browser_app_window(url: str) -> Optional[Tuple[Optional[subprocess.Popen], str]]:
    """
    DE: Öffnet die originale ARES-35 Launcher-URL bevorzugt im rahmenlosen App-Modus
        (Chrome/Chromium/Brave/Edge, inkl. Flatpak auf Steam Deck / SteamOS),
        andernfalls im Standardbrowser (Firefox / xdg-open).
    EN: Open the original ARES-35 Launcher URL preferably in frameless app mode
        (Chrome/Chromium/Brave/Edge, including Flatpaks on Steam Deck / SteamOS),
        falling back to the default browser (Firefox / xdg-open).
    """
    chromium_bins = (
        "chromium",
        "chromium-browser",
        "google-chrome",
        "google-chrome-stable",
        "brave-browser",
        "brave",
        "vivaldi",
        "vivaldi-stable",
        "microsoft-edge",
        "microsoft-edge-stable",
    )
    for b in chromium_bins:
        exe = shutil.which(b)
        if exe:
            proc = subprocess.Popen(
                [exe, f"--app={url}", "--window-size=1120,700"],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )
            return proc, b

    flatpak = shutil.which("flatpak")
    if flatpak:
        try:
            fp_res = subprocess.run(
                [flatpak, "list", "--app", "--columns=application"],
                capture_output=True,
                text=True,
                timeout=4,
                check=False,
            )
            installed_fp = {line.strip() for line in fp_res.stdout.splitlines() if line.strip()}
        except Exception:
            installed_fp = set()
        for app_id in (
            "com.google.Chrome",
            "org.chromium.Chromium",
            "com.brave.Browser",
            "com.microsoft.Edge",
            "com.vivaldi.Vivaldi",
        ):
            if app_id in installed_fp:
                proc = subprocess.Popen(
                    [flatpak, "run", app_id, f"--app={url}", "--window-size=1120,700"],
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                )
                return proc, f"flatpak:{app_id}"
        if "org.mozilla.firefox" in installed_fp:
            proc = subprocess.Popen(
                [flatpak, "run", "org.mozilla.firefox", url],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )
            return proc, "flatpak:org.mozilla.firefox"

    for b in ("firefox", "xdg-open"):
        exe = shutil.which(b)
        if exe:
            proc = subprocess.Popen(
                [exe, url],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )
            return proc, b
    return None


def _pick_folder_native(title: str, initial_dir: pathlib.Path) -> Optional[pathlib.Path]:
    """
    DE: Öffnet einen nativen Ordner-Auswahldialog (kdialog -> zenity -> tkinter)
        für den Browser-Launcher-Fallback (z. B. Steam Deck / KDE).
    EN: Open a native folder picker dialog (kdialog -> zenity -> tkinter)
        for the browser launcher fallback (e.g., Steam Deck / KDE).
    """
    init_str = str(initial_dir if initial_dir.is_dir() else initial_dir.parent)
    kdialog = shutil.which("kdialog")
    if kdialog:
        res = subprocess.run(
            [kdialog, "--title", title, "--getexistingdirectory", init_str],
            capture_output=True,
            text=True,
            check=False,
        )
        if res.returncode == 0 and res.stdout.strip():
            return pathlib.Path(res.stdout.strip()).expanduser().resolve()
        return None
    zenity = shutil.which("zenity")
    if zenity:
        res = subprocess.run(
            [zenity, "--file-selection", "--directory", f"--title={title}", f"--filename={init_str}/"],
            capture_output=True,
            text=True,
            check=False,
        )
        if res.returncode == 0 and res.stdout.strip():
            return pathlib.Path(res.stdout.strip()).expanduser().resolve()
        return None
    try:
        import tkinter as tk
        from tkinter import filedialog
        r = tk.Tk()
        r.withdraw()
        chosen = filedialog.askdirectory(title=title, initialdir=init_str)
        r.destroy()
        if chosen:
            return pathlib.Path(chosen).expanduser().resolve()
    except Exception:
        pass
    return None


def _start_browser_ui_http_server(
    ui_dir: pathlib.Path,
    token: str,
    inject_script: str,
    on_message: object,
    on_sse_connect: object,
    on_bye: object,
    debug: bool = False,
):
    """
    DE: Lokaler HTTP- + Server-Sent-Events-(SSE-)Server auf 127.0.0.1 für den
        Browser-/App-Modus-Fallback des originalen ARES-35 Launchers (ohne WebKitGTK).
    EN: Local HTTP + Server-Sent Events (SSE) server on 127.0.0.1 for the
        browser/app-mode fallback of the original ARES-35 Launcher (without WebKitGTK).
    """
    import http.server
    import queue as queue_mod

    sse_lock = threading.Lock()
    sse_clients: List["queue_mod.Queue[Optional[str]]"] = []

    def broadcast(payload: Dict[str, object]) -> None:
        data = json.dumps(payload)
        with sse_lock:
            for q in list(sse_clients):
                try:
                    q.put_nowait(data)
                except Exception:
                    pass

    def close_all_sse() -> None:
        with sse_lock:
            for q in list(sse_clients):
                try:
                    q.put_nowait(None)
                except Exception:
                    pass

    def active_sse_count() -> int:
        with sse_lock:
            return len(sse_clients)

    class BridgeHandler(http.server.SimpleHTTPRequestHandler):
        def __init__(self, *args: object, **kwargs: object) -> None:
            super().__init__(*args, directory=str(ui_dir), **kwargs)  # type: ignore[arg-type]

        def log_message(self, format: str, *args: object) -> None:
            if debug:
                super().log_message(format, *args)

        def _valid_token(self, parsed: urllib.parse.ParseResult) -> bool:
            qs = urllib.parse.parse_qs(parsed.query)
            q_tok = (qs.get("token") or [""])[0]
            h_tok = self.headers.get("X-A35-Token", "")
            return hmac.compare_digest(q_tok or h_tok, token)

        def do_GET(self) -> None:
            parsed = urllib.parse.urlparse(self.path)
            if parsed.path == "/__a35/events":
                if not self._valid_token(parsed):
                    self.send_error(403, "Forbidden")
                    return
                self.send_response(200)
                self.send_header("Content-Type", "text/event-stream; charset=utf-8")
                self.send_header("Cache-Control", "no-cache")
                self.send_header("Connection", "keep-alive")
                self.end_headers()
                q: "queue_mod.Queue[Optional[str]]" = queue_mod.Queue()
                with sse_lock:
                    sse_clients.append(q)
                try:
                    self.wfile.write(b": connected\n\n")
                    self.wfile.flush()
                    if callable(on_sse_connect):
                        on_sse_connect()
                    while True:
                        try:
                            item = q.get(timeout=15.0)
                        except queue_mod.Empty:
                            self.wfile.write(b": ping\n\n")
                            self.wfile.flush()
                            continue
                        if item is None:
                            break
                        self.wfile.write(f"data: {item}\n\n".encode("utf-8"))
                        self.wfile.flush()
                except Exception:
                    pass
                finally:
                    with sse_lock:
                        if q in sse_clients:
                            sse_clients.remove(q)
                return

            if parsed.path == "/__a35/bridge.js":
                raw_js = inject_script.encode("utf-8")
                self.send_response(200)
                self.send_header("Content-Type", "application/javascript; charset=utf-8")
                self.send_header("Cache-Control", "no-store")
                self.send_header("Content-Length", str(len(raw_js)))
                self.end_headers()
                self.wfile.write(raw_js)
                return

            if parsed.path in ("/", "/index.html"):
                index_file = ui_dir / "index.html"
                if not index_file.is_file():
                    self.send_error(404, "index.html not found")
                    return
                html = index_file.read_text(encoding="utf-8", errors="replace")
                # DE: Erlaubt connect-src 'self' (nur 127.0.0.1:<Port>) für die lokale Bridge
                #     und lädt die Bridge als externes Same-Origin-Skript (kompatibel mit script-src 'self').
                # EN: Allow connect-src 'self' (127.0.0.1:<port> only) for the local bridge
                #     and load the bridge as a same-origin external script (compatible with script-src 'self').
                html = html.replace("connect-src 'none'", "connect-src 'self'")
                tag = '<script src="/__a35/bridge.js"></script>'
                if "<head>" in html:
                    html = html.replace("<head>", f"<head>\n{tag}", 1)
                else:
                    html = tag + "\n" + html
                raw = html.encode("utf-8")
                self.send_response(200)
                self.send_header("Content-Type", "text/html; charset=utf-8")
                self.send_header("Cache-Control", "no-store")
                self.send_header("Content-Length", str(len(raw)))
                self.end_headers()
                self.wfile.write(raw)
                return

            super().do_GET()

        def do_POST(self) -> None:
            parsed = urllib.parse.urlparse(self.path)
            if not self._valid_token(parsed):
                self.send_error(403, "Forbidden")
                return
            length = int(self.headers.get("Content-Length", "0") or "0")
            body = self.rfile.read(length) if length > 0 else b""
            if parsed.path == "/__a35/msg":
                try:
                    msg = json.loads(body.decode("utf-8")) if body else {}
                except Exception:
                    msg = {}
                self.send_response(204)
                self.end_headers()
                if isinstance(msg, dict) and callable(on_message):
                    on_message(msg)
                return
            if parsed.path == "/__a35/bye":
                self.send_response(204)
                self.end_headers()
                if callable(on_bye):
                    on_bye()
                return
            self.send_error(404, "Not found")

    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), BridgeHandler)
    port = server.server_address[1]
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    return server, port, broadcast, close_all_sse, active_sse_count


def run_webui_launcher(
    cfg: LauncherConfig,
    ps1_path: pathlib.Path,
    install_dir: pathlib.Path,
    prefix_dir: pathlib.Path,
    runner_path: pathlib.Path,
    runner_kind: str,
    local_cfg: Dict[str, object],
    ui_dir: pathlib.Path,
    extra_args: List[str],
    debug: bool = False,
) -> Optional[int]:
    """
    DE: Startet die originale ARES-35 HTML/WebGL-Launcher-Oberfläche bevorzugt in einem
        nativen GTK-4- + WebKitGTK-6.0-Fenster und fällt automatisch auf einen lokalen
        Browser-/App-Modus-Launcher (HTTP + SSE, z. B. für Steam Deck / SteamOS) zurück,
        falls GTK 4 oder WebKitGTK 6.0 nicht installiert ist.
    EN: Launch the original ARES-35 HTML/WebGL launcher UI preferably inside a native
        GTK 4 + WebKitGTK 6.0 window, automatically falling back to a local
        browser/app-mode launcher (HTTP + SSE, e.g. for Steam Deck / SteamOS) when
        GTK 4 or WebKitGTK 6.0 is not installed.
    """
    use_webkit = False
    Gdk = Gio = GLib = Gtk = WebKit = None  # type: ignore[assignment]
    try:
        import gi
        gi.require_version("Gtk", "4.0")
        gi.require_version("Gdk", "4.0")
        gi.require_version("WebKit", "6.0")
        from gi.repository import Gdk as _Gdk, Gio as _Gio, GLib as _GLib, Gtk as _Gtk, WebKit as _WebKit
        if _Gtk.init_check():
            Gdk, Gio, GLib, Gtk, WebKit = _Gdk, _Gio, _GLib, _Gtk, _WebKit
            use_webkit = True
        else:
            print("Note: Gtk.init_check() failed – using browser app mode for ARES-35 Launcher.", file=sys.stderr)
    except Exception as exc:
        print(f"Note: GTK4/WebKitGTK 6.0 unavailable ({exc}) – using browser app mode for ARES-35 Launcher.", file=sys.stderr)

    session_token = secrets.token_urlsafe(24)
    stop_event = threading.Event()
    sse_connected_once = threading.Event()
    sse_broadcast: List[object] = [None]
    sse_close_all: List[object] = [None]

    mods_btn_js = """
  // DE: Responsives Viewport-Scaling (passt den 1120x700-Launcher sauber an 1280x800 Steam Deck
  //     sowie kleinere/größere Fenster ohne Scrollbalken an).
  // EN: Responsive viewport scaling (fits the 1120x700 launcher cleanly into 1280x800 Steam Deck
  //     as well as smaller/larger windows without scrollbars).
  const applyViewportFit = () => {
    if (!document.documentElement || !document.body) return;
    const BASE_W = 1120;
    const BASE_H = 700;
    const vw = window.innerWidth || BASE_W;
    const vh = window.innerHeight || BASE_H;
    document.documentElement.style.background = '#0b1118';
    document.documentElement.style.overflow = 'hidden';
    document.documentElement.style.width = '100%';
    document.documentElement.style.height = '100%';
    const scale = Math.min(vw / BASE_W, vh / BASE_H);
    const body = document.body;
    body.style.margin = '0';
    body.style.overflow = 'hidden';
    body.style.width = BASE_W + 'px';
    body.style.height = BASE_H + 'px';
    body.style.position = 'fixed';
    body.style.transformOrigin = 'top left';
    const left = Math.max(0, Math.floor((vw - BASE_W * scale) / 2));
    const top = Math.max(0, Math.floor((vh - BASE_H * scale) / 2));
    body.style.left = left + 'px';
    body.style.top = top + 'px';
    body.style.transform = `scale(${scale})`;
  };
  window.addEventListener('resize', applyViewportFit);
  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', applyViewportFit);
  } else {
    applyViewportFit();
  }

  // Inject native Linux "MODS" button into launcher UI
  window.__a35UpdateModCount = (count) => {
    const btn = document.getElementById('a35-linux-mods-btn');
    if (!btn) return;
    const n = Number(count) || 0;
    btn.textContent = n > 0 ? `MODS (${n})` : 'MODS';
  };
  const mountModsBtn = () => {
    if (document.getElementById('a35-linux-mods-btn') || !document.body) return;
    const btn = document.createElement('button');
    btn.id = 'a35-linux-mods-btn';
    btn.type = 'button';
    btn.textContent = 'MODS';
    btn.title = 'Open ARES-35 Linux Mod Manager';
    Object.assign(btn.style, {
      position: 'fixed',
      left: '22px',
      bottom: '18px',
      zIndex: '99999',
      padding: '7px 14px',
      borderRadius: '6px',
      border: '1px solid rgba(56, 189, 248, 0.55)',
      background: 'rgba(12, 22, 33, 0.88)',
      color: '#bae6fd',
      fontFamily: 'system-ui, -apple-system, sans-serif',
      fontSize: '12px',
      fontWeight: '700',
      letterSpacing: '0.08em',
      cursor: 'pointer',
      boxShadow: '0 4px 14px rgba(0, 0, 0, 0.45)',
      transition: 'all 0.15s ease'
    });
    btn.addEventListener('mouseenter', () => {
      btn.style.background = 'rgba(20, 42, 64, 0.96)';
      btn.style.borderColor = '#38bdf8';
      btn.style.color = '#ffffff';
    });
    btn.addEventListener('mouseleave', () => {
      btn.style.background = 'rgba(12, 22, 33, 0.88)';
      btn.style.borderColor = 'rgba(56, 189, 248, 0.55)';
      btn.style.color = '#bae6fd';
    });
    btn.addEventListener('mousedown', (e) => e.stopPropagation());
    btn.addEventListener('click', (e) => {
      e.stopPropagation();
      window.chrome.webview.postMessage({ cmd: 'openMods' });
    });
    document.body.appendChild(btn);
  };
  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', mountModsBtn);
  } else {
    mountModsBtn();
  }
"""

    bridge_shim = f"""
(() => {{
  if (window.chrome && window.chrome.webview) return;
  const listeners = new Set();
  window.__a35Receive = (payload) => {{
    const evt = {{ data: payload }};
    for (const fn of [...listeners]) {{
      try {{ fn(evt); }} catch (e) {{ console.error(e); }}
    }}
  }};
  window.chrome = window.chrome || {{}};
  window.chrome.webview = {{
    postMessage(msg) {{
      try {{
        window.webkit.messageHandlers.a35.postMessage(JSON.stringify(msg));
      }} catch (e) {{
        console.error('ARES-35 Linux bridge postMessage failed', e);
      }}
    }},
    addEventListener(type, fn) {{
      if (type === 'message' && typeof fn === 'function') listeners.add(fn);
    }},
    removeEventListener(type, fn) {{
      if (type === 'message') listeners.delete(fn);
    }}
  }};
{mods_btn_js}
}})();
"""

    browser_bridge_shim = f"""
(() => {{
  if (window.chrome && window.chrome.webview) return;
  const TOKEN = {json.dumps(session_token)};
  const listeners = new Set();
  const pendingOut = [];
  let sseReady = false;
  const flushOut = () => {{
    while (sseReady && pendingOut.length) {{
      const msg = pendingOut.shift();
      fetch('/__a35/msg?token=' + encodeURIComponent(TOKEN), {{
        method: 'POST',
        headers: {{ 'Content-Type': 'application/json', 'X-A35-Token': TOKEN }},
        body: JSON.stringify(msg)
      }}).catch((e) => console.error('ARES-35 browser bridge postMessage failed', e));
    }}
  }};
  window.__a35Receive = (payload) => {{
    if (payload && payload.__a35_action === 'prefillEmail') {{
      const el = document.querySelector('#loginEmail');
      if (el && !el.value && payload.email) el.value = payload.email;
      return;
    }}
    if (payload && payload.__a35_action === 'modCount') {{
      if (window.__a35UpdateModCount) window.__a35UpdateModCount(payload.count || 0);
      return;
    }}
    if (payload && payload.__a35_action === 'close') {{
      try {{ window.close(); }} catch (e) {{}}
      setTimeout(() => {{
        if (!document.body) return;
        const ov = document.createElement('div');
        ov.style.cssText = 'position:fixed;inset:0;z-index:999999;background:rgba(8,14,22,0.96);color:#e2e8f0;display:flex;flex-direction:column;align-items:center;justify-content:center;font-family:system-ui,sans-serif;text-align:center;padding:24px;';
        ov.innerHTML = '<h2 style="margin:0 0 8px;color:#38bdf8;">ARES-35 Launched</h2><p style="margin:0;color:#94a3b8;">You can close this window / tab.</p>';
        document.body.appendChild(ov);
      }}, 350);
      return;
    }}
    const evt = {{ data: payload }};
    for (const fn of [...listeners]) {{
      try {{ fn(evt); }} catch (e) {{ console.error(e); }}
    }}
  }};
  window.chrome = window.chrome || {{}};
  window.chrome.webview = {{
    postMessage(msg) {{
      pendingOut.push(msg);
      flushOut();
    }},
    addEventListener(type, fn) {{
      if (type === 'message' && typeof fn === 'function') listeners.add(fn);
    }},
    removeEventListener(type, fn) {{
      if (type === 'message') listeners.delete(fn);
    }}
  }};
  const es = new EventSource('/__a35/events?token=' + encodeURIComponent(TOKEN));
  es.onopen = () => {{
    sseReady = true;
    flushOut();
  }};
  es.onmessage = (evt) => {{
    try {{
      const payload = JSON.parse(evt.data);
      window.__a35Receive(payload);
    }} catch (e) {{
      console.error('ARES-35 browser bridge parse error', e);
    }}
  }};
  window.addEventListener('pagehide', () => {{
    try {{
      navigator.sendBeacon('/__a35/bye?token=' + encodeURIComponent(TOKEN), 'bye');
    }} catch (e) {{}}
  }});
{mods_btn_js}
}})();
"""

    state_lock = threading.Lock()
    ctx: Dict[str, object] = {
        "install_dir": install_dir,
        "prefix_dir": prefix_dir,
        "auth": _load_remembered_auth(cfg, install_dir),
        "invites": False,
        "busy": False,
        "checking": False,
        "can_play": False,
        "primary_action": "play",
        "status": "LOG IN REQUIRED",
        "status_kind": "info",
        "progress": {"overall": None, "file": None, "label": None},
        "pc_open": 0,
        "pc_checked": False,
        "pc_summary": "",
        "pc_items": [],
        "pc_stuck": False,
        "webview": None,
        "window": None,
        "game_thread": None,
        "game_rc": 0,
        "last_press": {"event": None, "x": 0.0, "y": 0.0},
    }

    def _is_game_installed() -> bool:
        cur_dir = ctx["install_dir"]
        assert isinstance(cur_dir, pathlib.Path)
        return (cur_dir / "system" / "bin" / "FirefallClient.exe").is_file()

    def _persist_last_login(email: str) -> None:
        cur_dir = ctx["install_dir"]
        assert isinstance(cur_dir, pathlib.Path)
        if persist_last_login(cur_dir, email):
            local_cfg["last_login"] = email

    def _send_js(payload: Dict[str, object]) -> None:
        if not use_webkit:
            fn = sse_broadcast[0]
            if callable(fn):
                fn(payload)
            return
        encoded = json.dumps(payload)
        js = f"window.__a35Receive && window.__a35Receive({encoded});"

        def _do() -> bool:
            wv = ctx.get("webview")
            if wv is not None:
                try:
                    wv.evaluate_javascript(js, -1, None, None, None, None, None)
                except Exception:
                    pass
            return False

        GLib.idle_add(_do)

    def _push_state() -> None:
        with state_lock:
            auth = ctx["auth"]
            cur_dir = ctx["install_dir"]
            assert isinstance(cur_dir, pathlib.Path)
            signed_in = auth is not None
            account = auth.login if isinstance(auth, AuthSession) else None
            payload: Dict[str, object] = {
                "type": "state",
                "signedIn": signed_in,
                "account": account,
                "installDir": str(cur_dir),
                "canPlay": bool(ctx["can_play"]) and signed_in and not bool(ctx["busy"]) and not bool(ctx["checking"]),
                "busy": bool(ctx["busy"]),
                "checking": bool(ctx["checking"]),
                "status": str(ctx["status"]),
                "statusKind": str(ctx["status_kind"]),
                "progress": dict(ctx["progress"]),  # type: ignore[arg-type]
                "launcherVersion": f"Linux v{cfg.launcher_version} ({'WebKitGTK' if use_webkit else 'Browser'})",
                "donateEnabled": bool(cfg.donate_url),
                "primaryAction": str(ctx["primary_action"]),
                "signInNeeded": bool(cfg.tickets),
                "invites": bool(ctx["invites"]),
                "uninstall": {"available": False, "busy": False},
                "tools": {"drive": False, "net": False, "help": False, "feedback": False, "busy": False},
                "pc": {
                    "open": int(ctx["pc_open"]),
                    "checked": bool(ctx["pc_checked"]),
                    "summary": str(ctx["pc_summary"]),
                    "stuck": bool(ctx["pc_stuck"]),
                    "diagnose": False,
                    "items": list(ctx["pc_items"]),  # type: ignore[arg-type]
                },
                "setup": {"open": 0, "steps": [], "fixes": []},
                "ask": {"open": 0, "id": ""},
            }
        _send_js(payload)

    def _prefill_email_in_ui() -> None:
        default_login = str(local_cfg.get("last_login", "") or "")
        if not default_login:
            return
        if not use_webkit:
            _send_js({"__a35_action": "prefillEmail", "email": default_login})
            return
        js = (
            f"(() => {{ const el = document.querySelector('#loginEmail'); "
            f"if (el && !el.value) el.value = {json.dumps(default_login)}; }})();"
        )

        def _do() -> bool:
            wv = ctx.get("webview")
            if wv is not None:
                try:
                    wv.evaluate_javascript(js, -1, None, None, None, None, None)
                except Exception:
                    pass
            return False

        GLib.idle_add(_do)

    def _check_install_and_updates_async() -> None:
        def _worker() -> None:
            with state_lock:
                auth = ctx["auth"]
                cur_dir = ctx["install_dir"]
            if not isinstance(auth, AuthSession) or not isinstance(cur_dir, pathlib.Path):
                return

            if not _is_game_installed():
                with state_lock:
                    ctx["checking"] = False
                    ctx["can_play"] = False
                    ctx["primary_action"] = "install"
                    ctx["status"] = "GAME NOT INSTALLED YET – CLICK INSTALL"
                    ctx["status_kind"] = "info"
                _push_state()
                return

            # Quick release check against server manifest if local manifest exists
            with state_lock:
                ctx["checking"] = True
                ctx["can_play"] = False
                ctx["status"] = "CHECKING FOR UPDATES..."
                ctx["status_kind"] = "info"
            _push_state()

            update_needed = False
            local_manifest_path = cur_dir / STATE_DIR_NAME / "manifest.txt"
            if local_manifest_path.is_file():
                try:
                    local_rel = ""
                    for line in local_manifest_path.read_text(encoding="utf-8", errors="replace").splitlines()[:12]:
                        if line.startswith("release="):
                            local_rel = line.split("=", 1)[1].strip()
                            break
                    if local_rel:
                        ticket = ""
                        if cfg.tickets:
                            t, _, _ = request_download_ticket(cfg, auth)
                            ticket = t or ""
                        if ticket or not cfg.tickets:
                            tm = TicketManager(cfg, auth, ticket)
                            dl = PinnedDownloader(cfg, tm)
                            try:
                                m_bytes = dl.fetch_bytes("manifest.txt")
                            finally:
                                dl.close()
                            remote_rel = ""
                            for line in m_bytes.decode("utf-8", errors="replace").splitlines()[:12]:
                                if line.startswith("release="):
                                    remote_rel = line.split("=", 1)[1].strip()
                                    break
                            if remote_rel and remote_rel != local_rel:
                                update_needed = True
                except Exception:
                    pass

            with state_lock:
                ctx["checking"] = False
                if update_needed:
                    ctx["can_play"] = False
                    ctx["primary_action"] = "update"
                    ctx["status"] = "UPDATE AVAILABLE – CLICK UPDATE"
                    ctx["status_kind"] = "warn"
                else:
                    ctx["can_play"] = True
                    ctx["primary_action"] = "play"
                    ctx["status"] = "READY TO PLAY"
                    ctx["status_kind"] = "ok"
                    ctx["progress"] = {"overall": 1.0, "file": 1.0, "label": None}
            _push_state()

        threading.Thread(target=_worker, daemon=True).start()

    def _handle_sign_in(email: str, password: str, remember: bool) -> None:
        def _worker() -> None:
            try:
                auth = new_auth(cfg, email, password)
                if cfg.tickets:
                    t, status, msg = request_download_ticket(cfg, auth)
                    if not t and status != 404:
                        _send_js({"type": "signInResult", "ok": False, "message": msg or f"HTTP {status}"})
                        return
                _persist_last_login(email)
                cur_dir = ctx["install_dir"]
                assert isinstance(cur_dir, pathlib.Path)
                if remember:
                    _save_remembered_auth(cur_dir, auth)
                else:
                    _clear_remembered_auth(cur_dir)
                with state_lock:
                    ctx["auth"] = auth
                    ctx["status"] = "LOGGED IN"
                    ctx["status_kind"] = "ok"
                _send_js({"type": "signInResult", "ok": True, "message": "Logged in."})
                _push_state()
                _check_install_and_updates_async()
            except Exception as exc:
                _send_js({"type": "signInResult", "ok": False, "message": str(exc)})

        threading.Thread(target=_worker, daemon=True).start()

    def _handle_create_account(invite: str, email: str, password: str) -> None:
        def _worker() -> None:
            try:
                ok, msg = redeem_invite(cfg, invite, email, password)
                _send_js({"type": "createAccountResult", "ok": ok, "message": msg})
                if ok:
                    _persist_last_login(email)
                    auth = new_auth(cfg, email, password)
                    with state_lock:
                        ctx["auth"] = auth
                    _push_state()
                    _push_mod_count()
                    _check_install_and_updates_async()
            except Exception as exc:
                _send_js({"type": "createAccountResult", "ok": False, "message": str(exc)})

        threading.Thread(target=_worker, daemon=True).start()

    def _handle_install_or_verify(kind: str) -> None:
        def _worker() -> None:
            with state_lock:
                if ctx["busy"]:
                    return
                auth = ctx["auth"]
                cur_dir = ctx["install_dir"]
                cur_prefix = ctx["prefix_dir"]
                if not isinstance(auth, AuthSession) or not isinstance(cur_dir, pathlib.Path) or not isinstance(cur_prefix, pathlib.Path):
                    return
                ctx["busy"] = True
                ctx["can_play"] = False
                ctx["primary_action"] = "update" if _is_game_installed() else "install"
                ctx["status"] = "VERIFYING FILES..." if kind == "verify" else "STARTING INSTALL / UPDATE..."
                ctx["status_kind"] = "info"
                ctx["progress"] = {"overall": 0.0, "file": 0.0, "label": "Connecting to server..."}
            _push_state()

            def _on_progress(st: str, overall: Optional[float], file_frac: Optional[float], label: str) -> None:
                with state_lock:
                    ctx["status"] = st
                    ctx["progress"] = {"overall": overall, "file": file_frac, "label": label}
                _push_state()

            try:
                install_or_update(cfg, cur_dir, auth, progress_cb=_on_progress)
                _disable_d3d9_shim_if_dxvk(cur_dir, cur_prefix)
                if not (cur_prefix / "system.reg").is_file():
                    _on_progress("SETTING UP 32-BIT WINE PREFIX...", 0.95, None, "Wine prefix & certificate...")
                    try:
                        setup_prefix(cur_dir, cur_prefix, runner_path, runner_kind)
                    except Exception as exc:
                        print(f"Note during prefix setup: {exc}", file=sys.stderr)
                with state_lock:
                    ctx["busy"] = False
                    ctx["can_play"] = True
                    ctx["primary_action"] = "play"
                    ctx["status"] = "FILES VERIFIED – READY TO PLAY" if kind == "verify" else "UPDATE COMPLETE – READY TO PLAY"
                    ctx["status_kind"] = "ok"
                    ctx["progress"] = {"overall": 1.0, "file": 1.0, "label": None}
            except Exception as exc:
                with state_lock:
                    ctx["busy"] = False
                    ctx["can_play"] = _is_game_installed()
                    ctx["status"] = f"ERROR: {exc}"
                    ctx["status_kind"] = "error"
            _push_state()

        threading.Thread(target=_worker, daemon=True).start()

    def _handle_play() -> None:
        def _worker() -> None:
            with state_lock:
                if ctx["busy"]:
                    return
                auth = ctx["auth"]
                cur_dir = ctx["install_dir"]
                cur_prefix = ctx["prefix_dir"]
                if not isinstance(auth, AuthSession) or not isinstance(cur_dir, pathlib.Path) or not isinstance(cur_prefix, pathlib.Path):
                    return
                ctx["busy"] = True
                ctx["can_play"] = False
                ctx["status"] = "LAUNCHING ARES-35..."
                ctx["status_kind"] = "info"
            _push_state()

            def _on_status(msg: str, kind: str) -> None:
                with state_lock:
                    ctx["status"] = msg
                    ctx["status_kind"] = kind
                _push_state()

            def _on_launched() -> None:
                if not use_webkit:
                    _send_js({"__a35_action": "close"})
                    stop_event.set()
                    return

                def _close_win() -> bool:
                    win = ctx.get("window")
                    if win is not None:
                        try:
                            win.close()
                        except Exception:
                            pass
                    return False

                GLib.idle_add(_close_win)

            try:
                rc = play_game(
                    cfg,
                    cur_dir,
                    cur_prefix,
                    auth,
                    runner_path,
                    runner_kind,
                    extra_args,
                    debug=debug,
                    on_status=_on_status,
                    on_launched=_on_launched,
                )
                with state_lock:
                    ctx["game_rc"] = rc
                    ctx["busy"] = False
                    ctx["can_play"] = True
                    ctx["primary_action"] = "play"
                    ctx["status"] = "READY TO PLAY" if rc == 0 else f"GAME EXITED (CODE {rc})"
                    ctx["status_kind"] = "ok" if rc == 0 else "warn"
            except Exception as exc:
                with state_lock:
                    ctx["busy"] = False
                    ctx["can_play"] = _is_game_installed()
                    ctx["status"] = f"LAUNCH FAILED: {exc}"
                    ctx["status_kind"] = "error"
            _push_state()

        t = threading.Thread(target=_worker, daemon=False)
        ctx["game_thread"] = t
        t.start()

    def _handle_check_pc() -> None:
        def _worker() -> None:
            with state_lock:
                cur_dir = ctx["install_dir"]
                cur_prefix = ctx["prefix_dir"]
            assert isinstance(cur_dir, pathlib.Path) and isinstance(cur_prefix, pathlib.Path)
            summary, items = _build_linux_pc_check(cur_dir, cur_prefix, runner_path, runner_kind)
            with state_lock:
                ctx["pc_open"] = int(ctx["pc_open"]) + 1
                ctx["pc_checked"] = True
                ctx["pc_summary"] = summary
                ctx["pc_items"] = items
            _push_state()

        threading.Thread(target=_worker, daemon=True).start()

    def _open_path_external(target: pathlib.Path) -> None:
        opener = shutil.which("xdg-open")
        if opener:
            subprocess.Popen([opener, str(target)], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

    def _push_mod_count(count: Optional[int] = None) -> None:
        if count is None:
            mods_mod = _load_mod_manager_module()
            if mods_mod is None:
                return
            try:
                cur_dir = ctx["install_dir"]
                assert isinstance(cur_dir, pathlib.Path)
                mk_mgr = getattr(mods_mod, "create_mod_manager", mods_mod.ModManager)
                count = mk_mgr(cur_dir).enabled_count()
            except Exception:
                count = 0
        if not use_webkit:
            _send_js({"__a35_action": "modCount", "count": int(count)})
            return
        js = f"window.__a35UpdateModCount && window.__a35UpdateModCount({int(count)});"

        def _do() -> bool:
            wv = ctx.get("webview")
            if wv is not None:
                try:
                    wv.evaluate_javascript(js, -1, None, None, None, None, None)
                except Exception:
                    pass
            return False

        GLib.idle_add(_do)

    def _open_mods_window_gtk() -> None:
        if not use_webkit:
            cur_dir = ctx["install_dir"]
            assert isinstance(cur_dir, pathlib.Path)
            subprocess.Popen(
                [sys.executable, str(pathlib.Path(__file__).resolve()), "mods", "--dir", str(cur_dir), "--gui"]
            )
            return
        existing = ctx.get("mods_window")
        if existing is not None:
            try:
                if existing.get_visible():
                    existing.present()
                    return
            except Exception:
                pass
        mods_mod = _load_mod_manager_module()
        if mods_mod is None:
            with state_lock:
                ctx["status"] = "MOD MANAGER NOT FOUND (mod-manager/ares35-mods.py)"
                ctx["status_kind"] = "error"
            _push_state()
            return
        win = ctx.get("window")
        cur_dir = ctx["install_dir"]
        assert isinstance(cur_dir, pathlib.Path)
        mwin = mods_mod.open_mods_window(
            cur_dir,
            application=win.get_application() if win is not None else None,
            parent=win,
            on_change=lambda n: _push_mod_count(n),
        )
        ctx["mods_window"] = mwin

        def _on_close(_w: object) -> bool:
            ctx["mods_window"] = None
            _push_mod_count()
            return False

        mwin.connect("close-request", _on_close)

    def _choose_folder_gtk() -> None:
        if not use_webkit:
            def _pick_worker() -> None:
                cur_dir = ctx["install_dir"]
                assert isinstance(cur_dir, pathlib.Path)
                new_path = _pick_folder_native("Select ARES-35 Game Folder", cur_dir)
                if new_path is not None:
                    with state_lock:
                        ctx["install_dir"] = new_path
                        ctx["status"] = f"GAME FOLDER CHANGED: {new_path}"
                        ctx["status_kind"] = "info"
                    _push_state()
                    _push_mod_count()
                    _check_install_and_updates_async()

            threading.Thread(target=_pick_worker, daemon=True).start()
            return
        win = ctx.get("window")
        if win is None:
            return
        dialog = Gtk.FileDialog()
        dialog.set_title("Select ARES-35 Game Folder")

        def _on_done(dlg: Gtk.FileDialog, res: Gio.AsyncResult) -> None:
            try:
                folder = dlg.select_folder_finish(res)
                if folder is not None:
                    new_path = pathlib.Path(folder.get_path()).resolve()
                    with state_lock:
                        ctx["install_dir"] = new_path
                        ctx["status"] = f"GAME FOLDER CHANGED: {new_path}"
                        ctx["status_kind"] = "info"
                    _push_state()
                    _push_mod_count()
                    _check_install_and_updates_async()
            except Exception:
                pass

        dialog.select_folder(win, None, _on_done)

    def _dispatch_message(msg: Dict[str, object]) -> None:
        cmd = str(msg.get("cmd", ""))
        if debug:
            safe = {k: ("***" if k == "password" else v) for k, v in msg.items()}
            print(f"[WebUI -> Host] {safe}")

        if cmd == "ready":
            _push_state()
            _prefill_email_in_ui()
            _push_mod_count()
            if ctx["auth"] is not None:
                _check_install_and_updates_async()

            def _check_invites() -> None:
                offered = check_invite_offered(cfg)
                with state_lock:
                    ctx["invites"] = offered
                _push_state()

            threading.Thread(target=_check_invites, daemon=True).start()

        elif cmd == "signIn":
            _handle_sign_in(
                str(msg.get("email", "")).strip(),
                str(msg.get("password", "")),
                bool(msg.get("remember", False)),
            )

        elif cmd == "createAccount":
            _handle_create_account(
                str(msg.get("invite", "")).strip(),
                str(msg.get("email", "")).strip(),
                str(msg.get("password", "")),
            )

        elif cmd == "signOut":
            cur_dir = ctx["install_dir"]
            assert isinstance(cur_dir, pathlib.Path)
            _clear_remembered_auth(cur_dir)
            with state_lock:
                ctx["auth"] = None
                ctx["can_play"] = False
                ctx["checking"] = False
                ctx["status"] = "LOG IN REQUIRED"
                ctx["status_kind"] = "info"
                ctx["progress"] = {"overall": None, "file": None, "label": None}
            _push_state()
            _prefill_email_in_ui()

        elif cmd == "play":
            _handle_play()

        elif cmd in ("installUpdate", "verify"):
            _handle_install_or_verify(cmd)

        elif cmd == "checkPc":
            _handle_check_pc()

        elif cmd == "endStuckGame":
            def _kill_wine() -> None:
                cur_dir = ctx["install_dir"]
                cur_prefix = ctx["prefix_dir"]
                assert isinstance(cur_dir, pathlib.Path) and isinstance(cur_prefix, pathlib.Path)
                wineserver = runner_path.parent / "wineserver"
                if wineserver.is_file():
                    env = build_runner_env(cur_dir, cur_prefix, runner_kind)
                    subprocess.run([str(wineserver), "-k"], env=env, check=False)
                with state_lock:
                    ctx["pc_stuck"] = False
                    ctx["busy"] = False
                    ctx["can_play"] = _is_game_installed()
                    ctx["status"] = "WINE PROCESSES TERMINATED"
                    ctx["status_kind"] = "info"
                _push_state()

            threading.Thread(target=_kill_wine, daemon=True).start()

        elif cmd == "openGameFolder":
            cur_dir = ctx["install_dir"]
            assert isinstance(cur_dir, pathlib.Path)
            _open_path_external(cur_dir)

        elif cmd == "openWebsite":
            if cfg.website_url:
                opener = shutil.which("xdg-open")
                if opener:
                    subprocess.Popen([opener, cfg.website_url], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            else:
                with state_lock:
                    ctx["status"] = "NO WEBSITE URL CONFIGURED IN LAUNCHER"
                    ctx["status_kind"] = "info"
                _push_state()

        elif cmd == "openDiscord":
            if cfg.discord_url:
                opener = shutil.which("xdg-open")
                if opener:
                    subprocess.Popen([opener, cfg.discord_url], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            else:
                with state_lock:
                    ctx["status"] = "ASK THE HOST FOR A DISCORD INVITE LINK"
                    ctx["status_kind"] = "info"
                _push_state()

        elif cmd == "openDonate":
            if cfg.donate_url:
                opener = shutil.which("xdg-open")
                if opener:
                    subprocess.Popen([opener, cfg.donate_url], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

        elif cmd == "openLog":
            cur_dir = ctx["install_dir"]
            assert isinstance(cur_dir, pathlib.Path)
            log_path = cur_dir / "ares35-debug.log"
            _open_path_external(log_path if log_path.is_file() else cur_dir)

        elif cmd == "chooseFolder":
            _choose_folder_gtk()

        elif cmd == "openMods":
            _open_mods_window_gtk()

        elif cmd == "minimize":
            win = ctx.get("window")
            if win is not None:
                win.minimize()

        elif cmd == "close":
            if not use_webkit:
                _send_js({"__a35_action": "close"})
                stop_event.set()
            else:
                win = ctx.get("window")
                if win is not None:
                    win.close()

        elif cmd == "dragStart":
            win = ctx.get("window")
            lp = ctx["last_press"]
            assert isinstance(lp, dict)
            ev = lp.get("event")
            if win is not None and ev is not None:
                surface = win.get_surface()
                if surface is not None and hasattr(surface, "begin_move"):
                    try:
                        surface.begin_move(ev.get_device(), 1, float(lp["x"]), float(lp["y"]), ev.get_time())
                    except Exception:
                        pass

    if not use_webkit:
        sse_count_fn_box: List[object] = [None]

        def _active_sse() -> int:
            fn = sse_count_fn_box[0]
            return int(fn()) if callable(fn) else 0

        def _on_sse_connect() -> None:
            sse_connected_once.set()

        def _on_bye() -> None:
            # DE: Kurze Verzögerung, falls der Nutzer die Seite nur neu lädt;
            #     nur beenden, wenn wirklich kein SSE-Client mehr verbunden ist.
            # EN: Short grace period in case the user is reloading the page;
            #     only stop when no SSE client remains connected.
            def _delayed_stop() -> None:
                time.sleep(1.5)
                if _active_sse() == 0 and not stop_event.is_set():
                    stop_event.set()

            threading.Thread(target=_delayed_stop, daemon=True).start()

        server, port, broadcast_fn, close_sse_fn, active_sse_fn = _start_browser_ui_http_server(
            ui_dir=ui_dir,
            token=session_token,
            inject_script=browser_bridge_shim,
            on_message=_dispatch_message,
            on_sse_connect=_on_sse_connect,
            on_bye=_on_bye,
            debug=debug,
        )
        sse_broadcast[0] = broadcast_fn
        sse_close_all[0] = close_sse_fn
        sse_count_fn_box[0] = active_sse_fn
        url = f"http://127.0.0.1:{port}/index.html"
        launched = _launch_browser_app_window(url)
        if launched is None:
            try:
                close_sse_fn()
                server.shutdown()
                server.server_close()
            except Exception:
                pass
            return None
        _browser_proc, browser_name = launched
        print(f"ARES-35 Launcher opened via {browser_name}: {url}")
        disconnected_since: Optional[float] = None
        try:
            # DE: Server so lange aktiv halten, wie ein Launcher-Fenster per SSE verbunden ist
            #     (Chromium/Flatpak übergibt --app-Fenster oft an eine laufende Instanz und beendet
            #     den Startprozess sofort – daher niemals über browser_proc.poll() abbrechen!).
            # EN: Keep the server alive as long as a launcher window is connected via SSE
            #     (Chromium/Flatpak often hands off --app windows to an existing instance and exits
            #     the launcher subprocess immediately - never stop based on browser_proc.poll()!).
            while not stop_event.is_set():
                if sse_connected_once.is_set():
                    if _active_sse() > 0:
                        disconnected_since = None
                    else:
                        if disconnected_since is None:
                            disconnected_since = time.monotonic()
                        elif time.monotonic() - disconnected_since >= 3.0:
                            break
                stop_event.wait(0.25)
        except KeyboardInterrupt:
            pass
        finally:
            try:
                close_sse_fn()
            except Exception:
                pass
            try:
                server.shutdown()
                server.server_close()
            except Exception:
                pass
            # DE: Dediziertes App-Fenster (Chromium/Brave/Edge) sauber schließen, falls window.close()
            #     vom Browser/Gamescope ignoriert wurde (nicht bei Firefox-Tabs).
            # EN: Cleanly close a dedicated Chromium/Brave/Edge app window if window.close() was
            #     ignored by the browser/Gamescope (never terminate Firefox user sessions).
            if stop_event.is_set() and "firefox" not in browser_name.lower() and _browser_proc.poll() is None:
                time.sleep(0.35)
                if _browser_proc.poll() is None:
                    try:
                        _browser_proc.terminate()
                    except Exception:
                        pass
        gt = ctx.get("game_thread")
        if isinstance(gt, threading.Thread) and gt.is_alive():
            gt.join()
            return int(ctx.get("game_rc", 0))
        return 0

    server, port = _start_ui_http_server(ui_dir, debug=debug)
    url = f"http://127.0.0.1:{port}/index.html"

    def _on_js_message(_ucm: object, js_val: object) -> None:
        try:
            raw = js_val.to_string()
            msg = json.loads(raw) if isinstance(raw, str) else {}
        except Exception:
            return
        if isinstance(msg, dict):
            _dispatch_message(msg)

    app = Gtk.Application(application_id=None, flags=Gio.ApplicationFlags.NON_UNIQUE)

    def _on_activate(application: Gtk.Application) -> None:
        win = Gtk.ApplicationWindow(application=application)
        win.set_title("ARES-35 Launcher")
        win.set_default_size(1120, 700)
        win.set_decorated(False)
        win.set_resizable(True)
        ctx["window"] = win

        ucm = WebKit.UserContentManager()
        ucm.add_script(
            WebKit.UserScript.new(
                bridge_shim,
                WebKit.UserContentInjectedFrames.TOP_FRAME,
                WebKit.UserScriptInjectionTime.START,
                None,
                None,
            )
        )
        ucm.register_script_message_handler("a35", None)
        ucm.connect("script-message-received::a35", _on_js_message)

        webview = WebKit.WebView(user_content_manager=ucm)
        settings = webview.get_settings()
        settings.set_enable_webgl(True)
        settings.set_enable_2d_canvas_acceleration(True)
        settings.set_enable_developer_extras(debug)
        bg = Gdk.RGBA()
        bg.parse("#080d12")
        webview.set_background_color(bg)
        ctx["webview"] = webview

        gesture = Gtk.GestureClick()
        gesture.set_button(1)
        gesture.set_propagation_phase(Gtk.PropagationPhase.CAPTURE)

        def _on_press(g: Gtk.GestureClick, _n: int, x: float, y: float) -> None:
            ctx["last_press"] = {"event": g.get_current_event(), "x": x, "y": y}

        gesture.connect("pressed", _on_press)
        webview.add_controller(gesture)

        win.set_child(webview)
        webview.load_uri(url)
        win.present()

    app.connect("activate", _on_activate)
    try:
        rc = app.run([])
    finally:
        ctx["webview"] = None
        ctx["window"] = None
        try:
            server.shutdown()
            server.server_close()
        except Exception:
            pass
    gt = ctx.get("game_thread")
    if isinstance(gt, threading.Thread) and gt.is_alive():
        gt.join()
        return int(ctx.get("game_rc", 0))
    return int(rc)


def main() -> int:
    # Fast-path for "mods" subcommand so all mod-manager flags/subcommands pass through cleanly
    # without requiring ARES35-Launcher.ps1.
    if len(sys.argv) >= 2 and sys.argv[1] == "setup-gui":
        gui_script = pathlib.Path(__file__).resolve().parent / "ares35-setup-gui.py"
        if not gui_script.is_file():
            raise RuntimeError(
                "Graphical setup assistant not found (expected: ares35-setup-gui.py next to ares35-linux.py)."
            )
        import importlib.util
        spec = importlib.util.spec_from_file_location("ares35_setup_gui", str(gui_script))
        if spec is None or spec.loader is None:
            raise RuntimeError("Could not load ares35-setup-gui.py.")
        gui_mod = importlib.util.module_from_spec(spec)
        sys.modules["ares35_setup_gui"] = gui_mod
        spec.loader.exec_module(gui_mod)
        return int(gui_mod.main(sys.argv[2:]))

    if len(sys.argv) >= 2 and sys.argv[1] == "mods":
        mods_mod = _load_mod_manager_module()
        if mods_mod is None:
            raise RuntimeError(
                "Mod manager not found (expected: mod-manager/ares35-mods.py next to ares35-linux.py)."
            )
        return int(mods_mod.run_cli(sys.argv[2:]))

    parser = argparse.ArgumentParser(
        description="ARES-35 Community Linux Launcher (32-Bit Wine / Proton)"
    )
    parser.add_argument(
        "command",
        nargs="?",
        choices=[
            "install",
            "play",
            "gui",
            "invite",
            "setup-prefix",
            "install-runner",
            "install-dxvk",
            "configure-hardware",
            "setup-gui",
            "runners",
            "mods",
            "self-update",
            "selftest",
        ],
        help="Action (opens an interactive menu if omitted)",
    )
    parser.add_argument("--launcher", help="Path to ARES35-Launcher.ps1")
    parser.add_argument("--ui-dir", help="Path to the original a35-launcher/ui folder (optional)")
    parser.add_argument("--dir", default="./ARES35-Online", help="Game installation directory (~11 GB)")
    parser.add_argument("--prefix", help="Wine/Proton prefix directory (default: <dir>/.wine32-prefix)")
    parser.add_argument("--runner", help="Path to Wine ('.../bin/wine', recommended) or Proton ('.../proton')")
    parser.add_argument("--game-arg", action="append", default=[], help="Extra launch arguments for FirefallClient.exe")
    parser.add_argument("--save-config", action="store_true", help="Save runner/prefix/launcher locally to <dir>/ares35-local.json")
    parser.add_argument("--force", action="store_true", help="Force reinstall for install-runner / install-dxvk / self-update")
    parser.add_argument("--staging", action="store_true", help="With 'install-runner': install non-Proton Kron4ek wine-11.23-staging (helpful on Wayland/KDE/Arch/Steam Deck)")
    parser.add_argument("--gamescope", action="store_true", help="Launch FirefallClient.exe inside gamescope (auto-enabled on COSMIC Wayland)")
    parser.add_argument("--no-gamescope", action="store_true", help="Disable automatic gamescope wrapping on COSMIC Wayland")
    parser.add_argument("--check", action="store_true", help="With 'self-update': only check for updates without installing")
    parser.add_argument("--no-auto-runner", action="store_true", help="Skip automatic download of Wine-Proton (Kron4ek) during install")
    parser.add_argument("--no-auto-dxvk", action="store_true", help="Skip automatic DXVK installation during install / configure-hardware")
    parser.add_argument("--gui", action="store_true", help="Open the original ARES-35 Launcher UI (or login dialog fallback)")
    parser.add_argument("--simple-gui", action="store_true", help="Force the simple login dialog instead of the WebView UI")
    parser.add_argument("--debug", action="store_true", help="Enable Wine/Proton debug log when launching the game")
    args = parser.parse_args()

    if args.gamescope:
        os.environ["ARES35_GAMESCOPE"] = "1"
    elif args.no_gamescope:
        os.environ["ARES35_GAMESCOPE"] = "0"

    if args.command == "install-runner":
        install_recommended_runner(force=args.force, prefer_staging=args.staging)
        return 0

    if args.command == "runners":
        runners = detect_runners()
        if not runners:
            print("No Wine/Proton runners found.")
            return 1
        for i, (name, path, kind) in enumerate(runners, start=1):
            print(f"{i}. [{kind}] {name}\n   {path}")
        return 0

    if args.command == "selftest":
        ps1 = None
        try:
            ps1 = find_ps1_launcher(args.launcher)
        except FileNotFoundError:
            pass
        run_selftest(ps1)
        return 0

    if args.command == "self-update":
        info = check_for_script_update(timeout=10.0)
        if args.check:
            if info.get("error"):
                print(f"Update check note: {info['error']}")
                return 1
            if info.get("update_available"):
                print(
                    f"Update available: v{info['latest']} (installed: v{info['current']})\n"
                    f"Release: {info['release_url']}\n"
                    "Run 'python3 ares35-linux.py self-update' to install."
                )
            else:
                print(f"ARES-35 Linux is up to date (v{info['current']}).")
            return 0
        self_update_scripts(force=args.force, check_info=info)
        return 0

    if args.command == "install-dxvk":
        install_dir = pathlib.Path(args.dir).expanduser().resolve()
        local_cfg = load_local_settings(install_dir)
        prefix_arg = args.prefix or (str(local_cfg["prefix"]) if local_cfg.get("prefix") else None)
        prefix_dir = pathlib.Path(prefix_arg).expanduser().resolve() if prefix_arg else (install_dir / ".wine32-prefix")
        install_dxvk(install_dir, prefix_dir, force=args.force)
        return 0

    install_dir = pathlib.Path(args.dir).expanduser().resolve()
    local_cfg = load_local_settings(install_dir)

    launcher_arg = args.launcher or (str(local_cfg["launcher"]) if local_cfg.get("launcher") else None)
    runner_arg = args.runner or (str(local_cfg["runner"]) if local_cfg.get("runner") else None)
    prefix_arg = args.prefix or (str(local_cfg["prefix"]) if local_cfg.get("prefix") else None)

    ps1_path = find_ps1_launcher(launcher_arg)
    cfg = parse_ps1_config(ps1_path)

    def resolve_runner_and_prefix(auto_install_runner: bool = False) -> Tuple[pathlib.Path, str, pathlib.Path]:
        if auto_install_runner:
            r_path, r_kind = ensure_recommended_runner(runner_arg, auto_install=not args.no_auto_runner)
        else:
            r_path, r_kind = select_runner(runner_arg)
            if r_kind == "wine" and detect_steam_deck()[0]:
                r_path = _maybe_repair_steamdeck_runner(r_path, auto_install=not args.no_auto_runner)
        if prefix_arg:
            p_dir = pathlib.Path(prefix_arg).expanduser().resolve()
        else:
            p_dir = install_dir / (".wine32-prefix" if r_kind == "wine" else ".proton-prefix")
        if args.save_config:
            keep_env = {
                k: os.environ[k]
                for k in ("WINEARCH", "WINEDLLOVERRIDES", "DXVK_FILTER_DEVICE_NAME")
                if k in os.environ
            }
            saved = save_local_settings(install_dir, ps1_path, p_dir, r_path, keep_env)
            local_cfg.clear()
            local_cfg.update(load_local_settings(install_dir))
            print(f"Local settings saved to: {saved}")
        return r_path, r_kind, p_dir

    cmd = args.command
    if not cmd:
        print("=== ARES-35 Linux Launcher ===")
        print(f"Launcher config : {ps1_path}")
        print(f"Game folder     : {install_dir}")
        print("1) Create account (with invite code)")
        print("2) Install / update game (incl. runner, prefix, hardware & DXVK)")
        print("3) Open graphical setup assistant (Setup GUI)")
        print("4) Set up 32-bit Wine prefix, shader DLLs & certificate")
        print("5) Configure hardware & DXVK v2.6.2")
        if detect_steam_deck()[0]:
            print(f"6) Install recommended Steam Deck runner 'Kron4ek {KRON4EK_STEAMDECK_RUNNER_DIR_NAME}' (non-Proton)")
        else:
            print("6) Install recommended runner 'Wine-Proton (Kron4ek) Latest'")
        print("7) Launch game (Play)")
        print("8) List detected Wine/Proton runners")
        print("9) Manage mods (Mod Manager)")
        print("10) Check for script updates / 1-click self-update (GitHub)")
        choice = input("Choice [1-10]: ").strip()
        cmd = {
            "1": "invite",
            "2": "install",
            "3": "setup-gui",
            "4": "setup-prefix",
            "5": "configure-hardware",
            "6": "install-runner",
            "7": "play",
            "8": "runners",
            "9": "mods",
            "10": "self-update",
        }.get(choice, "")
        if not cmd:
            print("Cancelled.")
            return 0

    if cmd == "setup-gui":
        gui_script = pathlib.Path(__file__).resolve().parent / "ares35-setup-gui.py"
        if not gui_script.is_file():
            raise RuntimeError("ares35-setup-gui.py not found.")
        import importlib.util
        spec = importlib.util.spec_from_file_location("ares35_setup_gui", str(gui_script))
        if spec is None or spec.loader is None:
            raise RuntimeError("Could not load ares35-setup-gui.py.")
        gui_mod = importlib.util.module_from_spec(spec)
        sys.modules["ares35_setup_gui"] = gui_mod
        spec.loader.exec_module(gui_mod)
        return int(gui_mod.main(["--dir", str(install_dir)]))

    if cmd == "install-runner":
        install_recommended_runner(force=args.force, prefer_staging=args.staging)
        return 0

    if cmd == "self-update":
        self_update_scripts(force=args.force)
        return 0

    if cmd == "configure-hardware":
        runner_path, _runner_kind, prefix_dir = resolve_runner_and_prefix(auto_install_runner=True)
        run_hardware_and_dxvk_setup(
            install_dir=install_dir,
            ps1_path=ps1_path,
            prefix_dir=prefix_dir,
            runner_path=runner_path,
            auto_dxvk=not args.no_auto_dxvk,
        )
        return 0

    if cmd == "mods":
        mods_mod = _load_mod_manager_module()
        if mods_mod is None:
            raise RuntimeError("Mod manager not found (mod-manager/ares35-mods.py).")
        return int(mods_mod.run_cli(["--dir", str(install_dir)] + (["--gui"] if args.gui else [])))

    if cmd == "runners":
        for i, (name, path, kind) in enumerate(detect_runners(), start=1):
            print(f"{i}. [{kind}] {name} -> {path}")
        return 0

    if cmd == "invite":
        print("Checking whether the server accepts invite codes...")
        if not check_invite_offered(cfg):
            print("The server is not currently accepting invite codes (or is unreachable).")
            return 1
        code = input("Invite code (A35-...): ").strip()
        login = input("Desired email / username (login): ").strip()
        # DE: Warnung bei Zahlen oder Sonderzeichen (derzeit Server-Probleme).
        # EN: Warn on digits or special characters (currently causes server issues).
        if username_has_digits_or_special(login):
            print(
                "WARNING / WARNUNG: Your username/login contains digits or special characters. "
                "There are currently server issues with this – please use letters only (A-Z) if possible.\n"
                "  (Dein Benutzername/Login enthält Zahlen oder Sonderzeichen. Damit gibt es derzeit "
                "Server-Probleme – bitte möglichst nur Buchstaben A-Z verwenden.)"
            )
        pw1 = getpass.getpass("Password (10-128 chars): ")
        pw2 = getpass.getpass("Repeat password: ")
        if pw1 != pw2:
            print("Passwords do not match.")
            return 1
        ok, msg = redeem_invite(cfg, code, login, pw1)
        print(msg)
        return 0 if ok else 1

    if cmd == "setup-prefix":
        runner_path, runner_kind, prefix_dir = resolve_runner_and_prefix(auto_install_runner=True)
        setup_prefix(install_dir, prefix_dir, runner_path, runner_kind)
        return 0

    if cmd == "install":
        login, password = prompt_credentials()
        auth = new_auth(cfg, login, password)
        install_or_update(cfg, install_dir, auth)
        try:
            runner_path, runner_kind, prefix_dir = resolve_runner_and_prefix(auto_install_runner=True)
            setup_prefix(install_dir, prefix_dir, runner_path, runner_kind)
            # DE: Nach dem Prefix-Setup direkt Hardware erkennen, ares35-local.json schreiben und DXVK v2.6.2 installieren.
            # EN: After prefix setup, run hardware detection, write ares35-local.json, and install DXVK v2.6.2.
            run_hardware_and_dxvk_setup(
                install_dir=install_dir,
                ps1_path=ps1_path,
                prefix_dir=prefix_dir,
                runner_path=runner_path,
                auto_dxvk=not args.no_auto_dxvk,
            )
            local_cfg.clear()
            local_cfg.update(load_local_settings(install_dir))
        except Exception as exc:
            print(f"Note during prefix/graphics setup: {exc}")
        print("\nDone! You can now launch the game with 'gui' or 'play --gui'.")
        return 0

    if cmd == "gui" or (cmd == "play" and args.gui and not args.simple_gui):
        runner_path, runner_kind, prefix_dir = resolve_runner_and_prefix()
        ui_dir = find_webui_dir(ps1_path, install_dir, explicit=args.ui_dir)
        if ui_dir is None:
            if cmd == "gui":
                raise RuntimeError(
                    "Original launcher UI (a35-launcher/ui/index.html) not found.\n"
                    f"Searched next to: {ps1_path.parent} and {install_dir}\n"
                    "Please make sure the complete 'ARES-35 Launcher' folder "
                    "(including the a35-launcher/ui/ subfolder) is present."
                )
        else:
            rc = run_webui_launcher(
                cfg=cfg,
                ps1_path=ps1_path,
                install_dir=install_dir,
                prefix_dir=prefix_dir,
                runner_path=runner_path,
                runner_kind=runner_kind,
                local_cfg=local_cfg,
                ui_dir=ui_dir,
                extra_args=args.game_arg,
                debug=args.debug,
            )
            if rc is not None:
                return rc
            if cmd == "gui":
                raise RuntimeError(
                    "Neither GTK4/WebKitGTK 6.0 nor a supported browser (Chrome/Chromium/Firefox/xdg-open) was found."
                )

    if cmd == "play":
        runner_path, runner_kind, prefix_dir = resolve_runner_and_prefix()
        default_login = str(local_cfg.get("last_login", "") or "")
        if args.gui:
            creds = prompt_credentials_gui(default_login=default_login)
            if creds is None:
                return 0
            login, password = creds
        else:
            login, password = prompt_credentials(default_login=default_login)
        # Remember last used email (never the password!) in local settings if file exists
        if login and login != default_login:
            if persist_last_login(install_dir, login):
                local_cfg["last_login"] = login
        auth = new_auth(cfg, login, password)
        return play_game(
            cfg, install_dir, prefix_dir, auth, runner_path, runner_kind, args.game_arg, debug=args.debug
        )

    return 0


if __name__ == "__main__":
    use_gui = ("--gui" in sys.argv) or (len(sys.argv) >= 2 and sys.argv[1] == "gui")
    try:
        sys.exit(main())
    except KeyboardInterrupt:
        print("\nCancelled.")
        sys.exit(130)
    except Exception as exc:
        print(f"\nError: {exc}", file=sys.stderr)
        if use_gui:
            show_gui_error(str(exc))
        sys.exit(1)
