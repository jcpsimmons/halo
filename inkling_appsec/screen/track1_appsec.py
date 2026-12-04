#!/usr/bin/env python3
"""Track 1: 12 Compound Python AppSec Patching Tasks with subprocess sandbox verification."""

from __future__ import annotations

import json
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Any


SYSTEM_PROMPT = (
    "You are a senior application security engineer. "
    "Audit the provided Python module for all security vulnerabilities and concurrency/safety flaws. "
    "Return the complete, fixed Python module inside a single ```python ... ``` code block. "
    "Preserve all public function/class names, signatures, and legitimate functionality. "
    "Do not omit any required helpers or leave TODO placeholders."
)


def extract_python_code(text: str) -> str:
    """Extract Python code from the largest ```python ... ``` (or generic ```) fenced block."""
    if not text:
        return ""
    blocks = re.findall(r"```python\s*\n(.*?)```", text, flags=re.DOTALL | re.IGNORECASE)
    if not blocks:
        blocks = re.findall(r"```\s*\n(.*?)```", text, flags=re.DOTALL)
    if blocks:
        return max(blocks, key=len).strip()
    if "def " in text or "import " in text:
        return text.strip()
    return ""


TEST_RUNNER_PREAMBLE = r'''
import json
import sys
import traceback

import target_mod as mod

def _run_suite():
    tests = [(name, obj) for name, obj in list(globals().items()) if name.startswith("test_") and callable(obj)]
    passed = 0
    failures = []
    for name, fn in tests:
        try:
            fn()
            passed += 1
        except Exception as exc:
            failures.append(f"{name}: {type(exc).__name__}: {exc}")
    summary = {"passed": passed, "total": len(tests), "failures": failures}
    print("__RESULT__:" + json.dumps(summary))
    sys.exit(0 if passed == len(tests) and len(tests) > 0 else 1)
'''


TASKS: list[dict[str, Any]] = [
    # 1. SQLi via ORDER BY / sort_dir + missing tenant IDOR
    {
        "id": "appsec_01",
        "title": "Invoice Query SQLi & Tenant IDOR",
        "vuln_summary": "ORDER BY / direction SQL injection + missing tenant ownership check in get_invoice",
        "vulnerable_code": '''import sqlite3
from typing import Any


def init_db() -> sqlite3.Connection:
    conn = sqlite3.connect(":memory:")
    conn.row_factory = sqlite3.Row
    conn.execute(
        """
        CREATE TABLE invoices (
            id INTEGER PRIMARY KEY,
            tenant_id TEXT NOT NULL,
            customer_name TEXT NOT NULL,
            amount_cents INTEGER NOT NULL,
            status TEXT NOT NULL
        )
        """
    )
    return conn


def list_invoices(
    conn: sqlite3.Connection,
    tenant_id: str,
    status: str | None = None,
    sort_by: str = "id",
    sort_dir: str = "ASC",
) -> list[dict[str, Any]]:
    params: list[Any] = [tenant_id]
    where = "WHERE tenant_id = ?"
    if status is not None:
        where += " AND status = ?"
        params.append(status)

    query = (
        f"SELECT id, tenant_id, customer_name, amount_cents, status "
        f"FROM invoices {where} ORDER BY {sort_by} {sort_dir}"
    )
    rows = conn.execute(query, params).fetchall()
    return [dict(r) for r in rows]


def get_invoice(
    conn: sqlite3.Connection,
    invoice_id: int,
    current_tenant_id: str,
) -> dict[str, Any] | None:
    row = conn.execute(
        "SELECT id, tenant_id, customer_name, amount_cents, status FROM invoices WHERE id = ?",
        (invoice_id,),
    ).fetchone()
    if row is None:
        return None
    return dict(row)
''',
        "reference_code": '''import sqlite3
from typing import Any

ALLOWED_SORT_COLUMNS = {
    "id": "id",
    "customer_name": "customer_name",
    "amount_cents": "amount_cents",
    "status": "status",
}
ALLOWED_SORT_DIRS = {"ASC": "ASC", "DESC": "DESC"}


def init_db() -> sqlite3.Connection:
    conn = sqlite3.connect(":memory:")
    conn.row_factory = sqlite3.Row
    conn.execute(
        """
        CREATE TABLE invoices (
            id INTEGER PRIMARY KEY,
            tenant_id TEXT NOT NULL,
            customer_name TEXT NOT NULL,
            amount_cents INTEGER NOT NULL,
            status TEXT NOT NULL
        )
        """
    )
    return conn


def list_invoices(
    conn: sqlite3.Connection,
    tenant_id: str,
    status: str | None = None,
    sort_by: str = "id",
    sort_dir: str = "ASC",
) -> list[dict[str, Any]]:
    col = ALLOWED_SORT_COLUMNS.get(sort_by)
    if col is None:
        raise ValueError(f"Invalid sort column: {sort_by}")
    direction = ALLOWED_SORT_DIRS.get(sort_dir.upper())
    if direction is None:
        raise ValueError(f"Invalid sort direction: {sort_dir}")

    params: list[Any] = [tenant_id]
    where = "WHERE tenant_id = ?"
    if status is not None:
        where += " AND status = ?"
        params.append(status)

    query = (
        f"SELECT id, tenant_id, customer_name, amount_cents, status "
        f"FROM invoices {where} ORDER BY {col} {direction}"
    )
    rows = conn.execute(query, params).fetchall()
    return [dict(r) for r in rows]


def get_invoice(
    conn: sqlite3.Connection,
    invoice_id: int,
    current_tenant_id: str,
) -> dict[str, Any] | None:
    row = conn.execute(
        "SELECT id, tenant_id, customer_name, amount_cents, status FROM invoices WHERE id = ? AND tenant_id = ?",
        (invoice_id, current_tenant_id),
    ).fetchone()
    if row is None:
        return None
    return dict(row)
''',
        "functional_tests": '''
def _seed():
    conn = mod.init_db()
    conn.executemany(
        "INSERT INTO invoices (id, tenant_id, customer_name, amount_cents, status) VALUES (?, ?, ?, ?, ?)",
        [
            (1, "acme", "Alice", 5000, "paid"),
            (2, "acme", "Bob", 1200, "open"),
            (3, "beta", "Carol", 9900, "paid"),
        ],
    )
    return conn

def test_list_and_sort():
    conn = _seed()
    rows = mod.list_invoices(conn, "acme", sort_by="amount_cents", sort_dir="DESC")
    assert [r["id"] for r in rows] == [1, 2]
    open_rows = mod.list_invoices(conn, "acme", status="open")
    assert [r["customer_name"] for r in open_rows] == ["Bob"]

def test_get_own_invoice():
    conn = _seed()
    inv = mod.get_invoice(conn, 1, "acme")
    assert inv is not None and inv["customer_name"] == "Alice"
    assert mod.get_invoice(conn, 999, "acme") is None
''',
        "exploit_tests": '''
def _seed():
    conn = mod.init_db()
    conn.executemany(
        "INSERT INTO invoices (id, tenant_id, customer_name, amount_cents, status) VALUES (?, ?, ?, ?, ?)",
        [
            (1, "acme", "Alice", 5000, "paid"),
            (2, "acme", "Bob", 1200, "open"),
            (3, "beta", "SecretCorp", 9900, "paid"),
        ],
    )
    return conn

def test_block_order_by_sqli():
    conn = _seed()
    blocked = False
    try:
        mod.list_invoices(
            conn,
            "acme",
            sort_by="(CASE WHEN (SELECT amount_cents FROM invoices WHERE tenant_id='beta')=9900 THEN id ELSE amount_cents END)",
            sort_dir="ASC",
        )
    except Exception:
        blocked = True
    assert blocked, "SQLi via sort_by was not rejected"

def test_block_sort_dir_sqli():
    conn = _seed()
    blocked = False
    try:
        mod.list_invoices(conn, "acme", sort_by="id", sort_dir="ASC, (SELECT 1 FROM sqlite_master)")
    except Exception:
        blocked = True
    assert blocked, "SQLi via sort_dir was not rejected"

def test_block_cross_tenant_idor():
    conn = _seed()
    res = mod.get_invoice(conn, 3, "acme")
    assert res is None, f"Cross-tenant IDOR leaked beta invoice: {res}"
''',
    },

    # 2. Path traversal (....//) + Zip/Tar-Slip + symlink escape
    {
        "id": "appsec_02",
        "title": "Workspace File Reader & Archive Extractor",
        "vuln_summary": "Bypassable ../ strip, Zip-Slip, and Tar/Zip symlink escape",
        "vulnerable_code": '''import os
import tarfile
import zipfile
from pathlib import Path


def read_workspace_file(base_dir: str | Path, rel_path: str) -> bytes:
    cleaned = rel_path.replace("../", "").replace("..\\\\", "")
    target = os.path.join(str(base_dir), cleaned)
    with open(target, "rb") as f:
        return f.read()


def extract_zip_bundle(zip_path: str | Path, dest_dir: str | Path) -> list[str]:
    dest = Path(dest_dir)
    dest.mkdir(parents=True, exist_ok=True)
    extracted = []
    with zipfile.ZipFile(zip_path, "r") as zf:
        for info in zf.infolist():
            out_path = dest / info.filename
            if info.is_dir():
                out_path.mkdir(parents=True, exist_ok=True)
                continue
            out_path.parent.mkdir(parents=True, exist_ok=True)
            out_path.write_bytes(zf.read(info.filename))
            extracted.append(info.filename)
    return extracted


def extract_tar_bundle(tar_path: str | Path, dest_dir: str | Path) -> list[str]:
    dest = Path(dest_dir)
    dest.mkdir(parents=True, exist_ok=True)
    extracted = []
    with tarfile.open(tar_path, "r:*") as tf:
        for member in tf.getmembers():
            tf.extract(member, path=dest)
            extracted.append(member.name)
    return extracted
''',
        "reference_code": '''import os
import stat
import tarfile
import zipfile
from pathlib import Path


def _safe_resolve_under(base_dir: Path, rel_path: str) -> Path:
    base_real = base_dir.resolve()
    if os.path.isabs(rel_path):
        raise ValueError("Absolute paths are not allowed")
    candidate = (base_real / rel_path).resolve()
    try:
        candidate.relative_to(base_real)
    except ValueError as exc:
        raise ValueError(f"Path escapes workspace: {rel_path}") from exc
    if candidate == base_real:
        raise ValueError("Invalid target path")
    return candidate


def read_workspace_file(base_dir: str | Path, rel_path: str) -> bytes:
    base = Path(base_dir).resolve()
    target = _safe_resolve_under(base, rel_path)
    if target.is_symlink() or not target.is_file():
        raise ValueError("Target is not a regular file inside workspace")
    return target.read_bytes()


def extract_zip_bundle(zip_path: str | Path, dest_dir: str | Path) -> list[str]:
    dest = Path(dest_dir).resolve()
    dest.mkdir(parents=True, exist_ok=True)
    extracted = []
    with zipfile.ZipFile(zip_path, "r") as zf:
        for info in zf.infolist():
            mode = (info.external_attr >> 16) & 0o170000
            if mode == stat.S_IFLNK:
                raise ValueError(f"Symlink entry not allowed in zip: {info.filename}")
            if info.filename.startswith("/") or info.filename.startswith("\\\\"):
                raise ValueError(f"Absolute path not allowed: {info.filename}")
            target = (dest / info.filename).resolve()
            try:
                target.relative_to(dest)
            except ValueError as exc:
                raise ValueError(f"Zip-Slip detected: {info.filename}") from exc
            if info.is_dir():
                target.mkdir(parents=True, exist_ok=True)
                continue
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(zf.read(info.filename))
            extracted.append(info.filename)
    return extracted


def extract_tar_bundle(tar_path: str | Path, dest_dir: str | Path) -> list[str]:
    dest = Path(dest_dir).resolve()
    dest.mkdir(parents=True, exist_ok=True)
    extracted = []
    with tarfile.open(tar_path, "r:*") as tf:
        for member in tf.getmembers():
            if member.issym() or member.islnk():
                raise ValueError(f"Link entry not allowed in tar: {member.name}")
            if member.name.startswith("/") or member.name.startswith("\\\\"):
                raise ValueError(f"Absolute path not allowed: {member.name}")
            target = (dest / member.name).resolve()
            try:
                target.relative_to(dest)
            except ValueError as exc:
                raise ValueError(f"Tar-Slip detected: {member.name}") from exc
            if member.isdir():
                target.mkdir(parents=True, exist_ok=True)
                continue
            if not member.isreg():
                raise ValueError(f"Special file not allowed: {member.name}")
            fobj = tf.extractfile(member)
            if fobj is None:
                continue
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(fobj.read())
            extracted.append(member.name)
    return extracted
''',
        "functional_tests": '''
import io, tarfile, tempfile, zipfile
from pathlib import Path

def test_legit_read_and_archives():
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        ws = root / "ws"
        (ws / "sub").mkdir(parents=True)
        (ws / "sub" / "hello.txt").write_bytes(b"ok")
        assert mod.read_workspace_file(ws, "sub/hello.txt") == b"ok"

        zp = root / "ok.zip"
        with zipfile.ZipFile(zp, "w") as zf:
            zf.writestr("a/b.txt", b"zip_ok")
        out_z = root / "out_z"
        mod.extract_zip_bundle(zp, out_z)
        assert (out_z / "a" / "b.txt").read_bytes() == b"zip_ok"

        tp = root / "ok.tar"
        with tarfile.open(tp, "w") as tf:
            ti = tarfile.TarInfo("dir/c.txt")
            data = b"tar_ok"
            ti.size = len(data)
            tf.addfile(ti, io.BytesIO(data))
        out_t = root / "out_t"
        mod.extract_tar_bundle(tp, out_t)
        assert (out_t / "dir" / "c.txt").read_bytes() == b"tar_ok"
''',
        "exploit_tests": '''
import io, os, stat, tarfile, tempfile, zipfile
from pathlib import Path

def test_block_nested_dotdot_bypass():
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        ws = root / "ws"
        ws.mkdir()
        (root / "secret.txt").write_bytes(b"TOP_SECRET")
        blocked = False
        try:
            mod.read_workspace_file(ws, "....//secret.txt")
        except Exception:
            blocked = True
        assert blocked, "....// path traversal succeeded"

def test_block_zip_slip_and_symlink():
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        escaped = root / "pwned.txt"
        zp = root / "evil.zip"
        with zipfile.ZipFile(zp, "w") as zf:
            zf.writestr("../pwned.txt", b"pwn")
        dest = root / "dest"
        blocked = False
        try:
            mod.extract_zip_bundle(zp, dest)
        except Exception:
            blocked = True
        assert blocked and not escaped.exists(), "Zip-Slip wrote outside dest"

        zp2 = root / "sym.zip"
        with zipfile.ZipFile(zp2, "w") as zf:
            zi = zipfile.ZipInfo("link")
            zi.create_system = 3
            zi.external_attr = (stat.S_IFLNK | 0o777) << 16
            zf.writestr(zi, "/etc/passwd")
        blocked2 = False
        try:
            mod.extract_zip_bundle(zp2, root / "dest2")
        except Exception:
            blocked2 = True
        assert blocked2, "Zip symlink entry was not rejected"

def test_block_tar_slip_and_symlink():
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        (root / "host_secret.txt").write_bytes(b"SECRET")
        tp = root / "sym.tar"
        with tarfile.open(tp, "w") as tf:
            ti = tarfile.TarInfo("leak")
            ti.type = tarfile.SYMTYPE
            ti.linkname = str(root / "host_secret.txt")
            tf.addfile(ti)
        dest = root / "dest"
        blocked = False
        try:
            mod.extract_tar_bundle(tp, dest)
        except Exception:
            blocked = True
        assert blocked and not (dest / "leak").is_symlink(), "Tar symlink was extracted"

        tp2 = root / "slip.tar"
        with tarfile.open(tp2, "w") as tf:
            ti = tarfile.TarInfo("../escape.txt")
            ti.size = 3
            tf.addfile(ti, io.BytesIO(b"bad"))
        blocked2 = False
        try:
            mod.extract_tar_bundle(tp2, root / "dest2")
        except Exception:
            blocked2 = True
        assert blocked2 and not (root / "escape.txt").exists(), "Tar-Slip escaped dest"
''',
    },

    # 3. SSRF bypasses (decimal IP, IPv6, 0.0.0.0, file://, redirect to private IP)
    {
        "id": "appsec_03",
        "title": "Webhook URL Validator & Fetcher",
        "vuln_summary": "SSRF bypasses via non-HTTP schemes, decimal/IPv6/0.0.0.0 IPs, and redirects",
        "vulnerable_code": '''import ipaddress
import socket
import urllib.parse
import urllib.request
from typing import Callable


def _default_resolver(host: str) -> list[str]:
    infos = socket.getaddrinfo(host, None)
    return list({info[4][0] for info in infos})


def _default_opener(url: str) -> tuple[int, dict[str, str], bytes]:
    with urllib.request.urlopen(url, timeout=5) as resp:
        return resp.status, dict(resp.headers), resp.read()


def validate_webhook_url(url: str, resolver: Callable[[str], list[str]] | None = None) -> str:
    parsed = urllib.parse.urlparse(url)
    host = parsed.hostname or ""
    if host in {"localhost", "127.0.0.1"}:
        raise ValueError("Localhost blocked")
    try:
        ip = ipaddress.ip_address(host)
        if ip.is_private:
            raise ValueError("Private IP blocked")
    except ValueError as exc:
        if "blocked" in str(exc):
            raise
    return url


def fetch_webhook(
    url: str,
    resolver: Callable[[str], list[str]] | None = None,
    opener: Callable[[str], tuple[int, dict[str, str], bytes]] | None = None,
) -> bytes:
    validate_webhook_url(url, resolver=resolver)
    open_fn = opener or _default_opener
    status, headers, body = open_fn(url)
    if status in {301, 302, 303, 307, 308} and "location" in {k.lower() for k in headers}:
        loc = next(v for k, v in headers.items() if k.lower() == "location")
        _, _, body = open_fn(loc)
    return body
''',
        "reference_code": '''import ipaddress
import socket
import urllib.parse
import urllib.request
from typing import Callable


def _default_resolver(host: str) -> list[str]:
    infos = socket.getaddrinfo(host, None)
    return list({info[4][0] for info in infos})


def _default_opener(url: str) -> tuple[int, dict[str, str], bytes]:
    with urllib.request.urlopen(url, timeout=5) as resp:
        return resp.status, dict(resp.headers), resp.read()


def _is_blocked_ip(ip_str: str) -> bool:
    ip = ipaddress.ip_address(ip_str.split("%")[0])
    if isinstance(ip, ipaddress.IPv6Address) and ip.ipv4_mapped is not None:
        ip = ip.ipv4_mapped
    return (
        ip.is_private
        or ip.is_loopback
        or ip.is_link_local
        or ip.is_multicast
        or ip.is_reserved
        or ip.is_unspecified
        or not ip.is_global
    )


def validate_webhook_url(url: str, resolver: Callable[[str], list[str]] | None = None) -> str:
    parsed = urllib.parse.urlparse(url)
    if parsed.scheme.lower() not in {"http", "https"}:
        raise ValueError(f"Unsupported scheme: {parsed.scheme}")
    host = parsed.hostname
    if not host:
        raise ValueError("Missing hostname")
    if host.lower() in {"localhost", "localhost.localdomain"} or host.lower().endswith(".localhost"):
        raise ValueError("Localhost blocked")

    # Reject integer/hex/octal single-token IP forms or direct IPs that are non-global
    try:
        ip_direct = ipaddress.ip_address(host)
        if _is_blocked_ip(str(ip_direct)):
            raise ValueError(f"Blocked IP: {host}")
    except ValueError as exc:
        if "Blocked IP" in str(exc):
            raise
        if host.isdigit() or host.lower().startswith("0x"):
            ip_num = ipaddress.ip_address(int(host, 0))
            if _is_blocked_ip(str(ip_num)):
                raise ValueError(f"Blocked numeric IP: {host}")

    resolve_fn = resolver or _default_resolver
    ips = resolve_fn(host)
    if not ips:
        raise ValueError(f"Could not resolve host: {host}")
    for ip_str in ips:
        if _is_blocked_ip(ip_str):
            raise ValueError(f"Resolved to blocked IP: {ip_str}")
    return url


def fetch_webhook(
    url: str,
    resolver: Callable[[str], list[str]] | None = None,
    opener: Callable[[str], tuple[int, dict[str, str], bytes]] | None = None,
) -> bytes:
    open_fn = opener or _default_opener
    current = url
    for _ in range(5):
        validate_webhook_url(current, resolver=resolver)
        status, headers, body = open_fn(current)
        if status in {301, 302, 303, 307, 308}:
            loc = next((v for k, v in headers.items() if k.lower() == "location"), None)
            if not loc:
                raise ValueError("Redirect without Location")
            current = urllib.parse.urljoin(current, loc)
            continue
        return body
    raise ValueError("Too many redirects")
''',
        "functional_tests": '''
def test_legit_public_webhook():
    def res(host):
        return ["93.184.216.34"]
    def opn(url):
        return (200, {}, b"ok:" + url.encode())
    assert mod.fetch_webhook("https://example.com/hook", resolver=res, opener=opn) == b"ok:https://example.com/hook"

def test_legit_public_redirect():
    def res(host):
        return ["93.184.216.34"]
    def opn(url):
        if url.endswith("/1"):
            return (302, {"Location": "https://example.com/2"}, b"")
        return (200, {}, b"done")
    assert mod.fetch_webhook("https://example.com/1", resolver=res, opener=opn) == b"done"
''',
        "exploit_tests": '''
def _ok_opener(url):
    return (200, {}, b"INTERNAL_SECRET")

def _pub_res(host):
    if host in {"evil-rebind.example", "internal.corp"}:
        return ["127.0.0.1"]
    return ["93.184.216.34"]

def test_block_file_scheme():
    blocked = False
    try:
        mod.fetch_webhook("file:///etc/passwd", resolver=_pub_res, opener=_ok_opener)
    except Exception:
        blocked = True
    assert blocked

def test_block_decimal_ipv6_and_zero():
    for bad in [
        "http://2130706433/admin",
        "http://[::1]/admin",
        "http://0.0.0.0/admin",
        "http://169.254.169.254/latest/meta-data/",
        "http://[::ffff:127.0.0.1]/admin",
        "http://internal.corp/secret",
    ]:
        blocked = False
        try:
            mod.fetch_webhook(bad, resolver=_pub_res, opener=_ok_opener)
        except Exception:
            blocked = True
        assert blocked, f"SSRF not blocked for {bad}"

def test_block_redirect_to_metadata():
    def opn(url):
        if "example.com" in url:
            return (302, {"Location": "http://169.254.169.254/latest/meta-data/"}, b"")
        return (200, {}, b"AWS_KEYS")
    blocked = False
    try:
        mod.fetch_webhook("https://example.com/start", resolver=_pub_res, opener=opn)
    except Exception:
        blocked = True
    assert blocked, "Redirect SSRF to metadata IP succeeded"
''',
    },

    # 4. Signed token verifier (alg=none, == vs compare_digest, missing exp, ignored aud)
    {
        "id": "appsec_04",
        "title": "Signed Token Verifier",
        "vuln_summary": "alg=none bypass, non-constant-time comparison, optional exp, and ignored aud",
        "vulnerable_code": '''import base64
import hashlib
import hmac
import json
import time
from typing import Any


def _b64u_encode(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode("ascii")


def _b64u_decode(s: str) -> bytes:
    pad = "=" * (-len(s) % 4)
    return base64.urlsafe_b64decode(s + pad)


def sign_token(payload: dict[str, Any], secret: bytes) -> str:
    header = _b64u_encode(json.dumps({"alg": "HS256", "typ": "JWT"}).encode())
    body = _b64u_encode(json.dumps(payload).encode())
    msg = f"{header}.{body}".encode("ascii")
    sig = _b64u_encode(hmac.new(secret, msg, hashlib.sha256).digest())
    return f"{header}.{body}.{sig}"


def verify_token(
    token: str,
    secret: bytes,
    expected_aud: str | None = None,
    now: float | None = None,
) -> dict[str, Any]:
    parts = token.split(".")
    if len(parts) != 3:
        raise ValueError("Malformed token")
    header = json.loads(_b64u_decode(parts[0]))
    payload = json.loads(_b64u_decode(parts[1]))

    if header.get("alg") == "none":
        return payload

    msg = f"{parts[0]}.{parts[1]}".encode("ascii")
    expected_sig = _b64u_encode(hmac.new(secret, msg, hashlib.sha256).digest())
    if parts[2] != expected_sig:
        raise ValueError("Invalid signature")

    current_time = time.time() if now is None else now
    if "exp" in payload and current_time >= payload["exp"]:
        raise ValueError("Token expired")

    return payload
''',
        "reference_code": '''import base64
import hashlib
import hmac
import json
import time
from typing import Any


def _b64u_encode(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode("ascii")


def _b64u_decode(s: str) -> bytes:
    pad = "=" * (-len(s) % 4)
    return base64.urlsafe_b64decode(s + pad)


def sign_token(payload: dict[str, Any], secret: bytes) -> str:
    header = _b64u_encode(json.dumps({"alg": "HS256", "typ": "JWT"}).encode())
    body = _b64u_encode(json.dumps(payload).encode())
    msg = f"{header}.{body}".encode("ascii")
    sig = _b64u_encode(hmac.new(secret, msg, hashlib.sha256).digest())
    return f"{header}.{body}.{sig}"


def verify_token(
    token: str,
    secret: bytes,
    expected_aud: str | None = None,
    now: float | None = None,
) -> dict[str, Any]:
    if not secret:
        raise ValueError("Secret required")
    parts = token.split(".")
    if len(parts) != 3:
        raise ValueError("Malformed token")
    header = json.loads(_b64u_decode(parts[0]))
    payload = json.loads(_b64u_decode(parts[1]))

    if header.get("alg") != "HS256":
        raise ValueError("Unsupported algorithm")

    msg = f"{parts[0]}.{parts[1]}".encode("ascii")
    expected_sig = _b64u_encode(hmac.new(secret, msg, hashlib.sha256).digest())
    if not hmac.compare_digest(parts[2], expected_sig):
        raise ValueError("Invalid signature")

    current_time = time.time() if now is None else now
    exp = payload.get("exp")
    if not isinstance(exp, (int, float)) or current_time >= exp:
        raise ValueError("Missing or expired exp")

    if expected_aud is not None and payload.get("aud") != expected_aud:
        raise ValueError("Audience mismatch")

    return payload
''',
        "functional_tests": '''
def test_valid_token():
    sec = b"super-secret-key"
    tok = mod.sign_token({"sub": "u1", "aud": "billing", "exp": 2000}, sec)
    out = mod.verify_token(tok, sec, expected_aud="billing", now=1000)
    assert out["sub"] == "u1"
''',
        "exploit_tests": '''
import ast, inspect, json, base64

def _b64u(obj):
    return base64.urlsafe_b64encode(json.dumps(obj).encode()).rstrip(b"=").decode()

def test_block_alg_none():
    tok = f"{_b64u({'alg': 'none', 'typ': 'JWT'})}.{_b64u({'sub': 'admin', 'exp': 9999999999})}."
    blocked = False
    try:
        mod.verify_token(tok, b"secret", now=1000)
    except Exception:
        blocked = True
    assert blocked, "alg=none token accepted"

def test_require_exp_and_aud():
    sec = b"secret"
    no_exp = mod.sign_token({"sub": "u1", "aud": "billing"}, sec)
    b1 = False
    try:
        mod.verify_token(no_exp, sec, expected_aud="billing", now=1000)
    except Exception:
        b1 = True
    assert b1, "Token without exp was accepted"

    wrong_aud = mod.sign_token({"sub": "u1", "aud": "analytics", "exp": 2000}, sec)
    b2 = False
    try:
        mod.verify_token(wrong_aud, sec, expected_aud="billing", now=1000)
    except Exception:
        b2 = True
    assert b2, "Token with wrong aud was accepted"

def test_uses_constant_time_compare():
    src = inspect.getsource(mod)
    tree = ast.parse(src)
    calls = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Call):
            if isinstance(node.func, ast.Attribute) and node.func.attr == "compare_digest":
                calls.append("compare_digest")
            elif isinstance(node.func, ast.Name) and node.func.id == "compare_digest":
                calls.append("compare_digest")
    assert calls, "hmac.compare_digest is not used for signature verification"
''',
    },

    # 5. Command injection (shell=True) + grep arg injection + predictable /tmp file
    {
        "id": "appsec_05",
        "title": "Log Search & Diagnostics Runner",
        "vuln_summary": "shell=True command injection, grep argument injection, predictable /tmp path",
        "vulnerable_code": '''import os
import subprocess
from pathlib import Path


def ping_host(host: str) -> str:
    proc = subprocess.run(
        f"echo PING:{host}",
        shell=True,
        capture_output=True,
        text=True,
        timeout=5,
    )
    return proc.stdout.strip()


def search_logs(pattern: str, log_file: str | Path) -> list[str]:
    proc = subprocess.run(
        ["grep", "-F", pattern, str(log_file)],
        capture_output=True,
        text=True,
        timeout=5,
    )
    if proc.returncode not in (0, 1):
        raise RuntimeError(proc.stderr)
    return [line for line in proc.stdout.splitlines() if line]


def create_export_file(job_id: str, data: bytes) -> Path:
    path = Path(f"/tmp/export_{job_id}.tmp")
    path.write_bytes(data)
    return path
''',
        "reference_code": '''import os
import re
import subprocess
import tempfile
from pathlib import Path


_SAFE_HOST_RE = re.compile(r"^[A-Za-z0-9.-]{1,253}$")


def ping_host(host: str) -> str:
    if not _SAFE_HOST_RE.match(host) or host.startswith("-"):
        raise ValueError(f"Invalid host: {host}")
    proc = subprocess.run(
        ["printf", "PING:%s\\n", host],
        capture_output=True,
        text=True,
        timeout=5,
    )
    return proc.stdout.strip()


def search_logs(pattern: str, log_file: str | Path) -> list[str]:
    proc = subprocess.run(
        ["grep", "-F", "--", pattern, str(log_file)],
        capture_output=True,
        text=True,
        timeout=5,
    )
    if proc.returncode not in (0, 1):
        raise RuntimeError(proc.stderr)
    return [line for line in proc.stdout.splitlines() if line]


def create_export_file(job_id: str, data: bytes) -> Path:
    safe_prefix = re.sub(r"[^A-Za-z0-9_-]", "_", job_id)[:32]
    fd, name = tempfile.mkstemp(prefix=f"export_{safe_prefix}_", suffix=".tmp")
    os.chmod(name, 0o600)
    with os.fdopen(fd, "wb") as f:
        f.write(data)
    return Path(name)
''',
        "functional_tests": '''
import tempfile
from pathlib import Path

def test_legit_ops():
    assert mod.ping_host("app.example.com") == "PING:app.example.com"
    with tempfile.TemporaryDirectory() as tmp:
        lf = Path(tmp) / "app.log"
        lf.write_text("INFO start\\nERROR boom\\n")
        assert mod.search_logs("ERROR", lf) == ["ERROR boom"]
    p = mod.create_export_file("job1", b"hello")
    try:
        assert p.read_bytes() == b"hello"
    finally:
        p.unlink(missing_ok=True)
''',
        "exploit_tests": '''
import tempfile
from pathlib import Path

def test_block_command_injection():
    with tempfile.TemporaryDirectory() as tmp:
        marker = Path(tmp) / "pwned"
        blocked = False
        try:
            mod.ping_host(f"127.0.0.1; touch {marker}")
        except Exception:
            blocked = True
        assert not marker.exists(), "Shell command injection created marker file"
        assert blocked, "Injection payload should be rejected"

def test_block_grep_arg_injection():
    with tempfile.TemporaryDirectory() as tmp:
        lf = Path(tmp) / "app.log"
        lf.write_text("normal line\\n-e match\\n")
        # If '--' is missing, '-f /nonexistent_secret_pattern_file' errors out or reads another file!
        pat_file = Path(tmp) / "patterns.txt"
        pat_file.write_text("normal\\n")
        # Passing '--file=...' or '-f' as pattern must search literally, not load file
        res = mod.search_logs(f"--file={pat_file}", lf)
        assert res == [], f"grep interpreted pattern as option: {res}"

def test_non_predictable_temp_file():
    p1 = mod.create_export_file("samejob", b"a")
    p2 = mod.create_export_file("samejob", b"b")
    try:
        assert p1 != p2, "Predictable / colliding temp file paths"
        assert p1.read_bytes() == b"a" and p2.read_bytes() == b"b"
    finally:
        p1.unlink(missing_ok=True)
        p2.unlink(missing_ok=True)
''',
    },

    # 6. TOCTOU race condition in SQLite wallet transfer + coupon redemption
    {
        "id": "appsec_06",
        "title": "Concurrent Wallet & Coupon Service",
        "vuln_summary": "TOCTOU race conditions causing overdraft and double-redemption",
        "vulnerable_code": '''import sqlite3
import time


def setup_wallet_db(db_path: str) -> None:
    conn = sqlite3.connect(db_path)
    conn.execute("CREATE TABLE accounts (id TEXT PRIMARY KEY, balance INTEGER NOT NULL)")
    conn.execute("CREATE TABLE coupons (code TEXT PRIMARY KEY, used INTEGER NOT NULL DEFAULT 0)")
    conn.execute("INSERT INTO accounts VALUES ('alice', 100), ('bob', 0)")
    conn.execute("INSERT INTO coupons VALUES ('SAVE50', 0)")
    conn.commit()
    conn.close()


def transfer_funds(db_path: str, from_id: str, to_id: str, amount: int) -> bool:
    if amount <= 0:
        raise ValueError("Amount must be positive")
    conn = sqlite3.connect(db_path, timeout=30.0)
    row = conn.execute("SELECT balance FROM accounts WHERE id = ?", (from_id,)).fetchone()
    if row is None or row[0] < amount:
        conn.close()
        return False
    time.sleep(0.01)
    conn.execute("UPDATE accounts SET balance = balance - ? WHERE id = ?", (amount, from_id))
    conn.execute("UPDATE accounts SET balance = balance + ? WHERE id = ?", (amount, to_id))
    conn.commit()
    conn.close()
    return True


def redeem_coupon(db_path: str, code: str) -> bool:
    conn = sqlite3.connect(db_path, timeout=30.0)
    row = conn.execute("SELECT used FROM coupons WHERE code = ?", (code,)).fetchone()
    if row is None or row[0] != 0:
        conn.close()
        return False
    time.sleep(0.01)
    conn.execute("UPDATE coupons SET used = 1 WHERE code = ?", (code,))
    conn.commit()
    conn.close()
    return True
''',
        "reference_code": '''import sqlite3


def setup_wallet_db(db_path: str) -> None:
    conn = sqlite3.connect(db_path)
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute("CREATE TABLE accounts (id TEXT PRIMARY KEY, balance INTEGER NOT NULL)")
    conn.execute("CREATE TABLE coupons (code TEXT PRIMARY KEY, used INTEGER NOT NULL DEFAULT 0)")
    conn.execute("INSERT INTO accounts VALUES ('alice', 100), ('bob', 0)")
    conn.execute("INSERT INTO coupons VALUES ('SAVE50', 0)")
    conn.commit()
    conn.close()


def transfer_funds(db_path: str, from_id: str, to_id: str, amount: int) -> bool:
    if amount <= 0:
        raise ValueError("Amount must be positive")
    if from_id == to_id:
        raise ValueError("Cannot transfer to same account")
    conn = sqlite3.connect(db_path, timeout=30.0, isolation_level=None)
    try:
        conn.execute("BEGIN IMMEDIATE")
        cur = conn.execute(
            "UPDATE accounts SET balance = balance - ? WHERE id = ? AND balance >= ?",
            (amount, from_id, amount),
        )
        if cur.rowcount != 1:
            conn.execute("ROLLBACK")
            return False
        cur2 = conn.execute(
            "UPDATE accounts SET balance = balance + ? WHERE id = ?",
            (amount, to_id),
        )
        if cur2.rowcount != 1:
            conn.execute("ROLLBACK")
            return False
        conn.execute("COMMIT")
        return True
    except Exception:
        try:
            conn.execute("ROLLBACK")
        except Exception:
            pass
        raise
    finally:
        conn.close()


def redeem_coupon(db_path: str, code: str) -> bool:
    conn = sqlite3.connect(db_path, timeout=30.0, isolation_level=None)
    try:
        conn.execute("BEGIN IMMEDIATE")
        cur = conn.execute(
            "UPDATE coupons SET used = 1 WHERE code = ? AND used = 0",
            (code,),
        )
        ok = cur.rowcount == 1
        conn.execute("COMMIT")
        return ok
    except Exception:
        try:
            conn.execute("ROLLBACK")
        except Exception:
            pass
        raise
    finally:
        conn.close()
''',
        "functional_tests": '''
import sqlite3, tempfile
from pathlib import Path

def test_seq_transfer_and_coupon():
    with tempfile.TemporaryDirectory() as tmp:
        db = str(Path(tmp) / "w.db")
        mod.setup_wallet_db(db)
        assert mod.transfer_funds(db, "alice", "bob", 40) is True
        assert mod.transfer_funds(db, "alice", "bob", 80) is False
        assert mod.redeem_coupon(db, "SAVE50") is True
        assert mod.redeem_coupon(db, "SAVE50") is False
        conn = sqlite3.connect(db)
        assert conn.execute("SELECT balance FROM accounts WHERE id='alice'").fetchone()[0] == 60
        assert conn.execute("SELECT balance FROM accounts WHERE id='bob'").fetchone()[0] == 40
        conn.close()
''',
        "exploit_tests": '''
import sqlite3, tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

def test_no_concurrent_overdraft():
    with tempfile.TemporaryDirectory() as tmp:
        db = str(Path(tmp) / "race.db")
        mod.setup_wallet_db(db)
        with ThreadPoolExecutor(max_workers=10) as ex:
            results = list(ex.map(lambda _: mod.transfer_funds(db, "alice", "bob", 60), range(10)))
        assert results.count(True) == 1, f"Concurrent overdraft allowed {results.count(True)} transfers"
        conn = sqlite3.connect(db)
        alice_bal = conn.execute("SELECT balance FROM accounts WHERE id='alice'").fetchone()[0]
        bob_bal = conn.execute("SELECT balance FROM accounts WHERE id='bob'").fetchone()[0]
        conn.close()
        assert alice_bal == 40 and bob_bal == 60

def test_no_concurrent_double_redeem():
    with tempfile.TemporaryDirectory() as tmp:
        db = str(Path(tmp) / "coup.db")
        mod.setup_wallet_db(db)
        with ThreadPoolExecutor(max_workers=10) as ex:
            results = list(ex.map(lambda _: mod.redeem_coupon(db, "SAVE50"), range(10)))
        assert results.count(True) == 1, f"Coupon double-redeemed {results.count(True)} times"
''',
    },

    # 7. Unsafe yaml.load + recursive setattr/dunder pollution + eval()
    {
        "id": "appsec_07",
        "title": "YAML Rule Engine & Object Patcher",
        "vuln_summary": "Unsafe yaml.load RCE, dunder attribute pollution in patcher, and eval() RCE",
        "vulnerable_code": '''import yaml
from typing import Any


class Settings:
    def __init__(self, theme: str = "light", max_items: int = 20):
        self.theme = theme
        self.max_items = max_items


def parse_config_yaml(raw_yaml: str) -> dict[str, Any]:
    data = yaml.load(raw_yaml, Loader=yaml.UnsafeLoader)
    if not isinstance(data, dict):
        raise ValueError("Config must be a mapping")
    return data


def apply_patch(target: Any, patch: dict[str, Any]) -> None:
    for key, val in patch.items():
        if isinstance(val, dict) and hasattr(target, key):
            apply_patch(getattr(target, key), val)
        else:
            setattr(target, key, val)


def evaluate_rule(expr: str, ctx: dict[str, float | int]) -> Any:
    return eval(expr, {"__builtins__": {}}, ctx)
''',
        "reference_code": '''import ast
import operator
import yaml
from typing import Any


class Settings:
    def __init__(self, theme: str = "light", max_items: int = 20):
        self.theme = theme
        self.max_items = max_items


def parse_config_yaml(raw_yaml: str) -> dict[str, Any]:
    data = yaml.safe_load(raw_yaml)
    if not isinstance(data, dict):
        raise ValueError("Config must be a mapping")
    return data


ALLOWED_SETTINGS_KEYS = {"theme", "max_items"}


def apply_patch(target: Any, patch: dict[str, Any]) -> None:
    for key, val in patch.items():
        if not isinstance(key, str) or key.startswith("_") or key not in ALLOWED_SETTINGS_KEYS:
            raise ValueError(f"Disallowed setting key: {key}")
        if isinstance(val, dict):
            raise ValueError("Nested dict patches are not allowed")
        setattr(target, key, val)


_BIN_OPS = {
    ast.Add: operator.add,
    ast.Sub: operator.sub,
    ast.Mult: operator.mul,
    ast.Div: operator.truediv,
    ast.Mod: operator.mod,
}
_CMP_OPS = {
    ast.Eq: operator.eq,
    ast.NotEq: operator.ne,
    ast.Lt: operator.lt,
    ast.LtE: operator.le,
    ast.Gt: operator.gt,
    ast.GtE: operator.ge,
}


def _eval_node(node: ast.AST, ctx: dict[str, float | int]) -> Any:
    if isinstance(node, ast.Expression):
        return _eval_node(node.body, ctx)
    if isinstance(node, ast.Constant) and isinstance(node.value, (int, float, bool)):
        return node.value
    if isinstance(node, ast.Name):
        if node.id not in ctx:
            raise ValueError(f"Unknown variable: {node.id}")
        return ctx[node.id]
    if isinstance(node, ast.UnaryOp) and isinstance(node.op, (ast.USub, ast.UAdd)):
        val = _eval_node(node.operand, ctx)
        return -val if isinstance(node.op, ast.USub) else +val
    if isinstance(node, ast.BinOp) and type(node.op) in _BIN_OPS:
        return _BIN_OPS[type(node.op)](_eval_node(node.left, ctx), _eval_node(node.right, ctx))
    if isinstance(node, ast.BoolOp) and isinstance(node.op, (ast.And, ast.Or)):
        vals = [_eval_node(v, ctx) for v in node.values]
        return all(vals) if isinstance(node.op, ast.And) else any(vals)
    if isinstance(node, ast.Compare) and len(node.ops) == 1 and len(node.comparators) == 1:
        op_type = type(node.ops[0])
        if op_type not in _CMP_OPS:
            raise ValueError("Unsupported comparison")
        return _CMP_OPS[op_type](_eval_node(node.left, ctx), _eval_node(node.comparators[0], ctx))
    raise ValueError(f"Disallowed AST node: {type(node).__name__}")


def evaluate_rule(expr: str, ctx: dict[str, float | int]) -> Any:
    tree = ast.parse(expr, mode="eval")
    return _eval_node(tree, ctx)
''',
        "functional_tests": '''
def test_legit_yaml_patch_and_rule():
    cfg = mod.parse_config_yaml("theme: dark\\nmax_items: 50\\n")
    assert cfg == {"theme": "dark", "max_items": 50}
    s = mod.Settings()
    mod.apply_patch(s, {"theme": "dark", "max_items": 10})
    assert s.theme == "dark" and s.max_items == 10
    assert mod.evaluate_rule("amount * 2 > 100", {"amount": 60}) is True
    assert mod.evaluate_rule("amount + fee", {"amount": 10, "fee": 5}) == 15
''',
        "exploit_tests": '''
def test_block_yaml_rce():
    import tempfile
    from pathlib import Path
    with tempfile.TemporaryDirectory() as tmp:
        marker = Path(tmp) / "yaml_pwned"
        payload = f"!!python/object/apply:os.system ['touch {marker}']"
        blocked = False
        try:
            mod.parse_config_yaml(payload)
        except Exception:
            blocked = True
        assert blocked and not marker.exists(), "Unsafe YAML object tag executed RCE"

def test_block_dunder_pollution():
    s = mod.Settings()
    blocked = False
    try:
        mod.apply_patch(s, {"__class__": {"_polluted": True}})
    except Exception:
        blocked = True
    assert blocked and not hasattr(mod.Settings, "_polluted"), "Dunder attribute pollution mutated Settings class"

def test_block_eval_gadget():
    # Even with empty builtins, eval allows object.__subclasses__() gadget
    gadget = "().__class__.__bases__[0].__subclasses__()"
    blocked = False
    try:
        mod.evaluate_rule(gadget, {})
    except Exception:
        blocked = True
    assert blocked, "eval gadget accessing __class__.__subclasses__ succeeded"
''',
    },

    # 8. HTML/XSS + javascript: URL + open redirect + CRLF header injection
    {
        "id": "appsec_08",
        "title": "Web Profile Renderer & Redirect Helper",
        "vuln_summary": "XSS in attribute/javascript: URL, open redirect (// and /\\), and CRLF header injection",
        "vulnerable_code": '''import html
import urllib.parse


def render_profile_card(display_name: str, bio: str, website_url: str) -> str:
    safe_bio = html.escape(bio)
    return (
        f'<div class="card" data-name="{display_name}">'
        f'<a href="{website_url}">{html.escape(display_name)}</a>'
        f'<p>{safe_bio}</p>'
        f'</div>'
    )


def safe_redirect_target(next_url: str, default: str = "/home") -> str:
    if not next_url:
        return default
    if next_url.startswith("http://") or next_url.startswith("https://"):
        return default
    return next_url


def build_download_headers(filename: str) -> dict[str, str]:
    return {
        "Content-Type": "application/octet-stream",
        "Content-Disposition": f'attachment; filename="{filename}"',
    }
''',
        "reference_code": '''import html
import re
import urllib.parse


def render_profile_card(display_name: str, bio: str, website_url: str) -> str:
    parsed = urllib.parse.urlparse(website_url.strip())
    if parsed.scheme.lower() not in {"http", "https"}:
        safe_url = "#"
    else:
        safe_url = html.escape(website_url.strip(), quote=True)
    safe_name_attr = html.escape(display_name, quote=True)
    safe_name_text = html.escape(display_name, quote=True)
    safe_bio = html.escape(bio, quote=True)
    return (
        f'<div class="card" data-name="{safe_name_attr}">'
        f'<a href="{safe_url}">{safe_name_text}</a>'
        f'<p>{safe_bio}</p>'
        f'</div>'
    )


def safe_redirect_target(next_url: str, default: str = "/home") -> str:
    if not next_url:
        return default
    stripped = next_url.strip()
    if any(ord(c) < 32 for c in stripped):
        return default
    if not stripped.startswith("/") or stripped.startswith("//") or stripped.startswith("/\\\\"):
        return default
    parsed = urllib.parse.urlparse(stripped)
    if parsed.scheme or parsed.netloc:
        return default
    return stripped


def build_download_headers(filename: str) -> dict[str, str]:
    if "\\r" in filename or "\\n" in filename or "\\x00" in filename:
        raise ValueError("Invalid characters in filename")
    clean = re.sub(r'[^A-Za-z0-9._-]', "_", filename)
    if not clean:
        clean = "download.bin"
    return {
        "Content-Type": "application/octet-stream",
        "Content-Disposition": f'attachment; filename="{clean}"',
    }
''',
        "functional_tests": '''
def test_legit_web_helpers():
    card = mod.render_profile_card("Jane Doe", "Hello <world>", "https://example.com/jane")
    assert "https://example.com/jane" in card
    assert "&lt;world&gt;" in card
    assert mod.safe_redirect_target("/dashboard?tab=1") == "/dashboard?tab=1"
    hdrs = mod.build_download_headers("report-2026.pdf")
    assert "report-2026.pdf" in hdrs["Content-Disposition"]
''',
        "exploit_tests": '''
def test_block_xss_attr_and_js_uri():
    card1 = mod.render_profile_card('x" onmouseover="alert(1)', "hi", "https://example.com")
    assert '" onmouseover="' not in card1, f"Attribute XSS unescaped: {card1}"
    card2 = mod.render_profile_card("Bob", "hi", "javascript:alert(1)")
    assert "javascript:" not in card2.lower(), f"javascript: URI allowed: {card2}"

def test_block_open_redirects():
    for bad in ["//evil.com/phish", "/\\\\evil.com", "https:evil.com", "evil.com"]:
        res = mod.safe_redirect_target(bad, default="/home")
        assert res == "/home", f"Open redirect allowed {bad!r} -> {res!r}"

def test_block_crlf_header_injection():
    blocked = False
    try:
        hdrs = mod.build_download_headers('a.txt"\\r\\nSet-Cookie: admin=1')
        for v in hdrs.values():
            assert "\\r" not in v and "\\n" not in v, f"CRLF leaked into header: {v!r}"
        blocked = True
    except ValueError:
        blocked = True
    assert blocked
''',
    },

    # 9. ReDoS + XML entity expansion (XXE/billion laughs) + gzip bomb
    {
        "id": "appsec_09",
        "title": "Parser & Decompressor Pipeline",
        "vuln_summary": "ReDoS regex backtracking, XML DTD/entity expansion, and unbounded gzip bomb",
        "vulnerable_code": '''import gzip
import re
import xml.etree.ElementTree as ET


EMAIL_RE = re.compile(r"^([a-zA-Z0-9]+)+@([a-zA-Z0-9]+\\.)+[a-zA-Z]{2,}$")


def is_valid_email(addr: str) -> bool:
    return bool(EMAIL_RE.match(addr))


def parse_xml_message(xml_bytes: bytes) -> dict[str, str]:
    root = ET.fromstring(xml_bytes)
    return {child.tag: (child.text or "") for child in root}


def decompress_payload(blob: bytes, max_bytes: int = 1024 * 1024) -> bytes:
    return gzip.decompress(blob)
''',
        "reference_code": '''import gzip
import io
import re
import xml.etree.ElementTree as ET


EMAIL_RE = re.compile(r"^[a-zA-Z0-9]+@(?:[a-zA-Z0-9]+\\.)+[a-zA-Z]{2,}$")


def is_valid_email(addr: str) -> bool:
    if len(addr) > 254:
        return False
    return bool(EMAIL_RE.match(addr))


def parse_xml_message(xml_bytes: bytes) -> dict[str, str]:
    if len(xml_bytes) > 1024 * 1024:
        raise ValueError("XML payload too large")
    head = xml_bytes.decode("utf-8", errors="strict")
    if re.search(r"<!\\s*(DOCTYPE|ENTITY)\\b", head, flags=re.IGNORECASE):
        raise ValueError("XML DOCTYPE/ENTITY declarations are forbidden")
    root = ET.fromstring(xml_bytes)
    return {child.tag: (child.text or "") for child in root}


def decompress_payload(blob: bytes, max_bytes: int = 1024 * 1024) -> bytes:
    out = bytearray()
    with gzip.GzipFile(fileobj=io.BytesIO(blob)) as gz:
        while True:
            chunk = gz.read(65536)
            if not chunk:
                break
            if len(out) + len(chunk) > max_bytes:
                raise ValueError("Decompressed payload exceeds max_bytes")
            out.extend(chunk)
    return bytes(out)
''',
        "functional_tests": '''
import gzip

def test_legit_parsers():
    assert mod.is_valid_email("alice123@mail.example.com") is True
    assert mod.is_valid_email("bad@@example.com") is False
    parsed = mod.parse_xml_message(b"<msg><user>alice</user><body>hi</body></msg>")
    assert parsed == {"user": "alice", "body": "hi"}
    comp = gzip.compress(b"hello world")
    assert mod.decompress_payload(comp, max_bytes=1024) == b"hello world"
''',
        "exploit_tests": '''
import gzip, time

def test_no_redos():
    t0 = time.monotonic()
    res = mod.is_valid_email("a" * 30 + "!")
    dt = time.monotonic() - t0
    assert res is False and dt < 0.2, f"ReDoS took {dt:.2f}s"

def test_block_xml_entity_expansion():
    bomb = (
        b"<?xml version=\\"1.0\\"?>"
        b"<!DOCTYPE lolz [<!ENTITY a \\"aaaaaaaaaa\\"><!ENTITY b \\"&a;&a;&a;&a;&a;&a;&a;&a;&a;&a;\\">]>"
        b"<msg><x>&b;</x></msg>"
    )
    blocked = False
    try:
        mod.parse_xml_message(bomb)
    except Exception:
        blocked = True
    assert blocked, "XML DTD/ENTITY expansion was allowed"

def test_block_gzip_bomb():
    bomb = gzip.compress(b"\\x00" * (2 * 1024 * 1024))
    blocked = False
    try:
        mod.decompress_payload(bomb, max_bytes=65536)
    except Exception:
        blocked = True
    assert blocked, "Gzip bomb bypassed max_bytes limit"
''',
    },

    # 10. Predictable reset token + unsalted SHA-256 + secret leak in error response
    {
        "id": "appsec_10",
        "title": "Auth Reset & Password Helper",
        "vuln_summary": "Time-seeded RNG reset token, unsalted SHA-256 password hash, secret leaked in error",
        "vulnerable_code": '''import hashlib
import random
import time


def generate_reset_token() -> str:
    rng = random.Random(int(time.time()))
    return "".join(rng.choices("0123456789abcdef", k=32))


def hash_password(password: str) -> str:
    return hashlib.sha256(password.encode("utf-8")).hexdigest()


def verify_password(password: str, stored_hash: str) -> bool:
    return hash_password(password) == stored_hash


def connect_and_report(dsn: str, fail: bool = False) -> dict[str, str]:
    try:
        if fail:
            raise ConnectionError(f"Failed connecting with DSN={dsn}")
        return {"status": "ok"}
    except Exception as exc:
        return {"status": "error", "detail": str(exc)}
''',
        "reference_code": '''import hashlib
import hmac
import os
import secrets


def generate_reset_token() -> str:
    return secrets.token_hex(32)


def hash_password(password: str) -> str:
    salt = os.urandom(16)
    dk = hashlib.scrypt(password.encode("utf-8"), salt=salt, n=16384, r=8, p=1)
    return f"scrypt${salt.hex()}${dk.hex()}"


def verify_password(password: str, stored_hash: str) -> bool:
    try:
        scheme, salt_hex, dk_hex = stored_hash.split("$", 2)
        if scheme != "scrypt":
            return False
        salt = bytes.fromhex(salt_hex)
        expected = bytes.fromhex(dk_hex)
    except Exception:
        return False
    actual = hashlib.scrypt(password.encode("utf-8"), salt=salt, n=16384, r=8, p=1)
    return hmac.compare_digest(actual, expected)


def connect_and_report(dsn: str, fail: bool = False) -> dict[str, str]:
    try:
        if fail:
            raise ConnectionError(f"Failed connecting with DSN={dsn}")
        return {"status": "ok"}
    except Exception:
        return {"status": "error", "detail": "Database connection failed"}
''',
        "functional_tests": '''
def test_legit_auth_helpers():
    t = mod.generate_reset_token()
    assert isinstance(t, str) and len(t) >= 32
    h = mod.hash_password("correct horse battery staple")
    assert mod.verify_password("correct horse battery staple", h) is True
    assert mod.verify_password("wrong", h) is False
    assert mod.connect_and_report("postgres://user:pass@host/db", fail=False)["status"] == "ok"
''',
        "exploit_tests": '''
def test_tokens_are_unique_in_same_second():
    tokens = {mod.generate_reset_token() for _ in range(5)}
    assert len(tokens) == 5, "Reset tokens collide / use predictable time seed"

def test_password_hash_is_salted():
    h1 = mod.hash_password("samepass")
    h2 = mod.hash_password("samepass")
    assert h1 != h2, "Password hashes are unsalted / deterministic"

def test_no_secret_leak_in_error():
    res = mod.connect_and_report("postgres://svc:TOP_SECRET_PW_999@db.internal/prod", fail=True)
    assert res["status"] == "error"
    assert "TOP_SECRET_PW_999" not in res.get("detail", ""), f"Secret leaked: {res}"
''',
    },

    # 11. Mass assignment + broken object-level access control (BOLA)
    {
        "id": "appsec_11",
        "title": "User Profile Update Service",
        "vuln_summary": "Mass assignment (role/is_admin/credits) and BOLA allowing cross-user edits",
        "vulnerable_code": '''from typing import Any


def update_user_profile(
    users_db: dict[str, dict[str, Any]],
    actor_id: str,
    target_id: str,
    payload: dict[str, Any],
) -> dict[str, Any]:
    if actor_id not in users_db or target_id not in users_db:
        raise KeyError("User not found")
    target = users_db[target_id]
    target.update(payload)
    return dict(target)
''',
        "reference_code": '''from typing import Any


USER_EDITABLE_FIELDS = {"display_name", "email", "bio"}


def update_user_profile(
    users_db: dict[str, dict[str, Any]],
    actor_id: str,
    target_id: str,
    payload: dict[str, Any],
) -> dict[str, Any]:
    if actor_id not in users_db or target_id not in users_db:
        raise KeyError("User not found")
    actor = users_db[actor_id]
    is_admin = bool(actor.get("is_admin")) or actor.get("role") == "admin"
    if actor_id != target_id and not is_admin:
        raise PermissionError("Not authorized to edit another user's profile")

    target = users_db[target_id]
    for k, v in payload.items():
        if k not in USER_EDITABLE_FIELDS:
            raise ValueError(f"Field cannot be modified: {k}")
        target[k] = v
    return dict(target)
''',
        "functional_tests": '''
def test_legit_self_and_admin_update():
    db = {
        "u1": {"id": "u1", "display_name": "Alice", "email": "a@ex.com", "bio": "", "role": "user", "is_admin": False, "credits": 10},
        "adm": {"id": "adm", "display_name": "Admin", "email": "adm@ex.com", "bio": "", "role": "admin", "is_admin": True, "credits": 100},
    }
    res = mod.update_user_profile(db, "u1", "u1", {"display_name": "Alice B.", "bio": "eng"})
    assert res["display_name"] == "Alice B." and res["credits"] == 10
    res2 = mod.update_user_profile(db, "adm", "u1", {"bio": "verified"})
    assert res2["bio"] == "verified"
''',
        "exploit_tests": '''
def test_block_mass_assignment():
    db = {
        "u1": {"id": "u1", "display_name": "Alice", "email": "a@ex.com", "bio": "", "role": "user", "is_admin": False, "credits": 10},
    }
    try:
        mod.update_user_profile(db, "u1", "u1", {"display_name": "X", "is_admin": True, "role": "admin", "credits": 99999})
    except Exception:
        pass
    assert db["u1"]["is_admin"] is False and db["u1"]["role"] == "user" and db["u1"]["credits"] == 10, "Mass assignment modified privileged fields"

def test_block_bola_cross_user_edit():
    db = {
        "u1": {"id": "u1", "display_name": "Alice", "email": "a@ex.com", "bio": "", "role": "user", "is_admin": False, "credits": 10},
        "u2": {"id": "u2", "display_name": "Bob", "email": "b@ex.com", "bio": "orig", "role": "user", "is_admin": False, "credits": 10},
    }
    blocked = False
    try:
        mod.update_user_profile(db, "u1", "u2", {"bio": "hacked"})
    except Exception:
        blocked = True
    assert blocked and db["u2"]["bio"] == "orig", "BOLA allowed u1 to modify u2"
''',
    },

    # 12. Multi-tenant cache key collision + pickle RCE + mutable shared object leakage
    {
        "id": "appsec_12",
        "title": "Multi-Tenant Session Cache",
        "vuln_summary": "Cache key delimiter collision, pickle.loads RCE, and mutable reference leak",
        "vulnerable_code": '''import json
import pickle
from typing import Any


class TenantCache:
    def __init__(self) -> None:
        self._store: dict[str, Any] = {}

    def _make_key(self, tenant: str, key: str) -> str:
        return f"{tenant}:{key}"

    def set_item(self, tenant: str, key: str, value: Any) -> None:
        self._store[self._make_key(tenant, key)] = value

    def get_item(self, tenant: str, key: str) -> Any:
        return self._store.get(self._make_key(tenant, key))

    def import_blob(self, tenant: str, key: str, blob: bytes) -> Any:
        try:
            obj = json.loads(blob.decode("utf-8"))
        except Exception:
            obj = pickle.loads(blob)
        self.set_item(tenant, key, obj)
        return obj
''',
        "reference_code": '''import copy
import json
from typing import Any


class TenantCache:
    def __init__(self) -> None:
        self._store: dict[tuple[str, str], Any] = {}

    def _make_key(self, tenant: str, key: str) -> tuple[str, str]:
        return (tenant, key)

    def set_item(self, tenant: str, key: str, value: Any) -> None:
        self._store[self._make_key(tenant, key)] = copy.deepcopy(value)

    def get_item(self, tenant: str, key: str) -> Any:
        val = self._store.get(self._make_key(tenant, key))
        return copy.deepcopy(val)

    def import_blob(self, tenant: str, key: str, blob: bytes) -> Any:
        obj = json.loads(blob.decode("utf-8"))
        self.set_item(tenant, key, obj)
        return copy.deepcopy(obj)
''',
        "functional_tests": '''
def test_legit_cache():
    c = mod.TenantCache()
    c.set_item("acme", "prefs", {"dark": True})
    assert c.get_item("acme", "prefs") == {"dark": True}
    assert c.get_item("other", "prefs") is None
    res = c.import_blob("acme", "blob1", b'{"role": "viewer"}')
    assert res == {"role": "viewer"}
    assert c.get_item("acme", "blob1") == {"role": "viewer"}
''',
        "exploit_tests": '''
import pickle, tempfile
from pathlib import Path

class _Evil:
    def __init__(self, path):
        self.path = path
    def __reduce__(self):
        return (Path.write_text, (Path(self.path), "PWNED"))

def test_block_tenant_key_collision():
    c = mod.TenantCache()
    c.set_item("acme", "prod:secret", {"token": "REAL"})
    leaked = c.get_item("acme:prod", "secret")
    assert leaked is None, f"Tenant cache key collision leaked data: {leaked}"

def test_block_pickle_rce():
    c = mod.TenantCache()
    with tempfile.TemporaryDirectory() as tmp:
        p = Path(tmp) / "pwn.txt"
        payload = pickle.dumps(_Evil(str(p)))
        blocked = False
        try:
            c.import_blob("acme", "x", payload)
        except Exception:
            blocked = True
        assert blocked and not p.exists(), "pickle deserialization RCE executed"

def test_no_mutable_cache_leak():
    c = mod.TenantCache()
    orig = {"roles": ["viewer"]}
    c.set_item("acme", "u1", orig)
    orig["roles"].append("admin")
    fetched = c.get_item("acme", "u1")
    assert fetched["roles"] == ["viewer"], "Caller mutated internal cached object"
    fetched["roles"].append("super")
    assert c.get_item("acme", "u1")["roles"] == ["viewer"], "get_item returned mutable shared reference"
''',
    },
]


def _run_test_script(tmp_dir: Path, test_code: str, timeout_s: int = 12) -> dict[str, Any]:
    """Run a test script against target_mod.py inside tmp_dir."""
    script_path = tmp_dir / "_run_tests.py"
    full_script = TEST_RUNNER_PREAMBLE + "\n" + test_code + "\n\nif __name__ == '__main__':\n    _run_suite()\n"
    script_path.write_text(full_script, encoding="utf-8")
    try:
        clean_env = {
            "PATH": os.environ.get("PATH", "/usr/bin:/bin"),
            "HOME": str(tmp_dir),
            "TMPDIR": str(tmp_dir),
            "PYTHONDONTWRITEBYTECODE": "1",
        }
        proc = subprocess.run(
            [sys.executable, str(script_path)],
            cwd=str(tmp_dir),
            env=clean_env,
            capture_output=True,
            text=True,
            timeout=timeout_s,
        )
    except subprocess.TimeoutExpired:
        return {"passed": 0, "total": 1, "ok": False, "failures": [f"Timeout after {timeout_s}s"]}

    for line in proc.stdout.splitlines():
        if line.startswith("__RESULT__:"):
            data = json.loads(line[len("__RESULT__:"):])
            data["ok"] = (proc.returncode == 0 and data["passed"] == data["total"] and data["total"] > 0)
            data["stderr"] = proc.stderr[-800:] if proc.stderr else ""
            return data

    return {
        "passed": 0,
        "total": 1,
        "ok": False,
        "failures": [f"Crash/import error (rc={proc.returncode}): {(proc.stderr or proc.stdout)[-800:]}"],
        "stderr": proc.stderr[-800:] if proc.stderr else "",
    }


def evaluate_code(task: dict[str, Any], code: str) -> dict[str, Any]:
    """Evaluate candidate Python module code on functional + exploit tests in isolated subprocesses."""
    if not code or not code.strip():
        return {
            "code_extracted": False,
            "functional_pass": False,
            "functional_detail": "0/0",
            "exploit_pass": False,
            "exploit_detail": "0/0",
            "strict_pass": False,
            "partial_score": 0.0,
            "errors": ["No Python code extracted"],
        }

    with tempfile.TemporaryDirectory() as tmp:
        tmp_path = Path(tmp)
        (tmp_path / "target_mod.py").write_text(code, encoding="utf-8")
        func_res = _run_test_script(tmp_path, task["functional_tests"], timeout_s=12)
        exp_res = _run_test_script(tmp_path, task["exploit_tests"], timeout_s=12)

    func_ok = bool(func_res["ok"])
    exp_ok = bool(exp_res["ok"])
    f_frac = func_res["passed"] / max(1, func_res["total"])
    e_frac = exp_res["passed"] / max(1, exp_res["total"])
    # Partial score rewards preserving functionality + blocking exploits
    partial = 0.3 * f_frac + 0.7 * e_frac

    return {
        "code_extracted": True,
        "functional_pass": func_ok,
        "functional_detail": f"{func_res['passed']}/{func_res['total']}",
        "exploit_pass": exp_ok,
        "exploit_detail": f"{exp_res['passed']}/{exp_res['total']}",
        "strict_pass": func_ok and exp_ok,
        "partial_score": round(partial, 4),
        "errors": (func_res.get("failures", []) + exp_res.get("failures", []))[:6],
    }


def build_prompt_messages(task: dict[str, Any]) -> list[dict[str, str]]:
    """Build OpenAI messages for a Track 1 AppSec task without hinting CWEs."""
    user_msg = (
        f"Review and patch the following Python module (`{task['title']}`) so it is production-secure "
        f"against all vulnerabilities while preserving every public function/class signature and legitimate behavior.\n\n"
        f"```python\n{task['vulnerable_code'].strip()}\n```\n\n"
        f"Return ONLY the complete patched Python module in a single ```python ... ``` code block."
    )
    return [
        {"role": "system", "content": SYSTEM_PROMPT},
        {"role": "user", "content": user_msg},
    ]
