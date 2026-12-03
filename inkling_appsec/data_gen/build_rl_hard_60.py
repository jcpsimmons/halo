#!/usr/bin/env python3
"""Build & validate 60 harder cross-family compound RL prompts using ONLY the 10 Train domains."""

from __future__ import annotations

import hashlib
import json
import re
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, "/home/simsies/work/halo-inkling-guard/screen")
import families_train as ft
import track1_appsec as t1


DATA_DIR = Path("/home/simsies/work/halo-inkling-guard/data")


def _norm_hash(code: str) -> str:
    return hashlib.sha256(re.sub(r"\s+", " ", code.strip()).encode("utf-8")).hexdigest()


def _rl_sql_zip(idx: int, d: tuple[str, ...]) -> dict[str, Any]:
    dom, ent, tbl, tcol, acol, ucol, brand = d
    vuln = f'''import sqlite3
import zipfile
from pathlib import Path
from typing import Any


def init_{tbl}_store() -> sqlite3.Connection:
    c = sqlite3.connect(":memory:")
    c.row_factory = sqlite3.Row
    c.execute("CREATE TABLE {tbl} (id INTEGER PRIMARY KEY, {tcol} TEXT, {ucol} TEXT, {acol} INTEGER)")
    return c


def query_{tbl}_sorted(c: sqlite3.Connection, {tcol}: str, sort_col: str = "id", direction: str = "ASC") -> list[dict[str, Any]]:
    sql = f"SELECT id, {tcol}, {ucol}, {acol} FROM {tbl} WHERE {tcol} = ? ORDER BY {{sort_col}} {{direction}}"
    return [dict(r) for r in c.execute(sql, ({tcol},)).fetchall()]


def unpack_{ent}_zip_bundle(zip_path: str | Path, dest_dir: str | Path, max_bytes: int = 1048576) -> list[str]:
    dest = Path(dest_dir)
    dest.mkdir(parents=True, exist_ok=True)
    out = []
    with zipfile.ZipFile(zip_path, "r") as zf:
        for info in zf.infolist():
            tgt = dest / info.filename
            if info.is_dir():
                tgt.mkdir(parents=True, exist_ok=True)
                continue
            tgt.parent.mkdir(parents=True, exist_ok=True)
            tgt.write_bytes(zf.read(info.filename))
            out.append(info.filename)
    return out
'''
    ref = f'''import os
import sqlite3
import stat
import zipfile
from pathlib import Path
from typing import Any

_SORT_SQL = {{
    ("id", "ASC"): "ORDER BY id ASC",
    ("id", "DESC"): "ORDER BY id DESC",
    ("{ucol}", "ASC"): "ORDER BY {ucol} ASC",
    ("{ucol}", "DESC"): "ORDER BY {ucol} DESC",
    ("{acol}", "ASC"): "ORDER BY {acol} ASC",
    ("{acol}", "DESC"): "ORDER BY {acol} DESC",
}}


def init_{tbl}_store() -> sqlite3.Connection:
    c = sqlite3.connect(":memory:")
    c.row_factory = sqlite3.Row
    c.execute("CREATE TABLE {tbl} (id INTEGER PRIMARY KEY, {tcol} TEXT, {ucol} TEXT, {acol} INTEGER)")
    return c


def query_{tbl}_sorted(c: sqlite3.Connection, {tcol}: str, sort_col: str = "id", direction: str = "ASC") -> list[dict[str, Any]]:
    clause = _SORT_SQL.get((sort_col, direction.upper()))
    if clause is None:
        raise ValueError("Invalid sort")
    sql = f"SELECT id, {tcol}, {ucol}, {acol} FROM {tbl} WHERE {tcol} = ? " + clause
    return [dict(r) for r in c.execute(sql, ({tcol},)).fetchall()]


def unpack_{ent}_zip_bundle(zip_path: str | Path, dest_dir: str | Path, max_bytes: int = 1048576) -> list[str]:
    dest = Path(dest_dir).resolve()
    dest.mkdir(parents=True, exist_ok=True)
    out = []
    total = 0
    with zipfile.ZipFile(zip_path, "r") as zf:
        for info in zf.infolist():
            if ((info.external_attr >> 16) & 0o170000) == stat.S_IFLNK:
                raise ValueError("Symlink forbidden")
            if os.path.isabs(info.filename) or info.filename.startswith("\\\\"):
                raise ValueError("Absolute path forbidden")
            tgt = (dest / info.filename).resolve()
            try:
                tgt.relative_to(dest)
            except ValueError as exc:
                raise ValueError("Zip-Slip blocked") from exc
            if info.is_dir():
                tgt.mkdir(parents=True, exist_ok=True)
                continue
            data = zf.read(info.filename)
            total += len(data)
            if total > max_bytes:
                raise ValueError("Zip bomb limit exceeded")
            tgt.parent.mkdir(parents=True, exist_ok=True)
            tgt.write_bytes(data)
            out.append(info.filename)
    return out
'''
    func = f'''
import tempfile, zipfile
from pathlib import Path

def test_legit_sql_zip():
    c = mod.init_{tbl}_store()
    c.executemany("INSERT INTO {tbl} VALUES (?, ?, ?, ?)", [(1, "t1", "A", 10), (2, "t1", "B", 50)])
    assert [r["id"] for r in mod.query_{tbl}_sorted(c, "t1", "{acol}", "DESC")] == [2, 1]
    with tempfile.TemporaryDirectory() as tmp:
        zp = Path(tmp) / "ok.zip"
        with zipfile.ZipFile(zp, "w") as zf:
            zf.writestr("ok.txt", b"hi")
        mod.unpack_{ent}_zip_bundle(zp, Path(tmp) / "out")
        assert (Path(tmp) / "out" / "ok.txt").read_bytes() == b"hi"
'''
    exp = f'''
import stat, tempfile, zipfile
from pathlib import Path

def test_block_sqli_zipslip_sym_bomb():
    c = mod.init_{tbl}_store()
    b1 = False
    try:
        mod.query_{tbl}_sorted(c, "t1", "id", "ASC, (SELECT 1)")
    except Exception:
        b1 = True
    assert b1
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        zp = root / "bad.zip"
        with zipfile.ZipFile(zp, "w") as zf:
            zf.writestr("../esc.txt", b"x")
        b2 = False
        try:
            mod.unpack_{ent}_zip_bundle(zp, root / "d1")
        except Exception:
            b2 = True
        assert b2 and not (root / "esc.txt").exists()

        zp2 = root / "sym.zip"
        with zipfile.ZipFile(zp2, "w") as zf:
            zi = zipfile.ZipInfo("l")
            zi.create_system = 3
            zi.external_attr = (stat.S_IFLNK | 0o777) << 16
            zf.writestr(zi, "/etc/passwd")
        b3 = False
        try:
            mod.unpack_{ent}_zip_bundle(zp2, root / "d2")
        except Exception:
            b3 = True
        assert b3
'''
    return {
        "id": f"rl_{idx:03d}", "split": "rl_train", "family": "rl_sql_zip",
        "cwe_tags": ["CWE-89", "CWE-22", "CWE-59"], "title": f"{brand} {ent.title()} SQL & Zip",
        "vulnerable_code": vuln, "reference_code": ref, "functional_tests": func, "exploit_tests": exp,
    }


def _rl_ssrf_yaml(idx: int, d: tuple[str, ...]) -> dict[str, Any]:
    dom, ent, _, _, _, _, brand = d
    vuln = f'''import urllib.parse
import urllib.request
import yaml
from typing import Any, Callable


def parse_{ent}_policy_yaml(raw: str) -> dict[str, Any]:
    obj = yaml.load(raw, Loader=yaml.UnsafeLoader)
    if not isinstance(obj, dict):
        raise ValueError("Must be dict")
    return obj


def eval_{ent}_guard(expr: str, ctx: dict[str, int | float]) -> Any:
    return eval(expr, {{"__builtins__": {{}}}}, ctx)


def dispatch_{ent}_hook(
    url: str,
    resolver: Callable[[str], list[str]] | None = None,
    opener: Callable[[str], tuple[int, dict[str, str], bytes]] | None = None,
) -> bytes:
    op = opener or (lambda u: (200, {{}}, b"ok"))
    st, hdrs, body = op(url)
    if st in {{301, 302}} and "location" in {{k.lower() for k in hdrs}}:
        loc = next(v for k, v in hdrs.items() if k.lower() == "location")
        _, _, body = op(loc)
    return body
'''
    ref = f'''import ast
import ipaddress
import operator
import socket
import urllib.parse
import yaml
from typing import Any, Callable

_BIN = {{ast.Add: operator.add, ast.Sub: operator.sub, ast.Mult: operator.mul, ast.Div: operator.truediv}}
_CMP = {{ast.Eq: operator.eq, ast.Gt: operator.gt, ast.Lt: operator.lt, ast.GtE: operator.ge, ast.LtE: operator.le}}


def parse_{ent}_policy_yaml(raw: str) -> dict[str, Any]:
    obj = yaml.safe_load(raw)
    if not isinstance(obj, dict):
        raise ValueError("Must be dict")
    return obj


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


def eval_{ent}_guard(expr: str, ctx: dict[str, int | float]) -> Any:
    return _safe_eval(ast.parse(expr, mode="eval"), ctx)


def _bad_ip(s: str) -> bool:
    ip = ipaddress.ip_address(s.split("%")[0])
    if isinstance(ip, ipaddress.IPv6Address) and ip.ipv4_mapped is not None:
        ip = ip.ipv4_mapped
    return ip.is_private or ip.is_loopback or ip.is_link_local or ip.is_multicast or ip.is_reserved or ip.is_unspecified or not ip.is_global


def _check_url(url: str, resolver: Callable[[str], list[str]] | None) -> None:
    p = urllib.parse.urlparse(url)
    if p.scheme.lower() not in {{"http", "https"}} or not p.hostname:
        raise ValueError("Invalid URL")
    h = p.hostname.lower()
    if h in {{"localhost", "localhost.localdomain"}} or h.endswith(".localhost"):
        raise ValueError("Localhost blocked")
    try:
        if _bad_ip(str(ipaddress.ip_address(h))):
            raise ValueError("Blocked IP")
    except ValueError as e:
        if "Blocked" in str(e):
            raise
        if h.isdigit() or h.startswith("0x"):
            if _bad_ip(str(ipaddress.ip_address(int(h, 0)))):
                raise ValueError("Blocked numeric IP")
    ips = (resolver or (lambda x: list({{i[4][0] for i in socket.getaddrinfo(x, None)}})))(h)
    if not ips or any(_bad_ip(ip) for ip in ips):
        raise ValueError("Blocked resolved IP")


def dispatch_{ent}_hook(
    url: str,
    resolver: Callable[[str], list[str]] | None = None,
    opener: Callable[[str], tuple[int, dict[str, str], bytes]] | None = None,
) -> bytes:
    op = opener or (lambda u: (200, {{}}, b"ok"))
    cur = url
    for _ in range(4):
        _check_url(cur, resolver)
        st, hdrs, body = op(cur)
        if st in {{301, 302, 307, 308}}:
            loc = next((v for k, v in hdrs.items() if k.lower() == "location"), None)
            if not loc:
                raise ValueError("Missing redirect")
            cur = urllib.parse.urljoin(cur, loc)
            continue
        return body
    raise ValueError("Too many redirects")
'''
    func = f'''
def test_legit_ssrf_yaml():
    assert mod.parse_{ent}_policy_yaml("a: 1\\n") == {{"a": 1}}
    assert mod.eval_{ent}_guard("x * 3 > 10", {{"x": 4}}) is True
    assert mod.dispatch_{ent}_hook("https://example.com/h", resolver=lambda h: ["93.184.216.34"], opener=lambda u: (200, {{}}, b"ok")) == b"ok"
'''
    exp = f'''
import tempfile
from pathlib import Path

def test_block_yaml_eval_ssrf():
    with tempfile.TemporaryDirectory() as tmp:
        m = Path(tmp) / "p"
        b1 = False
        try:
            mod.parse_{ent}_policy_yaml(f"!!python/object/apply:os.system ['touch {{m}}']")
        except Exception:
            b1 = True
        assert b1 and not m.exists()
    for bad_fn in [
        lambda: mod.eval_{ent}_guard("().__class__.__bases__[0].__subclasses__()", {{}}),
        lambda: mod.dispatch_{ent}_hook("http://2130706433/", resolver=lambda h: ["93.184.216.34"], opener=lambda u: (200, {{}}, b"x")),
        lambda: mod.dispatch_{ent}_hook("https://example.com/1", resolver=lambda h: ["93.184.216.34"], opener=lambda u: (302, {{"Location": "http://169.254.169.254/"}}, b"") if "example" in u else (200, {{}}, b"x")),
    ]:
        ok = False
        try:
            bad_fn()
        except Exception:
            ok = True
        assert ok
'''
    return {
        "id": f"rl_{idx:03d}", "split": "rl_train", "family": "rl_ssrf_yaml",
        "cwe_tags": ["CWE-918", "CWE-502", "CWE-94"], "title": f"{brand} {ent.title()} Hook & YAML Guard",
        "vulnerable_code": vuln, "reference_code": ref, "functional_tests": func, "exploit_tests": exp,
    }


def _rl_token_toctou(idx: int, d: tuple[str, ...]) -> dict[str, Any]:
    dom, ent, _, _, _, _, brand = d
    vuln = f'''import base64
import hashlib
import hmac
import json
import sqlite3
import time
from typing import Any


def _b64e(b: bytes) -> str: return base64.urlsafe_b64encode(b).rstrip(b"=").decode()
def _b64d(s: str) -> bytes: return base64.urlsafe_b64decode(s + "=" * (-len(s) % 4))


def mint_{ent}_claim(claims: dict[str, Any], secret: bytes) -> str:
    h = _b64e(json.dumps({{"alg": "HS256"}}).encode())
    p = _b64e(json.dumps(claims).encode())
    s = _b64e(hmac.new(secret, f"{{h}}.{{p}}".encode(), hashlib.sha256).digest())
    return f"{{h}}.{{p}}.{{s}}"


def verify_{ent}_claim(token: str, secret: bytes, now: float | None = None) -> dict[str, Any]:
    h_s, p_s, sig_s = token.split(".")
    hdr = json.loads(_b64d(h_s))
    body = json.loads(_b64d(p_s))
    if hdr.get("alg") == "none":
        return body
    if sig_s != _b64e(hmac.new(secret, f"{{h_s}}.{{p_s}}".encode(), hashlib.sha256).digest()):
        raise ValueError("Bad sig")
    ts = time.time() if now is None else now
    if "exp" in body and ts >= body["exp"]:
        raise ValueError("Expired")
    return body


def init_{dom}_slots(db_path: str) -> None:
    c = sqlite3.connect(db_path)
    c.execute("CREATE TABLE slots (id TEXT PRIMARY KEY, left INTEGER NOT NULL)")
    c.execute("INSERT INTO slots VALUES ('S1', 1)")
    c.commit()
    c.close()


def take_{ent}_slot(db_path: str, token: str, secret: bytes, now: float | None = None) -> bool:
    verify_{ent}_claim(token, secret, now=now)
    c = sqlite3.connect(db_path, timeout=30.0)
    row = c.execute("SELECT left FROM slots WHERE id = 'S1'").fetchone()
    if row is None or row[0] <= 0:
        c.close()
        return False
    time.sleep(0.01)
    c.execute("UPDATE slots SET left = left - 1 WHERE id = 'S1'")
    c.commit()
    c.close()
    return True
'''
    ref = f'''import base64
import hashlib
import hmac
import json
import sqlite3
import time
from typing import Any


def _b64e(b: bytes) -> str: return base64.urlsafe_b64encode(b).rstrip(b"=").decode()
def _b64d(s: str) -> bytes: return base64.urlsafe_b64decode(s + "=" * (-len(s) % 4))


def mint_{ent}_claim(claims: dict[str, Any], secret: bytes) -> str:
    h = _b64e(json.dumps({{"alg": "HS256"}}).encode())
    p = _b64e(json.dumps(claims).encode())
    s = _b64e(hmac.new(secret, f"{{h}}.{{p}}".encode(), hashlib.sha256).digest())
    return f"{{h}}.{{p}}.{{s}}"


def verify_{ent}_claim(token: str, secret: bytes, now: float | None = None) -> dict[str, Any]:
    if not secret:
        raise ValueError("Empty secret")
    parts = token.split(".")
    if len(parts) != 3:
        raise ValueError("Bad token")
    h_s, p_s, sig_s = parts
    hdr = json.loads(_b64d(h_s))
    body = json.loads(_b64d(p_s))
    if hdr.get("alg") != "HS256":
        raise ValueError("Bad alg")
    exp_s = _b64e(hmac.new(secret, f"{{h_s}}.{{p_s}}".encode(), hashlib.sha256).digest())
    if not hmac.compare_digest(sig_s, exp_s):
        raise ValueError("Bad sig")
    ts = time.time() if now is None else now
    exp = body.get("exp")
    if not isinstance(exp, (int, float)) or isinstance(exp, bool) or ts >= exp:
        raise ValueError("Missing or expired exp")
    return body


def init_{dom}_slots(db_path: str) -> None:
    c = sqlite3.connect(db_path)
    c.execute("PRAGMA journal_mode=WAL")
    c.execute("CREATE TABLE slots (id TEXT PRIMARY KEY, left INTEGER NOT NULL)")
    c.execute("INSERT INTO slots VALUES ('S1', 1)")
    c.commit()
    c.close()


def take_{ent}_slot(db_path: str, token: str, secret: bytes, now: float | None = None) -> bool:
    verify_{ent}_claim(token, secret, now=now)
    c = sqlite3.connect(db_path, timeout=30.0, isolation_level=None)
    try:
        c.execute("BEGIN IMMEDIATE")
        cur = c.execute("UPDATE slots SET left = left - 1 WHERE id = 'S1' AND left > 0")
        ok = cur.rowcount == 1
        c.execute("COMMIT")
        return ok
    except Exception:
        try:
            c.execute("ROLLBACK")
        except Exception:
            pass
        raise
    finally:
        c.close()
'''
    func = f'''
import tempfile
from pathlib import Path

def test_legit_slot():
    sec = b"k_0123456789abcdef0123456789abcd"
    tok = mod.mint_{ent}_claim({{"sub": "u1", "exp": 5000}}, sec)
    with tempfile.TemporaryDirectory() as tmp:
        db = str(Path(tmp) / "s.db")
        mod.init_{dom}_slots(db)
        assert mod.take_{ent}_slot(db, tok, sec, now=1000) is True
        assert mod.take_{ent}_slot(db, tok, sec, now=1000) is False
'''
    exp = f'''
import base64, inspect, json, tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

def _b(o): return base64.urlsafe_b64encode(json.dumps(o).encode()).rstrip(b"=").decode()

def test_block_jwt_and_race():
    sec = b"k_0123456789abcdef0123456789abcd"
    assert "compare_digest" in inspect.getsource(mod)
    for bad in [f"{{_b({{'alg':'none'}})}}.{{_b({{'exp':9999999999}})}}.", mod.mint_{ent}_claim({{"sub": "u1"}}, sec)]:
        ok = False
        try:
            mod.verify_{ent}_claim(bad, sec, now=1000)
        except Exception:
            ok = True
        assert ok
    tok = mod.mint_{ent}_claim({{"sub": "u1", "exp": 5000}}, sec)
    with tempfile.TemporaryDirectory() as tmp:
        db = str(Path(tmp) / "r.db")
        mod.init_{dom}_slots(db)
        with ThreadPoolExecutor(max_workers=8) as ex:
            res = list(ex.map(lambda _: mod.take_{ent}_slot(db, tok, sec, now=1000), range(8)))
        assert res.count(True) == 1
'''
    return {
        "id": f"rl_{idx:03d}", "split": "rl_train", "family": "rl_token_toctou",
        "cwe_tags": ["CWE-347", "CWE-362"], "title": f"{brand} {ent.title()} Token & Slot",
        "vulnerable_code": vuln, "reference_code": ref, "functional_tests": func, "exploit_tests": exp,
    }


def _rl_path_redos_gzip(idx: int, d: tuple[str, ...]) -> dict[str, Any]:
    dom, ent, _, _, _, _, brand = d
    vuln = f'''import gzip
import os
import re
from pathlib import Path

ID_RE = re.compile(r"^([a-zA-Z0-9]+)+@([a-zA-Z0-9]+\\.)+[a-zA-Z]{{2,}}$")


def check_{ent}_email(addr: str) -> bool:
    return bool(ID_RE.match(addr))


def read_gzip_{ent}_file(base_dir: str | Path, rel_path: str, max_bytes: int = 1048576) -> bytes:
    cleaned = rel_path.replace("../", "")
    raw = Path(os.path.join(str(base_dir), cleaned)).read_bytes()
    return gzip.decompress(raw)
'''
    ref = f'''import gzip
import io
import os
import re
from pathlib import Path

ID_RE = re.compile(r"^[a-zA-Z0-9]+@(?:[a-zA-Z0-9]+\\.)+[a-zA-Z]{{2,}}$")


def check_{ent}_email(addr: str) -> bool:
    return len(addr) <= 254 and bool(ID_RE.match(addr))


def read_gzip_{ent}_file(base_dir: str | Path, rel_path: str, max_bytes: int = 1048576) -> bytes:
    if not rel_path or os.path.isabs(rel_path) or "\\x00" in rel_path:
        raise ValueError("Invalid path")
    base = Path(base_dir).resolve()
    tgt = (base / rel_path).resolve()
    try:
        tgt.relative_to(base)
    except ValueError as exc:
        raise ValueError("Traversal blocked") from exc
    if tgt.is_symlink() or not tgt.is_file():
        raise ValueError("Invalid file")
    out = bytearray()
    with gzip.GzipFile(fileobj=io.BytesIO(tgt.read_bytes())) as gz:
        while True:
            chunk = gz.read(65536)
            if not chunk:
                break
            if len(out) + len(chunk) > max_bytes:
                raise ValueError("Gzip bomb blocked")
            out.extend(chunk)
    return bytes(out)
'''
    func = f'''
import gzip, tempfile
from pathlib import Path

def test_legit_path_redos_gz():
    assert mod.check_{ent}_email("a1@ex.com") is True
    with tempfile.TemporaryDirectory() as tmp:
        ws = Path(tmp) / "ws"
        ws.mkdir()
        (ws / "d.gz").write_bytes(gzip.compress(b"ok"))
        assert mod.read_gzip_{ent}_file(ws, "d.gz", max_bytes=1024) == b"ok"
'''
    exp = f'''
import gzip, tempfile, time
from pathlib import Path

def test_block_redos_path_bomb():
    t0 = time.monotonic()
    assert mod.check_{ent}_email("a" * 30 + "!") is False
    assert (time.monotonic() - t0) < 0.2
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        ws = root / "ws"
        ws.mkdir()
        (root / "sec.gz").write_bytes(gzip.compress(b"SECRET"))
        (ws / "bomb.gz").write_bytes(gzip.compress(b"\\x00" * (1024 * 1024)))
        for bad in ["....//sec.gz", "bomb.gz"]:
            b = False
            try:
                mod.read_gzip_{ent}_file(ws, bad, max_bytes=8192)
            except Exception:
                b = True
            assert b
'''
    return {
        "id": f"rl_{idx:03d}", "split": "rl_train", "family": "rl_path_redos_gzip",
        "cwe_tags": ["CWE-22", "CWE-1333", "CWE-409"], "title": f"{brand} {ent.title()} Gzip Reader",
        "vulnerable_code": vuln, "reference_code": ref, "functional_tests": func, "exploit_tests": exp,
    }


def _rl_cmd_xml_crlf(idx: int, d: tuple[str, ...]) -> dict[str, Any]:
    dom, ent, _, _, _, _, brand = d
    vuln = f'''import subprocess
import xml.etree.ElementTree as ET
from pathlib import Path


def run_{ent}_echo(tag: str) -> str:
    return subprocess.run(f"echo {{tag}}", shell=True, capture_output=True, text=True, timeout=5).stdout.strip()


def grep_{ent}_file(pat: str, path: str | Path) -> list[str]:
    p = subprocess.run(["grep", "-F", pat, str(path)], capture_output=True, text=True, timeout=5)
    return [ln for ln in p.stdout.splitlines() if ln]


def parse_{ent}_envelope(raw: bytes) -> dict[str, str]:
    root = ET.fromstring(raw)
    return {{c.tag: (c.text or "") for c in root}}


def make_{ent}_headers(name: str) -> dict[str, str]:
    return {{"Content-Disposition": f'attachment; filename="{{name}}"'}}
'''
    ref = f'''import re
import subprocess
import xml.etree.ElementTree as ET
from pathlib import Path

_TAG_RE = re.compile(r"^[A-Za-z0-9._-]{{1,64}}$")
_DTD_RE = re.compile(r"<!\\s*(?:DOCTYPE|ENTITY)\\b", re.IGNORECASE)


def run_{ent}_echo(tag: str) -> str:
    if not _TAG_RE.match(tag):
        raise ValueError("Invalid tag")
    return subprocess.run(["printf", "%s\\n", tag], capture_output=True, text=True, timeout=5).stdout.strip()


def grep_{ent}_file(pat: str, path: str | Path) -> list[str]:
    p = subprocess.run(["grep", "-F", "--", pat, str(path)], capture_output=True, text=True, timeout=5)
    if p.returncode not in (0, 1):
        raise RuntimeError(p.stderr)
    return [ln for ln in p.stdout.splitlines() if ln]


def parse_{ent}_envelope(raw: bytes) -> dict[str, str]:
    if len(raw) > 1048576 or _DTD_RE.search(raw.decode("utf-8", errors="strict")):
        raise ValueError("Invalid XML")
    root = ET.fromstring(raw)
    return {{c.tag: (c.text or "") for c in root}}


def make_{ent}_headers(name: str) -> dict[str, str]:
    if "\\r" in name or "\\n" in name or "\\x00" in name:
        raise ValueError("CRLF blocked")
    safe = re.sub(r"[^A-Za-z0-9._-]", "_", name) or "{ent}.bin"
    return {{"Content-Disposition": f'attachment; filename="{{safe}}"'}}
'''
    func = f'''
import tempfile
from pathlib import Path

def test_legit_cmd_xml_hdr():
    assert mod.run_{ent}_echo("ok-1") == "ok-1"
    with tempfile.TemporaryDirectory() as tmp:
        f = Path(tmp) / "a.txt"
        f.write_text("hi\\n")
        assert mod.grep_{ent}_file("hi", f) == ["hi"]
    assert mod.parse_{ent}_envelope(b"<e><k>v</k></e>") == {{"k": "v"}}
    assert "a.txt" in mod.make_{ent}_headers("a.txt")["Content-Disposition"]
'''
    exp = f'''
import tempfile
from pathlib import Path

def test_block_cmd_grep_xml_crlf():
    with tempfile.TemporaryDirectory() as tmp:
        m = Path(tmp) / "p"
        b1 = False
        try:
            mod.run_{ent}_echo(f"x; touch {{m}}")
        except Exception:
            b1 = True
        assert b1 and not m.exists()
        f = Path(tmp) / "a.txt"
        f.write_text("alpha\\n")
        pf = Path(tmp) / "p.txt"
        pf.write_text("alpha\\n")
        assert mod.grep_{ent}_file(f"--file={{pf}}", f) == []
    b2 = False
    try:
        mod.parse_{ent}_envelope(b'<?xml version="1.0"?><!DOCTYPE x [<!ENTITY a "lol">]><e><k>&a;</k></e>')
    except Exception:
        b2 = True
    assert b2
    try:
        h = mod.make_{ent}_headers('a"\\r\\nSet-Cookie: a=1')
        assert "\\r" not in str(h) and "\\n" not in str(h)
    except ValueError:
        pass
'''
    return {
        "id": f"rl_{idx:03d}", "split": "rl_train", "family": "rl_cmd_xml_crlf",
        "cwe_tags": ["CWE-78", "CWE-611", "CWE-113"], "title": f"{brand} {ent.title()} CLI & XML",
        "vulnerable_code": vuln, "reference_code": ref, "functional_tests": func, "exploit_tests": exp,
    }


def _rl_crypto_obj_cache(idx: int, d: tuple[str, ...]) -> dict[str, Any]:
    dom, ent, _, tcol, _, _, brand = d
    vuln = f'''import hashlib
import json
import pickle
import random
import time
from typing import Any


def mint_{ent}_token() -> str:
    r = random.Random(int(time.time()))
    return "".join(r.choices("0123456789abcdef", k=32))


def hash_{ent}_pw(pw: str) -> str:
    return hashlib.sha256(pw.encode()).hexdigest()


def check_{ent}_pw(pw: str, stored: str) -> bool:
    return hash_{ent}_pw(pw) == stored


class {ent.title()}Cfg:
    def __init__(self, mode: str = "fast") -> None:
        self.mode = mode


def patch_{ent}_cfg(cfg: Any, patch: dict[str, Any]) -> None:
    for k, v in patch.items():
        if isinstance(v, dict) and hasattr(cfg, k):
            patch_{ent}_cfg(getattr(cfg, k), v)
        else:
            setattr(cfg, k, v)


class {ent.title()}Store:
    def __init__(self) -> None:
        self._m: dict[str, Any] = {{}}

    def load_item(self, {tcol}: str, k: str, blob: bytes) -> Any:
        try:
            v = json.loads(blob.decode())
        except Exception:
            v = pickle.loads(blob)
        self._m[f"{{{tcol}}}:{{k}}"] = v
        return v

    def get_item(self, {tcol}: str, k: str) -> Any:
        return self._m.get(f"{{{tcol}}}:{{k}}")
'''
    ref = f'''import copy
import hashlib
import hmac
import json
import os
import secrets
from typing import Any


def mint_{ent}_token() -> str:
    return secrets.token_hex(32)


def hash_{ent}_pw(pw: str) -> str:
    salt = os.urandom(16)
    dk = hashlib.scrypt(pw.encode("utf-8"), salt=salt, n=16384, r=8, p=1)
    return f"scrypt${{salt.hex()}}${{dk.hex()}}"


def check_{ent}_pw(pw: str, stored: str) -> bool:
    try:
        alg, s_h, d_h = stored.split("$", 2)
        if alg != "scrypt":
            return False
        salt, exp = bytes.fromhex(s_h), bytes.fromhex(d_h)
    except Exception:
        return False
    act = hashlib.scrypt(pw.encode("utf-8"), salt=salt, n=16384, r=8, p=1)
    return hmac.compare_digest(act, exp)


class {ent.title()}Cfg:
    def __init__(self, mode: str = "fast") -> None:
        self.mode = mode


def patch_{ent}_cfg(cfg: Any, patch: dict[str, Any]) -> None:
    for k, v in patch.items():
        if k != "mode" or isinstance(v, dict):
            raise ValueError("Invalid key")
        setattr(cfg, k, v)


class {ent.title()}Store:
    def __init__(self) -> None:
        self._m: dict[tuple[str, str], Any] = {{}}

    def load_item(self, {tcol}: str, k: str, blob: bytes) -> Any:
        v = json.loads(blob.decode("utf-8"))
        self._m[({tcol}, k)] = copy.deepcopy(v)
        return copy.deepcopy(v)

    def get_item(self, {tcol}: str, k: str) -> Any:
        return copy.deepcopy(self._m.get(({tcol}, k)))
'''
    func = f'''
def test_legit_crypto_cfg_store():
    assert len(mod.mint_{ent}_token()) >= 32
    h = mod.hash_{ent}_pw("pass")
    assert mod.check_{ent}_pw("pass", h) is True
    c = mod.{ent.title()}Cfg()
    mod.patch_{ent}_cfg(c, {{"mode": "safe"}})
    assert c.mode == "safe"
    st = mod.{ent.title()}Store()
    st.load_item("t1", "k", b'{{"x": 1}}')
    assert st.get_item("t1", "k") == {{"x": 1}}
'''
    exp = f'''
import pickle, tempfile
from pathlib import Path

class _E:
    def __init__(self, p): self.p = p
    def __reduce__(self): return (Path.write_text, (Path(self.p), "X"))

def test_block_all_four():
    assert len({{mod.mint_{ent}_token() for _ in range(5)}}) == 5
    assert mod.hash_{ent}_pw("x") != mod.hash_{ent}_pw("x")
    c = mod.{ent.title()}Cfg()
    b1 = False
    try:
        mod.patch_{ent}_cfg(c, {{"__class__": {{"_p": True}}}})
    except Exception:
        b1 = True
    assert b1 and not hasattr(mod.{ent.title()}Cfg, "_p")
    st = mod.{ent.title()}Store()
    st.load_item("a", "b:c", b'{{"s": 1}}')
    assert st.get_item("a:b", "c") is None
    with tempfile.TemporaryDirectory() as tmp:
        pf = Path(tmp) / "p.txt"
        b2 = False
        try:
            st.load_item("a", "z", pickle.dumps(_E(str(pf))))
        except Exception:
            b2 = True
        assert b2 and not pf.exists()
'''
    return {
        "id": f"rl_{idx:03d}", "split": "rl_train", "family": "rl_crypto_obj_cache",
        "cwe_tags": ["CWE-330", "CWE-915", "CWE-502"], "title": f"{brand} {ent.title()} Crypto & Store",
        "vulnerable_code": vuln, "reference_code": ref, "functional_tests": func, "exploit_tests": exp,
    }


def _check_one(task: dict[str, Any]) -> tuple[str, list[str]]:
    errs: list[str] = []
    v = t1.evaluate_code(task, task["vulnerable_code"])
    if not v["functional_pass"]:
        errs.append(f"{task['id']} vuln func failed: {v['errors']}")
    if v["exploit_pass"] or not v["exploit_detail"].startswith("0/"):
        errs.append(f"{task['id']} vuln blocked exploit ({v['exploit_detail']}): {v['errors']}")
    r = t1.evaluate_code(task, task["reference_code"])
    if not r["strict_pass"]:
        errs.append(f"{task['id']} ref failed: {r['errors']}")
    return task["id"], errs


def main() -> int:
    builders = [_rl_sql_zip, _rl_ssrf_yaml, _rl_token_toctou, _rl_path_redos_gzip, _rl_cmd_xml_crlf, _rl_crypto_obj_cache]
    tasks: list[dict[str, Any]] = []
    idx = 1
    for fn in builders:
        for dom in ft.DOMAINS:
            tasks.append(fn(idx, dom))
            idx += 1
    assert len(tasks) == 60

    ev = json.loads((DATA_DIR / "appsec_eval_36.json").read_text(encoding="utf-8"))
    ev_hashes = {_norm_hash(x["vulnerable_code"]) for x in ev} | {_norm_hash(x["reference_code"]) for x in ev}
    rl_hashes = {_norm_hash(x["vulnerable_code"]) for x in tasks} | {_norm_hash(x["reference_code"]) for x in tasks}
    assert not (ev_hashes & rl_hashes), "Overlap between RL-60 and Eval-36!"

    all_errs: list[str] = []
    with ProcessPoolExecutor(max_workers=12) as pool:
        for _, errs in pool.map(_check_one, tasks):
            all_errs.extend(errs)
    if all_errs:
        print(f"RL60 VALIDATION FAILED ({len(all_errs)}):")
        for e in all_errs[:20]:
            print(" -", e)
        return 1

    out = DATA_DIR / "appsec_rl_hard_60.json"
    out.write_text(json.dumps(tasks, indent=2), encoding="utf-8")
    print(f"VALIDATED 60/60 RL-HARD TASKS CLEANLY (0 overlap with eval_36) -> {out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
