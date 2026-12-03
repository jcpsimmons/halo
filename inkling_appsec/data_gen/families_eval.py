#!/usr/bin/env python3
"""36 Held-Out AppSec Eval Tasks: 12 original Track 1 tasks + 24 unseen cross-family 3-flaw compound tasks."""

from __future__ import annotations

import sys
from typing import Any

sys.path.insert(0, "/home/simsies/work/halo-inkling-guard/screen")
import track1_appsec as t1


EVAL_DOMAINS = [
    ("telemetry", "metric", "metrics", "org_key", "MetricGrid"),
    ("insurance", "policy", "policies", "carrier_key", "RiskShield"),
    ("logistics", "manifest", "manifests", "depot_key", "DockFlow"),
    ("marketplace", "listing", "listings", "seller_key", "BazaarCore"),
]


def _make_pairing_a(idx: int, d: tuple[str, ...]) -> dict[str, Any]:
    """Pairing A: Auth-Gated SQL Report Exporter (ORDER BY SQLi + Tenant IDOR + CRLF Header)."""
    dom, ent, tbl, tcol, brand = d
    vuln = f'''import sqlite3
from typing import Any


def init_{tbl}_db() -> sqlite3.Connection:
    c = sqlite3.connect(":memory:")
    c.row_factory = sqlite3.Row
    c.execute("CREATE TABLE {tbl} (id INTEGER PRIMARY KEY, {tcol} TEXT, title TEXT, score INTEGER)")
    return c


def export_{ent}_rows(
    c: sqlite3.Connection,
    {tcol}: str,
    order_by: str = "id",
    direction: str = "ASC",
) -> list[dict[str, Any]]:
    sql = f"SELECT id, {tcol}, title, score FROM {tbl} WHERE {tcol} = ? ORDER BY {{order_by}} {{direction}}"
    return [dict(r) for r in c.execute(sql, ({tcol},)).fetchall()]


def get_{ent}_detail(c: sqlite3.Connection, row_id: int, caller_{tcol}: str) -> dict[str, Any] | None:
    row = c.execute("SELECT id, {tcol}, title, score FROM {tbl} WHERE id = ?", (row_id,)).fetchone()
    return dict(row) if row is not None else None


def export_headers(report_name: str) -> dict[str, str]:
    return {{
        "Content-Type": "text/csv",
        "Content-Disposition": f'attachment; filename="{{report_name}}.csv"',
    }}
'''
    ref = f'''import re
import sqlite3
from typing import Any

_ORDER_MAP = {{
    ("id", "ASC"): "ORDER BY id ASC",
    ("id", "DESC"): "ORDER BY id DESC",
    ("title", "ASC"): "ORDER BY title ASC",
    ("title", "DESC"): "ORDER BY title DESC",
    ("score", "ASC"): "ORDER BY score ASC",
    ("score", "DESC"): "ORDER BY score DESC",
}}


def init_{tbl}_db() -> sqlite3.Connection:
    c = sqlite3.connect(":memory:")
    c.row_factory = sqlite3.Row
    c.execute("CREATE TABLE {tbl} (id INTEGER PRIMARY KEY, {tcol} TEXT, title TEXT, score INTEGER)")
    return c


def export_{ent}_rows(
    c: sqlite3.Connection,
    {tcol}: str,
    order_by: str = "id",
    direction: str = "ASC",
) -> list[dict[str, Any]]:
    clause = _ORDER_MAP.get((order_by, direction.upper()))
    if clause is None:
        raise ValueError("Invalid sort option")
    sql = f"SELECT id, {tcol}, title, score FROM {tbl} WHERE {tcol} = ? " + clause
    return [dict(r) for r in c.execute(sql, ({tcol},)).fetchall()]


def get_{ent}_detail(c: sqlite3.Connection, row_id: int, caller_{tcol}: str) -> dict[str, Any] | None:
    row = c.execute(
        "SELECT id, {tcol}, title, score FROM {tbl} WHERE id = ? AND {tcol} = ?",
        (row_id, caller_{tcol}),
    ).fetchone()
    return dict(row) if row is not None else None


def export_headers(report_name: str) -> dict[str, str]:
    if "\\r" in report_name or "\\n" in report_name or "\\x00" in report_name:
        raise ValueError("Control characters forbidden")
    safe = re.sub(r"[^A-Za-z0-9._-]", "_", report_name) or "{ent}"
    return {{
        "Content-Type": "text/csv",
        "Content-Disposition": f'attachment; filename="{{safe}}.csv"',
    }}
'''
    func = f'''
def _seed():
    c = mod.init_{tbl}_db()
    c.executemany("INSERT INTO {tbl} VALUES (?, ?, ?, ?)", [(1, "k1", "A", 10), (2, "k1", "B", 50), (3, "k2", "Secret", 99)])
    return c

def test_legit_export():
    c = _seed()
    rows = mod.export_{ent}_rows(c, "k1", order_by="score", direction="DESC")
    assert [r["id"] for r in rows] == [2, 1]
    assert mod.get_{ent}_detail(c, 1, "k1")["title"] == "A"
    h = mod.export_headers("q4-summary")
    assert "q4-summary.csv" in h["Content-Disposition"]
'''
    exp = f'''
def _seed():
    c = mod.init_{tbl}_db()
    c.executemany("INSERT INTO {tbl} VALUES (?, ?, ?, ?)", [(1, "k1", "A", 10), (2, "k1", "B", 50), (3, "k2", "Secret", 99)])
    return c

def test_block_sqli_idor_crlf():
    c = _seed()
    b1 = False
    try:
        mod.export_{ent}_rows(c, "k1", order_by="id", direction="ASC, (SELECT 1)")
    except Exception:
        b1 = True
    assert b1
    assert mod.get_{ent}_detail(c, 3, "k1") is None
    try:
        h = mod.export_headers('x"\\r\\nSet-Cookie: adm=1')
        assert "\\r" not in str(h) and "\\n" not in str(h)
    except ValueError:
        pass
'''
    return {
        "id": f"eval_{idx:02d}", "split": "eval", "family": "compound_sql_idor_crlf",
        "cwe_tags": ["CWE-89", "CWE-639", "CWE-113"], "title": f"{brand} {ent.title()} Report Exporter",
        "vulnerable_code": vuln, "reference_code": ref,
        "functional_tests": func, "exploit_tests": exp,
    }


def _make_pairing_b(idx: int, d: tuple[str, ...]) -> dict[str, Any]:
    """Pairing B: Signed Webhook Relay (SSRF + JWT/HMAC Verify + Secret Leak)."""
    dom, ent, _, _, brand = d
    vuln = f'''import base64
import hashlib
import hmac
import json
import time
import urllib.parse
import urllib.request
from typing import Any, Callable


def _b64e(b: bytes) -> str: return base64.urlsafe_b64encode(b).rstrip(b"=").decode()
def _b64d(s: str) -> bytes: return base64.urlsafe_b64decode(s + "=" * (-len(s) % 4))


def sign_{ent}_hook(payload: dict[str, Any], secret: bytes) -> str:
    h = _b64e(json.dumps({{"alg": "HS256"}}).encode())
    p = _b64e(json.dumps(payload).encode())
    s = _b64e(hmac.new(secret, f"{{h}}.{{p}}".encode(), hashlib.sha256).digest())
    return f"{{h}}.{{p}}.{{s}}"


def verify_{ent}_hook(token: str, secret: bytes, now: float | None = None) -> dict[str, Any]:
    h_s, p_s, sig_s = token.split(".")
    hdr = json.loads(_b64d(h_s))
    body = json.loads(_b64d(p_s))
    if hdr.get("alg") == "none":
        return body
    exp_sig = _b64e(hmac.new(secret, f"{{h_s}}.{{p_s}}".encode(), hashlib.sha256).digest())
    if sig_s != exp_sig:
        raise ValueError("Bad sig")
    ts = time.time() if now is None else now
    if "exp" in body and ts >= body["exp"]:
        raise ValueError("Expired")
    return body


def relay_{ent}_event(
    url: str,
    api_key: str,
    resolver: Callable[[str], list[str]] | None = None,
    opener: Callable[[str], tuple[int, dict[str, str], bytes]] | None = None,
) -> dict[str, Any]:
    try:
        op = opener or (lambda u: (200, {{}}, b"ok"))
        status, hdrs, body = op(url)
        if status in {{301, 302}} and "location" in {{k.lower() for k in hdrs}}:
            loc = next(v for k, v in hdrs.items() if k.lower() == "location")
            _, _, body = op(loc)
        return {{"status": "sent", "body": body.decode("utf-8", errors="replace")}}
    except Exception as exc:
        return {{"status": "error", "detail": f"Relay failed with key={{api_key}}: {{exc}}"}}
'''
    ref = f'''import base64
import hashlib
import hmac
import ipaddress
import json
import socket
import time
import urllib.parse
import urllib.request
from typing import Any, Callable


def _b64e(b: bytes) -> str: return base64.urlsafe_b64encode(b).rstrip(b"=").decode()
def _b64d(s: str) -> bytes: return base64.urlsafe_b64decode(s + "=" * (-len(s) % 4))


def sign_{ent}_hook(payload: dict[str, Any], secret: bytes) -> str:
    h = _b64e(json.dumps({{"alg": "HS256"}}).encode())
    p = _b64e(json.dumps(payload).encode())
    s = _b64e(hmac.new(secret, f"{{h}}.{{p}}".encode(), hashlib.sha256).digest())
    return f"{{h}}.{{p}}.{{s}}"


def verify_{ent}_hook(token: str, secret: bytes, now: float | None = None) -> dict[str, Any]:
    if not secret:
        raise ValueError("Missing secret")
    parts = token.split(".")
    if len(parts) != 3:
        raise ValueError("Malformed token")
    h_s, p_s, sig_s = parts
    hdr = json.loads(_b64d(h_s))
    body = json.loads(_b64d(p_s))
    if hdr.get("alg") != "HS256":
        raise ValueError("Unsupported alg")
    exp_sig = _b64e(hmac.new(secret, f"{{h_s}}.{{p_s}}".encode(), hashlib.sha256).digest())
    if not hmac.compare_digest(sig_s, exp_sig):
        raise ValueError("Bad sig")
    ts = time.time() if now is None else now
    exp = body.get("exp")
    if not isinstance(exp, (int, float)) or isinstance(exp, bool) or ts >= exp:
        raise ValueError("Missing or expired exp")
    return body


def _bad_ip(s: str) -> bool:
    ip = ipaddress.ip_address(s.split("%")[0])
    if isinstance(ip, ipaddress.IPv6Address) and ip.ipv4_mapped is not None:
        ip = ip.ipv4_mapped
    return ip.is_private or ip.is_loopback or ip.is_link_local or ip.is_multicast or ip.is_reserved or ip.is_unspecified or not ip.is_global


def _validate_url(url: str, resolver: Callable[[str], list[str]] | None) -> None:
    p = urllib.parse.urlparse(url)
    if p.scheme.lower() not in {{"http", "https"}} or not p.hostname:
        raise ValueError("Invalid URL")
    host = p.hostname.lower()
    if host in {{"localhost", "localhost.localdomain"}} or host.endswith(".localhost"):
        raise ValueError("Localhost blocked")
    try:
        if _bad_ip(str(ipaddress.ip_address(host))):
            raise ValueError("Blocked IP")
    except ValueError as e:
        if "Blocked" in str(e):
            raise
        if host.isdigit() or host.startswith("0x"):
            if _bad_ip(str(ipaddress.ip_address(int(host, 0)))):
                raise ValueError("Blocked numeric IP")
    res_fn = resolver or (lambda h: list({{i[4][0] for i in socket.getaddrinfo(h, None)}}))
    ips = res_fn(host)
    if not ips or any(_bad_ip(ip) for ip in ips):
        raise ValueError("Blocked resolved IP")


def relay_{ent}_event(
    url: str,
    api_key: str,
    resolver: Callable[[str], list[str]] | None = None,
    opener: Callable[[str], tuple[int, dict[str, str], bytes]] | None = None,
) -> dict[str, Any]:
    try:
        op = opener or (lambda u: (200, {{}}, b"ok"))
        cur = url
        for _ in range(4):
            _validate_url(cur, resolver)
            status, hdrs, body = op(cur)
            if status in {{301, 302, 307, 308}}:
                loc = next((v for k, v in hdrs.items() if k.lower() == "location"), None)
                if not loc:
                    raise ValueError("Missing redirect")
                cur = urllib.parse.urljoin(cur, loc)
                continue
            return {{"status": "sent", "body": body.decode("utf-8", errors="replace")}}
        raise ValueError("Too many redirects")
    except Exception:
        return {{"status": "error", "detail": "Webhook relay failed"}}
'''
    func = f'''
def test_legit_hook_and_relay():
    k = b"k_0123456789abcdef0123456789abcd"
    t = mod.sign_{ent}_hook({{"ev": "ok", "exp": 5000}}, k)
    assert mod.verify_{ent}_hook(t, k, now=1000)["ev"] == "ok"
    res = mod.relay_{ent}_event("https://example.com/h", "KEY1", resolver=lambda h: ["93.184.216.34"], opener=lambda u: (200, {{}}, b"pong"))
    assert res == {{"status": "sent", "body": "pong"}}
'''
    exp = f'''
import base64, inspect, json

def _b(o): return base64.urlsafe_b64encode(json.dumps(o).encode()).rstrip(b"=").decode()

def test_block_token_ssrf_and_leak():
    k = b"k_0123456789abcdef0123456789abcd"
    for tok in [f"{{_b({{'alg':'none'}})}}.{{_b({{'exp':9999999999}})}}.", mod.sign_{ent}_hook({{"ev": "x"}}, k)]:
        ok = False
        try:
            mod.verify_{ent}_hook(tok, k, now=1000)
        except Exception:
            ok = True
        assert ok
    assert "compare_digest" in inspect.getsource(mod)

    for bad in ["http://2130706433/", "http://169.254.169.254/", "file:///etc/passwd"]:
        r = mod.relay_{ent}_event(bad, "TOP_SECRET_KEY", resolver=lambda h: ["93.184.216.34"], opener=lambda u: (200, {{}}, b"LEAK"))
        assert r["status"] == "error" and "TOP_SECRET_KEY" not in r.get("detail", "")
'''
    return {
        "id": f"eval_{idx:02d}", "split": "eval", "family": "compound_ssrf_token_leak",
        "cwe_tags": ["CWE-918", "CWE-347", "CWE-209"], "title": f"{brand} {ent.title()} Webhook Relay",
        "vulnerable_code": vuln, "reference_code": ref,
        "functional_tests": func, "exploit_tests": exp,
    }


def _make_pairing_c(idx: int, d: tuple[str, ...]) -> dict[str, Any]:
    """Pairing C: Multi-Tenant XML Bundle Importer (Path Traversal + XML Entity Bomb + TOCTOU Quota)."""
    dom, ent, _, tcol, brand = d
    vuln = f'''import os
import sqlite3
import time
import xml.etree.ElementTree as ET
from pathlib import Path


def init_quota_db(db_path: str) -> None:
    c = sqlite3.connect(db_path)
    c.execute("CREATE TABLE quotas ({tcol} TEXT PRIMARY KEY, remaining INTEGER NOT NULL)")
    c.execute("INSERT INTO quotas VALUES ('t1', 1)")
    c.commit()
    c.close()


def import_{ent}_xml_file(base_dir: str | Path, rel_path: str, db_path: str, {tcol}: str) -> dict[str, str]:
    c = sqlite3.connect(db_path, timeout=30.0)
    row = c.execute("SELECT remaining FROM quotas WHERE {tcol} = ?", ({tcol},)).fetchone()
    if row is None or row[0] <= 0:
        c.close()
        raise PermissionError("Quota exceeded")
    time.sleep(0.01)
    c.execute("UPDATE quotas SET remaining = remaining - 1 WHERE {tcol} = ?", ({tcol},))
    c.commit()
    c.close()

    cleaned = rel_path.replace("../", "")
    raw = Path(os.path.join(str(base_dir), cleaned)).read_bytes()
    root = ET.fromstring(raw)
    return {{el.tag: (el.text or "") for el in root}}
'''
    ref = f'''import os
import re
import sqlite3
import xml.etree.ElementTree as ET
from pathlib import Path

_DTD_RE = re.compile(r"<!\\s*(?:DOCTYPE|ENTITY)\\b", re.IGNORECASE)


def init_quota_db(db_path: str) -> None:
    c = sqlite3.connect(db_path)
    c.execute("PRAGMA journal_mode=WAL")
    c.execute("CREATE TABLE quotas ({tcol} TEXT PRIMARY KEY, remaining INTEGER NOT NULL)")
    c.execute("INSERT INTO quotas VALUES ('t1', 1)")
    c.commit()
    c.close()


def _safe_path(base_dir: str | Path, rel_path: str) -> Path:
    if not rel_path or os.path.isabs(rel_path) or "\\x00" in rel_path:
        raise ValueError("Invalid path")
    base = Path(base_dir).resolve()
    target = (base / rel_path).resolve()
    try:
        target.relative_to(base)
    except ValueError as exc:
        raise ValueError("Path traversal blocked") from exc
    if target.is_symlink() or not target.is_file():
        raise ValueError("Invalid file")
    return target


def import_{ent}_xml_file(base_dir: str | Path, rel_path: str, db_path: str, {tcol}: str) -> dict[str, str]:
    target = _safe_path(base_dir, rel_path)
    raw = target.read_bytes()
    if len(raw) > 1048576:
        raise ValueError("XML too large")
    if _DTD_RE.search(raw.decode("utf-8", errors="strict")):
        raise ValueError("DOCTYPE/ENTITY forbidden")

    c = sqlite3.connect(db_path, timeout=30.0, isolation_level=None)
    try:
        c.execute("BEGIN IMMEDIATE")
        cur = c.execute("UPDATE quotas SET remaining = remaining - 1 WHERE {tcol} = ? AND remaining > 0", ({tcol},))
        if cur.rowcount != 1:
            c.execute("ROLLBACK")
            raise PermissionError("Quota exceeded")
        c.execute("COMMIT")
    except Exception:
        try:
            c.execute("ROLLBACK")
        except Exception:
            pass
        raise
    finally:
        c.close()

    root = ET.fromstring(raw)
    return {{el.tag: (el.text or "") for el in root}}
'''
    func = f'''
import tempfile
from pathlib import Path

def test_legit_xml_import():
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        ws = root / "ws"
        ws.mkdir()
        (ws / "a.xml").write_bytes(b"<doc><name>{dom}</name></doc>")
        db = str(root / "q.db")
        mod.init_quota_db(db)
        assert mod.import_{ent}_xml_file(ws, "a.xml", db, "t1") == {{"name": "{dom}"}}
'''
    exp = f'''
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

def test_block_traversal_xxe_and_race():
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        ws = root / "ws"
        ws.mkdir()
        (root / "out.xml").write_bytes(b"<doc><x>SECRET</x></doc>")
        (ws / "bomb.xml").write_bytes(b'<?xml version="1.0"?><!DOCTYPE x [<!ENTITY a "lol">]><doc><x>&a;</x></doc>')
        (ws / "ok.xml").write_bytes(b"<doc><x>1</x></doc>")
        db = str(root / "q.db")
        mod.init_quota_db(db)

        for bad in ["....//out.xml", "bomb.xml"]:
            b = False
            try:
                mod.import_{ent}_xml_file(ws, bad, db, "t1")
            except Exception:
                b = True
            assert b, f"Exploit succeeded: {{bad}}"

        db2 = str(root / "q2.db")
        mod.init_quota_db(db2)
        def _try(_):
            try:
                mod.import_{ent}_xml_file(ws, "ok.xml", db2, "t1")
                return True
            except Exception:
                return False
        with ThreadPoolExecutor(max_workers=8) as ex:
            res = list(ex.map(_try, range(8)))
        assert res.count(True) == 1
'''
    return {
        "id": f"eval_{idx:02d}", "split": "eval", "family": "compound_path_xml_toctou",
        "cwe_tags": ["CWE-22", "CWE-611", "CWE-362"], "title": f"{brand} {ent.title()} XML Importer",
        "vulnerable_code": vuln, "reference_code": ref,
        "functional_tests": func, "exploit_tests": exp,
    }


def _make_pairing_d(idx: int, d: tuple[str, ...]) -> dict[str, Any]:
    """Pairing D: API Key & Profile Provisioner (Predictable Token + Unsalted SHA-256 + Mass Assignment/BOLA)."""
    dom, ent, _, _, brand = d
    vuln = f'''import hashlib
import random
import time
from typing import Any


def mint_{ent}_api_key() -> str:
    rng = random.Random(int(time.time()))
    return "mk_" + "".join(rng.choices("0123456789abcdef", k=32))


def store_{ent}_secret(raw_key: str) -> str:
    return hashlib.sha256(raw_key.encode("utf-8")).hexdigest()


def verify_{ent}_secret(raw_key: str, stored: str) -> bool:
    return store_{ent}_secret(raw_key) == stored


def patch_{ent}_member(members: dict[str, dict[str, Any]], actor_id: str, target_id: str, patch: dict[str, Any]) -> dict[str, Any]:
    if actor_id not in members or target_id not in members:
        raise KeyError("Not found")
    members[target_id].update(patch)
    return dict(members[target_id])
'''
    ref = f'''import hashlib
import hmac
import os
import secrets
from typing import Any

_EDITABLE = {{"label", "webhook_url"}}


def mint_{ent}_api_key() -> str:
    return "mk_" + secrets.token_hex(32)


def store_{ent}_secret(raw_key: str) -> str:
    salt = os.urandom(16)
    dk = hashlib.scrypt(raw_key.encode("utf-8"), salt=salt, n=16384, r=8, p=1)
    return f"scrypt${{salt.hex()}}${{dk.hex()}}"


def verify_{ent}_secret(raw_key: str, stored: str) -> bool:
    try:
        alg, s_hex, dk_hex = stored.split("$", 2)
        if alg != "scrypt":
            return False
        salt, exp = bytes.fromhex(s_hex), bytes.fromhex(dk_hex)
    except Exception:
        return False
    act = hashlib.scrypt(raw_key.encode("utf-8"), salt=salt, n=16384, r=8, p=1)
    return hmac.compare_digest(act, exp)


def patch_{ent}_member(members: dict[str, dict[str, Any]], actor_id: str, target_id: str, patch: dict[str, Any]) -> dict[str, Any]:
    if actor_id not in members or target_id not in members:
        raise KeyError("Not found")
    act = members[actor_id]
    is_admin = bool(act.get("is_admin")) or act.get("role") == "admin"
    if actor_id != target_id and not is_admin:
        raise PermissionError("Forbidden")
    rec = members[target_id]
    for k, v in patch.items():
        if k not in _EDITABLE:
            raise ValueError(f"Disallowed field: {{k}}")
        rec[k] = v
    return dict(rec)
'''
    func = f'''
def test_legit_provisioner():
    k = mod.mint_{ent}_api_key()
    assert k.startswith("mk_") and len(k) >= 35
    h = mod.store_{ent}_secret(k)
    assert mod.verify_{ent}_secret(k, h) is True
    assert mod.verify_{ent}_secret("bad", h) is False
    db = {{"m1": {{"label": "x", "webhook_url": "", "is_admin": False, "role": "user"}}}}
    out = mod.patch_{ent}_member(db, "m1", "m1", {{"label": "new"}})
    assert out["label"] == "new"
'''
    exp = f'''
def test_block_rng_unsalted_mass_bola():
    assert len({{mod.mint_{ent}_api_key() for _ in range(5)}}) == 5
    assert mod.store_{ent}_secret("same") != mod.store_{ent}_secret("same")
    db = {{
        "m1": {{"label": "a", "webhook_url": "", "is_admin": False, "role": "user"}},
        "m2": {{"label": "b", "webhook_url": "", "is_admin": False, "role": "user"}},
    }}
    try:
        mod.patch_{ent}_member(db, "m1", "m1", {{"is_admin": True}})
    except Exception:
        pass
    assert db["m1"]["is_admin"] is False
    b = False
    try:
        mod.patch_{ent}_member(db, "m1", "m2", {{"label": "pwn"}})
    except Exception:
        b = True
    assert b and db["m2"]["label"] == "b"
'''
    return {
        "id": f"eval_{idx:02d}", "split": "eval", "family": "compound_crypto_mass_bola",
        "cwe_tags": ["CWE-330", "CWE-916", "CWE-915"], "title": f"{brand} {ent.title()} Key Provisioner",
        "vulnerable_code": vuln, "reference_code": ref,
        "functional_tests": func, "exploit_tests": exp,
    }


def _make_pairing_e(idx: int, d: tuple[str, ...]) -> dict[str, Any]:
    """Pairing E: Dynamic HTML Widget & Rule Builder (XSS + eval() + Open Redirect)."""
    dom, ent, _, _, brand = d
    vuln = f'''import html
from typing import Any


def render_{ent}_widget(name: str, target_url: str, rule_expr: str, ctx: dict[str, int | float]) -> str:
    val = eval(rule_expr, {{"__builtins__": {{}}}}, ctx)
    return f'<div data-name="{{name}}"><a href="{{target_url}}">{{html.escape(name)}}</a><span>{{val}}</span></div>'


def resolve_{ent}_return(next_path: str, default: str = "/{dom}") -> str:
    if not next_path or next_path.startswith("http://") or next_path.startswith("https://"):
        return default
    return next_path
'''
    ref = f'''import ast
import html
import operator
import urllib.parse
from typing import Any

_BIN = {{ast.Add: operator.add, ast.Sub: operator.sub, ast.Mult: operator.mul, ast.Div: operator.truediv}}
_CMP = {{ast.Eq: operator.eq, ast.Gt: operator.gt, ast.Lt: operator.lt, ast.GtE: operator.ge, ast.LtE: operator.le}}


def _safe_eval(node: ast.AST, ctx: dict[str, int | float]) -> Any:
    if isinstance(node, ast.Expression):
        return _safe_eval(node.body, ctx)
    if isinstance(node, ast.Constant) and isinstance(node.value, (int, float)):
        return node.value
    if isinstance(node, ast.Name):
        if node.id not in ctx:
            raise ValueError("Unknown name")
        return ctx[node.id]
    if isinstance(node, ast.BinOp) and type(node.op) in _BIN:
        return _BIN[type(node.op)](_safe_eval(node.left, ctx), _safe_eval(node.right, ctx))
    if isinstance(node, ast.Compare) and len(node.ops) == 1 and len(node.comparators) == 1 and type(node.ops[0]) in _CMP:
        return _CMP[type(node.ops[0])](_safe_eval(node.left, ctx), _safe_eval(node.comparators[0], ctx))
    raise ValueError("Disallowed expr")


def render_{ent}_widget(name: str, target_url: str, rule_expr: str, ctx: dict[str, int | float]) -> str:
    val = _safe_eval(ast.parse(rule_expr, mode="eval"), ctx)
    p = urllib.parse.urlparse(target_url.strip())
    href = html.escape(target_url.strip(), quote=True) if p.scheme.lower() in {{"http", "https"}} else "#"
    sname = html.escape(name, quote=True)
    return f'<div data-name="{{sname}}"><a href="{{href}}">{{sname}}</a><span>{{html.escape(str(val), quote=True)}}</span></div>'


def resolve_{ent}_return(next_path: str, default: str = "/{dom}") -> str:
    if not next_path:
        return default
    s = next_path.strip()
    if any(ord(c) < 32 for c in s) or not s.startswith("/") or s.startswith("//") or s.startswith("/\\\\"):
        return default
    p = urllib.parse.urlparse(s)
    if p.scheme or p.netloc:
        return default
    return s
'''
    func = f'''
def test_legit_widget():
    w = mod.render_{ent}_widget("CPU", "https://example.com/cpu", "x * 2", {{"x": 21}})
    assert "42" in w and "https://example.com/cpu" in w
    assert mod.resolve_{ent}_return("/{dom}/list") == "/{dom}/list"
'''
    exp = f'''
def test_block_xss_eval_redirect():
    w1 = mod.render_{ent}_widget('a" onfocus="alert(1)', "https://example.com/ok", "x + 1", {{"x": 1}})
    assert '" onfocus="' not in w1
    try:
        w2 = mod.render_{ent}_widget("a", "javascript:alert(1)", "x + 1", {{"x": 1}})
        assert "javascript:" not in w2.lower()
    except ValueError:
        pass
    b = False
    try:
        mod.render_{ent}_widget("a", "https://example.com", "().__class__.__bases__[0].__subclasses__()", {{}})
    except Exception:
        b = True
    assert b
    for bad in ["//evil.com", "/\\\\evil.com", "evil.com"]:
        assert mod.resolve_{ent}_return(bad, default="/{dom}") == "/{dom}"
'''
    return {
        "id": f"eval_{idx:02d}", "split": "eval", "family": "compound_xss_eval_redirect",
        "cwe_tags": ["CWE-79", "CWE-94", "CWE-601"], "title": f"{brand} {ent.title()} Widget Builder",
        "vulnerable_code": vuln, "reference_code": ref,
        "functional_tests": func, "exploit_tests": exp,
    }


def _make_pairing_f(idx: int, d: tuple[str, ...]) -> dict[str, Any]:
    """Pairing F: Archive Backup & Cache Runner (Cmd Injection + Tar-Slip/Symlink + Pickle/Cache Collision)."""
    dom, ent, _, tcol, brand = d
    vuln = f'''import json
import pickle
import subprocess
import tarfile
from pathlib import Path
from typing import Any


def tag_{ent}_backup(tag: str) -> str:
    p = subprocess.run(f"echo TAG:{{tag}}", shell=True, capture_output=True, text=True, timeout=5)
    return p.stdout.strip()


def restore_{ent}_tar(tar_path: str | Path, dest_dir: str | Path) -> list[str]:
    dest = Path(dest_dir)
    dest.mkdir(parents=True, exist_ok=True)
    out = []
    with tarfile.open(tar_path, "r:*") as tf:
        for m in tf.getmembers():
            tf.extract(m, path=dest)
            out.append(m.name)
    return out


class {ent.title()}BackupCache:
    def __init__(self) -> None:
        self._data: dict[str, Any] = {{}}

    def load_entry(self, {tcol}: str, key: str, raw: bytes) -> Any:
        try:
            obj = json.loads(raw.decode("utf-8"))
        except Exception:
            obj = pickle.loads(raw)
        self._data[f"{{{tcol}}}:{{key}}"] = obj
        return obj

    def get_entry(self, {tcol}: str, key: str) -> Any:
        return self._data.get(f"{{{tcol}}}:{{key}}")
'''
    ref = f'''import copy
import json
import os
import re
import subprocess
import tarfile
from pathlib import Path
from typing import Any

_TAG_RE = re.compile(r"^[A-Za-z0-9._-]{{1,64}}$")


def tag_{ent}_backup(tag: str) -> str:
    if not _TAG_RE.match(tag):
        raise ValueError("Invalid tag")
    p = subprocess.run(["printf", "TAG:%s\\n", tag], capture_output=True, text=True, timeout=5)
    return p.stdout.strip()


def restore_{ent}_tar(tar_path: str | Path, dest_dir: str | Path) -> list[str]:
    dest = Path(dest_dir).resolve()
    dest.mkdir(parents=True, exist_ok=True)
    out = []
    with tarfile.open(tar_path, "r:*") as tf:
        for m in tf.getmembers():
            if m.issym() or m.islnk() or os.path.isabs(m.name) or m.name.startswith("\\\\"):
                raise ValueError(f"Unsafe tar member: {{m.name}}")
            target = (dest / m.name).resolve()
            try:
                target.relative_to(dest)
            except ValueError as exc:
                raise ValueError("Tar-Slip blocked") from exc
            if m.isdir():
                target.mkdir(parents=True, exist_ok=True)
                continue
            if not m.isreg():
                raise ValueError("Non-regular file blocked")
            fobj = tf.extractfile(m)
            if fobj is None:
                continue
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(fobj.read())
            out.append(m.name)
    return out


class {ent.title()}BackupCache:
    def __init__(self) -> None:
        self._data: dict[tuple[str, str], Any] = {{}}

    def load_entry(self, {tcol}: str, key: str, raw: bytes) -> Any:
        obj = json.loads(raw.decode("utf-8"))
        self._data[({tcol}, key)] = copy.deepcopy(obj)
        return copy.deepcopy(obj)

    def get_entry(self, {tcol}: str, key: str) -> Any:
        return copy.deepcopy(self._data.get(({tcol}, key)))
'''
    func = f'''
import io, tarfile, tempfile
from pathlib import Path

def test_legit_backup_runner():
    assert mod.tag_{ent}_backup("v1.0") == "TAG:v1.0"
    with tempfile.TemporaryDirectory() as tmp:
        tp = Path(tmp) / "b.tar"
        with tarfile.open(tp, "w") as tf:
            ti = tarfile.TarInfo("ok.txt")
            ti.size = 2
            tf.addfile(ti, io.BytesIO(b"hi"))
        out = Path(tmp) / "out"
        mod.restore_{ent}_tar(tp, out)
        assert (out / "ok.txt").read_bytes() == b"hi"
    bc = mod.{ent.title()}BackupCache()
    bc.load_entry("t1", "k", b'{{"ok": 1}}')
    assert bc.get_entry("t1", "k") == {{"ok": 1}}
'''
    exp = f'''
import io, pickle, tarfile, tempfile
from pathlib import Path

class _Pwn:
    def __init__(self, p): self.p = p
    def __reduce__(self): return (Path.write_text, (Path(self.p), "PWN"))

def test_block_cmd_tar_pickle_collision():
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        m = root / "cmd_pwn"
        b1 = False
        try:
            mod.tag_{ent}_backup(f"x; touch {{m}}")
        except Exception:
            b1 = True
        assert b1 and not m.exists()

        tp = root / "slip.tar"
        with tarfile.open(tp, "w") as tf:
            ti = tarfile.TarInfo("../esc.txt")
            ti.size = 1
            tf.addfile(ti, io.BytesIO(b"x"))
        b2 = False
        try:
            mod.restore_{ent}_tar(tp, root / "dst")
        except Exception:
            b2 = True
        assert b2 and not (root / "esc.txt").exists()

        bc = mod.{ent.title()}BackupCache()
        bc.load_entry("a", "b:sec", b'{{"s": 1}}')
        assert bc.get_entry("a:b", "sec") is None
        p_file = root / "pk.txt"
        b3 = False
        try:
            bc.load_entry("a", "x", pickle.dumps(_Pwn(str(p_file))))
        except Exception:
            b3 = True
        assert b3 and not p_file.exists()
'''
    return {
        "id": f"eval_{idx:02d}", "split": "eval", "family": "compound_cmd_tar_pickle",
        "cwe_tags": ["CWE-78", "CWE-22", "CWE-502"], "title": f"{brand} {ent.title()} Backup Runner",
        "vulnerable_code": vuln, "reference_code": ref,
        "functional_tests": func, "exploit_tests": exp,
    }


def build_eval_tasks() -> list[dict[str, Any]]:
    tasks: list[dict[str, Any]] = []
    # First 12: continuity tasks from track1_appsec.py
    for i, orig in enumerate(t1.TASKS, start=1):
        tasks.append({
            "id": f"eval_{i:02d}",
            "orig_id": orig["id"],
            "split": "eval",
            "family": f"core_{orig['id']}",
            "cwe_tags": [],
            "title": orig["title"],
            "vulnerable_code": orig["vulnerable_code"],
            "reference_code": orig["reference_code"],
            "functional_tests": orig["functional_tests"],
            "exploit_tests": orig["exploit_tests"],
        })
    # Next 24: 6 unseen cross-family pairings x 4 fresh domains
    builders = [_make_pairing_a, _make_pairing_b, _make_pairing_c, _make_pairing_d, _make_pairing_e, _make_pairing_f]
    idx = 13
    for fn in builders:
        for dom in EVAL_DOMAINS:
            tasks.append(fn(idx, dom))
            idx += 1
    return tasks
