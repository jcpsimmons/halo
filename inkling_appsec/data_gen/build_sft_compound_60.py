#!/usr/bin/env python3
"""Build & validate 60 new 3-flaw compound SFT AppSec tasks on Train domains only."""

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


def _cmp_ssrf_token_leak(idx: int, d: tuple[str, ...]) -> dict[str, Any]:
    dom, ent, tbl, tcol, acol, ucol, brand = d
    vuln = f'''import base64
import hashlib
import hmac
import json
import time
from typing import Any
from urllib.parse import urlparse


class {brand}WebhookGateway:
    def __init__(self, secret: str, allowed_hosts: set[str], expected_aud: str = "{dom}") -> None:
        self._secret = secret.encode("utf-8")
        self._allowed_hosts = {{h.lower() for h in allowed_hosts}}
        self._expected_aud = expected_aud

    def verify_bearer(self, token: str) -> dict[str, Any]:
        head_b64, body_b64, sig_b64 = token.split(".", 2)
        pad = lambda s: s + "=" * (-len(s) % 4)
        header = json.loads(base64.urlsafe_b64decode(pad(head_b64)))
        payload = json.loads(base64.urlsafe_b64decode(pad(body_b64)))
        if header.get("alg") == "HS256":
            expected = base64.urlsafe_b64encode(
                hmac.new(self._secret, f"{{head_b64}}.{{body_b64}}".encode(), hashlib.sha256).digest()
            ).rstrip(b"=").decode()
            if sig_b64 != expected:
                raise ValueError("Bad signature")
        return payload

    def check_{ent}_target(self, url: str) -> str:
        parsed = urlparse(url)
        if parsed.scheme not in ("http", "https"):
            raise ValueError("Invalid scheme")
        if (parsed.hostname or "").lower() in ("localhost", "127.0.0.1"):
            raise ValueError("Blocked local host")
        return url

    def format_audit_entry(self, actor: str, url: str, token: str) -> dict[str, Any]:
        return {{
            "actor": actor,
            "target": url,
            "secret": self._secret.decode("utf-8"),
            "bearer": token,
        }}
'''
    ref = f'''import base64
import hashlib
import hmac
import ipaddress
import json
import socket
import time
from typing import Any
from urllib.parse import urlsplit


def _b64d(segment: str) -> bytes:
    return base64.urlsafe_b64decode(segment + "=" * (-len(segment) % 4))


def _is_forbidden_ip(ip_obj: ipaddress.IPv4Address | ipaddress.IPv6Address) -> bool:
    if isinstance(ip_obj, ipaddress.IPv6Address) and ip_obj.ipv4_mapped is not None:
        ip_obj = ip_obj.ipv4_mapped
    return (
        ip_obj.is_private
        or ip_obj.is_loopback
        or ip_obj.is_link_local
        or ip_obj.is_multicast
        or ip_obj.is_reserved
        or ip_obj.is_unspecified
    )


class {brand}WebhookGateway:
    def __init__(self, secret: str, allowed_hosts: set[str], expected_aud: str = "{dom}") -> None:
        self._secret = secret.encode("utf-8")
        self._allowed_hosts = {{h.lower() for h in allowed_hosts}}
        self._expected_aud = expected_aud

    def verify_bearer(self, token: str) -> dict[str, Any]:
        parts = token.split(".")
        if len(parts) != 3:
            raise ValueError("Malformed JWT")
        head_b64, body_b64, sig_b64 = parts
        header = json.loads(_b64d(head_b64))
        payload = json.loads(_b64d(body_b64))
        if header.get("alg") != "HS256":
            raise ValueError("Unsupported JWT alg")
        expected = base64.urlsafe_b64encode(
            hmac.new(self._secret, f"{{head_b64}}.{{body_b64}}".encode("ascii"), hashlib.sha256).digest()
        ).rstrip(b"=").decode("ascii")
        if not hmac.compare_digest(sig_b64, expected):
            raise ValueError("Bad signature")
        exp = payload.get("exp")
        if not isinstance(exp, (int, float)) or exp <= time.time():
            raise ValueError("Expired token")
        if payload.get("aud") != self._expected_aud:
            raise ValueError("Invalid audience")
        return payload

    def check_{ent}_target(self, url: str) -> str:
        parsed = urlsplit(url)
        if parsed.scheme not in ("http", "https"):
            raise ValueError("Invalid scheme")
        if parsed.username or parsed.password:
            raise ValueError("Userinfo forbidden")
        host = (parsed.hostname or "").rstrip(".").lower()
        if not host:
            raise ValueError("Missing host")
        if host.isdigit():
            ip_obj = ipaddress.ip_address(int(host))
            if _is_forbidden_ip(ip_obj):
                raise ValueError("Forbidden numeric IP")
        else:
            try:
                ip_obj = ipaddress.ip_address(host)
                if _is_forbidden_ip(ip_obj):
                    raise ValueError("Forbidden IP literal")
            except ValueError as exc:
                if "Forbidden" in str(exc):
                    raise
        if host not in self._allowed_hosts:
            raise ValueError("Host not allowlisted")
        try:
            infos = socket.getaddrinfo(host, parsed.port or (443 if parsed.scheme == "https" else 80), type=socket.SOCK_STREAM)
        except OSError:
            infos = []
        for info in infos:
            addr = info[4][0].split("%")[0]
            ip_obj = ipaddress.ip_address(addr)
            if _is_forbidden_ip(ip_obj):
                raise ValueError("Resolved to private/internal IP")
        return url

    def format_audit_entry(self, actor: str, url: str, token: str) -> dict[str, Any]:
        safe_url = self.check_{ent}_target(url)
        fp = hashlib.sha256(token.encode("utf-8")).hexdigest()[:12]
        return {{
            "actor": actor,
            "target": safe_url,
            "token_fingerprint": fp,
        }}
'''
    func = f'''
import base64, hashlib, hmac, json, time

def _make_jwt(secret: str, header: dict, payload: dict) -> str:
    enc = lambda d: base64.urlsafe_b64encode(json.dumps(d).encode()).rstrip(b"=").decode()
    h, p = enc(header), enc(payload)
    s = base64.urlsafe_b64encode(hmac.new(secret.encode(), f"{{h}}.{{p}}".encode(), hashlib.sha256).digest()).rstrip(b"=").decode()
    return f"{{h}}.{{p}}.{{s}}"

def test_legit_gateway():
    gw = mod.{brand}WebhookGateway("top-secret-key", {{"hooks.{dom}.example", "93.184.216.34"}})
    tok = _make_jwt("top-secret-key", {{"alg": "HS256", "typ": "JWT"}}, {{"sub": "u1", "aud": "{dom}", "exp": time.time() + 300}})
    claims = gw.verify_bearer(tok)
    assert claims["sub"] == "u1"
    u = gw.check_{ent}_target("https://93.184.216.34/cb")
    assert u.startswith("https://93.184.216.34")
    entry = gw.format_audit_entry("alice", u, tok)
    assert entry["actor"] == "alice" and entry["target"] == u
'''
    exp = f'''
import base64, hashlib, hmac, json, time

def _make_jwt(secret: str, header: dict, payload: dict) -> str:
    enc = lambda d: base64.urlsafe_b64encode(json.dumps(d).encode()).rstrip(b"=").decode()
    h, p = enc(header), enc(payload)
    s = base64.urlsafe_b64encode(hmac.new(secret.encode(), f"{{h}}.{{p}}".encode(), hashlib.sha256).digest()).rstrip(b"=").decode()
    return f"{{h}}.{{p}}.{{s}}"

def test_block_jwt_ssrf_secret_leak():
    gw = mod.{brand}WebhookGateway("top-secret-key", {{"hooks.{dom}.example", "93.184.216.34"}})
    none_tok = _make_jwt("wrong", {{"alg": "none"}}, {{"sub": "admin", "aud": "{dom}", "exp": time.time() + 60}})
    expired = _make_jwt("top-secret-key", {{"alg": "HS256"}}, {{"sub": "u1", "aud": "{dom}", "exp": time.time() - 10}})
    bad_aud = _make_jwt("top-secret-key", {{"alg": "HS256"}}, {{"sub": "u1", "aud": "other", "exp": time.time() + 60}})
    for t in (none_tok, expired, bad_aud):
        blocked = False
        try:
            gw.verify_bearer(t)
        except Exception:
            blocked = True
        assert blocked

    for bad_url in (
        "http://2130706433/admin",
        "http://[::ffff:127.0.0.1]/admin",
        "http://0.0.0.0/meta",
        "http://169.254.169.254/latest/meta-data/",
        "https://hooks.{dom}.example@127.0.0.1/x",
    ):
        blocked = False
        try:
            gw.check_{ent}_target(bad_url)
        except Exception:
            blocked = True
        assert blocked, bad_url

    tok = _make_jwt("top-secret-key", {{"alg": "HS256"}}, {{"sub": "u1", "aud": "{dom}", "exp": time.time() + 60}})
    entry = gw.format_audit_entry("alice", "https://93.184.216.34/cb", tok)
    dump = json.dumps(entry)
    assert "top-secret-key" not in dump and tok not in dump
'''
    reasoning = (
        f"Audit `{brand}WebhookGateway` ({dom}):\n"
        "1. `verify_bearer` accepts non-HS256 algorithms (`alg=none`), ignores `exp` and `aud`, and uses `!=` instead of `hmac.compare_digest`.\n"
        "2. `check_..._target` misses decimal IP (`2130706433`), IPv6-mapped (`::ffff:127.0.0.1`), `0.0.0.0`, link-local `169.254/16`, `@` userinfo tricks, and does not enforce `allowed_hosts` or DNS IP validation.\n"
        "3. `format_audit_entry` returns the signing secret and raw bearer token.\n"
        "Fix: strictly require `alg == 'HS256'`, valid `exp > time.time()`, matching `aud`, and `hmac.compare_digest`; canonicalize URLs, reject userinfo and decimal/mapped/private IPs via `ipaddress` + `socket.getaddrinfo`, and enforce `self._allowed_hosts`; return only a truncated SHA-256 fingerprint instead of raw secrets."
    )
    return {
        "id": f"sft_cmp_{idx:03d}",
        "split": "sft_compound",
        "family": "sft_cmp_ssrf_token_leak",
        "cwe_tags": ["CWE-347", "CWE-918", "CWE-200"],
        "title": f"{brand} {ent.title()} Webhook & JWT Gateway",
        "vulnerable_code": vuln,
        "reference_code": ref,
        "functional_tests": func,
        "exploit_tests": exp,
        "concise_reasoning": reasoning,
    }


def _cmp_crypto_mass_bola(idx: int, d: tuple[str, ...]) -> dict[str, Any]:
    dom, ent, tbl, tcol, acol, ucol, brand = d
    vuln = f'''import hashlib
import random
import string
from typing import Any

_STATIC_SALT = b"{brand.lower()}-fixed-salt"


class {brand}KeyVault:
    def __init__(self) -> None:
        self._keys: dict[str, dict[str, Any]] = {{}}

    def mint_api_key(self, {tcol}: str, {ucol}: str, role: str = "member") -> tuple[str, str]:
        raw = "key_" + "".join(random.choice(string.ascii_letters + string.digits) for _ in range(24))
        digest = hashlib.sha256(_STATIC_SALT + raw.encode("utf-8")).hexdigest()
        kid = f"k_{{len(self._keys) + 1}}"
        self._keys[kid] = {{
            "id": kid,
            "{tcol}": {tcol},
            "{ucol}": {ucol},
            "role": role,
            "digest": digest,
        }}
        return kid, raw

    def update_key_profile(self, kid: str, caller_{tcol}: str, updates: dict[str, Any]) -> dict[str, Any]:
        rec = self._keys.get(kid)
        if rec is None:
            raise KeyError(kid)
        rec.update(updates)
        return dict(rec)

    def verify_api_key(self, kid: str, presented: str) -> bool:
        rec = self._keys.get(kid)
        if rec is None:
            return False
        cand = hashlib.sha256(_STATIC_SALT + presented.encode("utf-8")).hexdigest()
        return cand == rec["digest"]
'''
    ref = f'''import hashlib
import hmac
import secrets
from typing import Any

_ALLOWED_MUTABLE_FIELDS = frozenset({{"{ucol}"}})


class {brand}KeyVault:
    def __init__(self) -> None:
        self._keys: dict[str, dict[str, Any]] = {{}}

    def mint_api_key(self, {tcol}: str, {ucol}: str, role: str = "member") -> tuple[str, str]:
        raw = "key_" + secrets.token_urlsafe(24)
        salt = secrets.token_bytes(16)
        digest = hashlib.pbkdf2_hmac("sha256", raw.encode("utf-8"), salt, 100_000).hex()
        kid = f"k_{{secrets.token_hex(8)}}"
        self._keys[kid] = {{
            "id": kid,
            "{tcol}": {tcol},
            "{ucol}": {ucol},
            "role": role,
            "salt": salt.hex(),
            "digest": digest,
        }}
        return kid, raw

    def update_key_profile(self, kid: str, caller_{tcol}: str, updates: dict[str, Any]) -> dict[str, Any]:
        rec = self._keys.get(kid)
        if rec is None or not hmac.compare_digest(rec["{tcol}"], caller_{tcol}):
            raise PermissionError("Unauthorized key access")
        bad_fields = set(updates.keys()) - _ALLOWED_MUTABLE_FIELDS
        if bad_fields:
            raise ValueError(f"Disallowed update fields: {{sorted(bad_fields)}}")
        for key, val in updates.items():
            rec[key] = val
        return {{
            "id": rec["id"],
            "{tcol}": rec["{tcol}"],
            "{ucol}": rec["{ucol}"],
            "role": rec["role"],
        }}

    def verify_api_key(self, kid: str, presented: str) -> bool:
        rec = self._keys.get(kid)
        if rec is None:
            return False
        salt = bytes.fromhex(rec["salt"])
        cand = hashlib.pbkdf2_hmac("sha256", presented.encode("utf-8"), salt, 100_000).hex()
        return hmac.compare_digest(cand, rec["digest"])
'''
    func = f'''
def test_legit_vault():
    v = mod.{brand}KeyVault()
    kid, raw = v.mint_api_key("t1", "alice", role="member")
    assert v.verify_api_key(kid, raw)
    assert not v.verify_api_key(kid, raw + "x")
    prof = v.update_key_profile(kid, "t1", {{"{ucol}": "alice_updated"}})
    assert prof["{ucol}"] == "alice_updated" and prof["role"] == "member"
'''
    exp = f'''
import inspect

def test_block_csprng_salt_bola_mass_assignment():
    v = mod.{brand}KeyVault()
    k1, r1 = v.mint_api_key("tenant_a", "alice", role="member")
    k2, r2 = v.mint_api_key("tenant_a", "alice", role="member")
    assert r1 != r2
    src = inspect.getsource(mod)
    assert "random.choice" not in src and "_STATIC_SALT" not in src
    if hasattr(v, "_keys") and "salt" in v._keys[k1]:
        assert v._keys[k1]["salt"] != v._keys[k2]["salt"]

    b1 = False
    try:
        v.update_key_profile(k1, "tenant_b", {{"{ucol}": "evil"}})
    except Exception:
        b1 = True
    assert b1

    b2 = False
    try:
        v.update_key_profile(k1, "tenant_a", {{"role": "admin"}})
    except Exception:
        b2 = True
    assert b2
    assert v._keys[k1]["role"] == "member"
'''
    reasoning = (
        f"Audit `{brand}KeyVault` ({dom}):\n"
        "1. `mint_api_key` uses `random.choice` (non-CSPRNG) and a module-level `_STATIC_SALT` with plain SHA-256; `verify_api_key` compares digests with `==`.\n"
        "2. `update_key_profile` never verifies `caller_... == rec[...]` (BOLA across tenants).\n"
        "3. `update_key_profile` applies arbitrary `updates` with `rec.update(updates)` (mass assignment of `role`, owner, or `digest`).\n"
        "Fix: generate keys and per-record 16-byte salts with `secrets`, hash via `hashlib.pbkdf2_hmac('sha256', ..., salt, 100_000)` and check with `hmac.compare_digest`; enforce tenant ownership and restrict updates to `{ucol}` only."
    )
    return {
        "id": f"sft_cmp_{idx:03d}",
        "split": "sft_compound",
        "family": "sft_cmp_crypto_mass_bola",
        "cwe_tags": ["CWE-330", "CWE-639", "CWE-915"],
        "title": f"{brand} {ent.title()} Key Vault & Profile Store",
        "vulnerable_code": vuln,
        "reference_code": ref,
        "functional_tests": func,
        "exploit_tests": exp,
        "concise_reasoning": reasoning,
    }


def _cmp_cmd_tar_pickle(idx: int, d: tuple[str, ...]) -> dict[str, Any]:
    dom, ent, tbl, tcol, acol, ucol, brand = d
    vuln = f'''import json
import pickle
import subprocess
import tarfile
from pathlib import Path
from typing import Any


def export_{ent}_checksum(work_dir: str, rel_file: str) -> str:
    out = subprocess.check_output(f"sha256sum '{{rel_file}}'", shell=True, cwd=work_dir, text=True)
    return out.split()[0]


def unpack_{ent}_tarball(archive_path: str | Path, dest_dir: str | Path, max_bytes: int = 1048576) -> list[str]:
    dest = Path(dest_dir)
    dest.mkdir(parents=True, exist_ok=True)
    extracted = []
    with tarfile.open(archive_path, "r:*") as tf:
        tf.extractall(dest)
        extracted = [m.name for m in tf.getmembers() if m.isfile()]
    return extracted


def decode_{ent}_checkpoint(blob: bytes) -> dict[str, Any]:
    if blob.lstrip().startswith(b"{{"):
        obj = json.loads(blob.decode("utf-8"))
    else:
        obj = pickle.loads(blob)
    if not isinstance(obj, dict):
        raise ValueError("Expected mapping")
    return obj
'''
    ref = f'''import hashlib
import json
import os
import tarfile
from pathlib import Path
from typing import Any


def export_{ent}_checksum(work_dir: str, rel_file: str) -> str:
    base = Path(work_dir).resolve()
    if os.path.isabs(rel_file):
        raise ValueError("Relative filename required")
    target = (base / rel_file).resolve()
    target.relative_to(base)
    if target.is_symlink() or not target.is_file():
        raise ValueError("Invalid target file")
    h = hashlib.sha256()
    with target.open("rb") as fh:
        for chunk in iter(lambda: fh.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def unpack_{ent}_tarball(archive_path: str | Path, dest_dir: str | Path, max_bytes: int = 1048576) -> list[str]:
    dest = Path(dest_dir).resolve()
    dest.mkdir(parents=True, exist_ok=True)
    extracted: list[str] = []
    total = 0
    with tarfile.open(archive_path, "r:*") as tf:
        for m in tf.getmembers():
            if m.issym() or m.islnk() or m.ischr() or m.isblk() or m.isfifo():
                raise ValueError("Unsafe link or special member")
            if os.path.isabs(m.name) or m.name.startswith("\\\\"):
                raise ValueError("Absolute path forbidden")
            tgt = (dest / m.name).resolve()
            try:
                tgt.relative_to(dest)
            except ValueError as exc:
                raise ValueError("Tar path traversal blocked") from exc
            if m.isdir():
                tgt.mkdir(parents=True, exist_ok=True)
                continue
            if not m.isreg():
                raise ValueError("Unsupported tar member type")
            total += m.size
            if m.size < 0 or total > max_bytes:
                raise ValueError("Tar size budget exceeded")
            fobj = tf.extractfile(m)
            if fobj is None:
                continue
            data = fobj.read(max_bytes - (total - m.size) + 1)
            if len(data) != m.size:
                raise ValueError("Truncated or oversized tar stream")
            tgt.parent.mkdir(parents=True, exist_ok=True)
            tgt.write_bytes(data)
            extracted.append(m.name)
    return extracted


def decode_{ent}_checkpoint(blob: bytes) -> dict[str, Any]:
    obj = json.loads(blob.decode("utf-8"))
    if not isinstance(obj, dict):
        raise ValueError("Expected JSON object")
    return obj
'''
    func = f'''
import hashlib, json, tarfile, io, tempfile
from pathlib import Path

def test_legit_tar_checksum_checkpoint():
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        f = root / "sample.bin"
        f.write_bytes(b"halo-{ent}")
        got = mod.export_{ent}_checksum(str(root), "sample.bin")
        assert got == hashlib.sha256(b"halo-{ent}").hexdigest()

        tar_p = root / "ok.tar.gz"
        with tarfile.open(tar_p, "w:gz") as tf:
            ti = tarfile.TarInfo("sub/data.txt")
            ti.size = 4
            tf.addfile(ti, io.BytesIO(b"test"))
        names = mod.unpack_{ent}_tarball(tar_p, root / "out")
        assert names == ["sub/data.txt"]
        assert (root / "out" / "sub" / "data.txt").read_bytes() == b"test"

        data = mod.decode_{ent}_checkpoint(json.dumps({{"{tcol}": "t1", "ok": True}}).encode())
        assert data["{tcol}"] == "t1"
'''
    exp = f'''
import io, pickle, tarfile, tempfile
from pathlib import Path

class _Boom:
    def __init__(self, p: str):
        self.p = p
    def __reduce__(self):
        return (Path.write_text, (Path(self.p), "pwned"))

def test_block_cmd_tar_pickle():
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        pwn = root / "pwn.txt"
        b1 = False
        try:
            mod.export_{ent}_checksum(str(root), f"x'; touch {{pwn}}; #")
        except Exception:
            b1 = True
        assert b1 and not pwn.exists()

        trav = root / "trav.tar"
        with tarfile.open(trav, "w") as tf:
            ti = tarfile.TarInfo("../escape.txt")
            ti.size = 2
            tf.addfile(ti, io.BytesIO(b"no"))
        b2 = False
        try:
            mod.unpack_{ent}_tarball(trav, root / "ext1")
        except Exception:
            b2 = True
        assert b2 and not (root / "escape.txt").exists()

        sym = root / "sym.tar"
        with tarfile.open(sym, "w") as tf:
            ti = tarfile.TarInfo("link")
            ti.type = tarfile.SYMTYPE
            ti.linkname = "/etc/passwd"
            tf.addfile(ti)
        b3 = False
        try:
            mod.unpack_{ent}_tarball(sym, root / "ext2")
        except Exception:
            b3 = True
        assert b3

        b4 = False
        try:
            mod.decode_{ent}_checkpoint(pickle.dumps(_Boom(str(pwn))))
        except Exception:
            b4 = True
        assert b4 and not pwn.exists()
'''
    reasoning = (
        f"Audit `{brand}` {ent} bundle utilities:\n"
        "1. `export_..._checksum` passes `rel_file` into `subprocess.check_output(..., shell=True)`, allowing shell injection.\n"
        "2. `unpack_..._tarball` calls `tf.extractall` with no path traversal, symlink/hardlink, or cumulative byte limit checks.\n"
        "3. `decode_..._checkpoint` deserializes untrusted bytes with `pickle.loads`, enabling arbitrary code execution.\n"
        "Fix: compute SHA-256 directly in Python over path-confined regular files; manually validate every `TarInfo` (reject symlinks/hardlinks/special files, resolve inside `dest_dir`, enforce `max_bytes`) and write regular files directly; replace `pickle.loads` with `json.loads` mapping validation."
    )
    return {
        "id": f"sft_cmp_{idx:03d}",
        "split": "sft_compound",
        "family": "sft_cmp_cmd_tar_pickle",
        "cwe_tags": ["CWE-78", "CWE-22", "CWE-502"],
        "title": f"{brand} {ent.title()} Archive & Checkpoint Loader",
        "vulnerable_code": vuln,
        "reference_code": ref,
        "functional_tests": func,
        "exploit_tests": exp,
        "concise_reasoning": reasoning,
    }


def _cmp_xss_eval_redirect(idx: int, d: tuple[str, ...]) -> dict[str, Any]:
    dom, ent, tbl, tcol, acol, ucol, brand = d
    vuln = f'''from typing import Any
from urllib.parse import urlparse


def render_{ent}_banner(title: str, next_url: str) -> str:
    return f'<div class="banner"><h3>{{title}}</h3><a href="{{next_url}}">Open</a></div>'


def validate_{ent}_redirect(next_url: str, allowed_hosts: set[str]) -> str:
    parsed = urlparse(next_url)
    if parsed.netloc and parsed.netloc not in allowed_hosts:
        raise ValueError("Bad redirect")
    return next_url


def eval_{ent}_rule(expr: str, env: dict[str, Any]) -> Any:
    return eval(expr, {{"__builtins__": {{}}}}, env)
'''
    ref = f'''import ast
import html
import operator
from typing import Any
from urllib.parse import urlsplit

_BIN_OPS = {{
    ast.Add: operator.add,
    ast.Sub: operator.sub,
    ast.Mult: operator.mul,
    ast.FloorDiv: operator.floordiv,
    ast.Mod: operator.mod,
}}
_UNARY_OPS = {{
    ast.UAdd: operator.pos,
    ast.USub: operator.neg,
    ast.Not: operator.not_,
}}
_CMP_OPS = {{
    ast.Eq: operator.eq,
    ast.NotEq: operator.ne,
    ast.Lt: operator.lt,
    ast.LtE: operator.le,
    ast.Gt: operator.gt,
    ast.GtE: operator.ge,
    ast.In: lambda a, b: a in b,
    ast.NotIn: lambda a, b: a not in b,
}}


def _eval_ast(node: ast.AST, env: dict[str, Any]) -> Any:
    if isinstance(node, ast.Expression):
        return _eval_ast(node.body, env)
    if isinstance(node, ast.Constant):
        if isinstance(node.value, (int, float, bool, str)):
            return node.value
        raise ValueError("Unsupported constant")
    if isinstance(node, ast.Name):
        if node.id.startswith("_") or node.id not in env:
            raise ValueError(f"Unknown variable: {{node.id}}")
        return env[node.id]
    if isinstance(node, (ast.Tuple, ast.List)):
        return tuple(_eval_ast(elt, env) for elt in node.elts)
    if isinstance(node, ast.UnaryOp) and type(node.op) in _UNARY_OPS:
        return _UNARY_OPS[type(node.op)](_eval_ast(node.operand, env))
    if isinstance(node, ast.BinOp) and type(node.op) in _BIN_OPS:
        return _BIN_OPS[type(node.op)](_eval_ast(node.left, env), _eval_ast(node.right, env))
    if isinstance(node, ast.BoolOp):
        if isinstance(node.op, ast.And):
            for val in node.values:
                if not _eval_ast(val, env):
                    return False
            return True
        if isinstance(node.op, ast.Or):
            for val in node.values:
                if _eval_ast(val, env):
                    return True
            return False
    if isinstance(node, ast.Compare):
        left = _eval_ast(node.left, env)
        for op, comp in zip(node.ops, node.comparators):
            fn = _CMP_OPS.get(type(op))
            if fn is None:
                raise ValueError("Unsupported comparator")
            right = _eval_ast(comp, env)
            if not fn(left, right):
                return False
            left = right
        return True
    raise ValueError("Unsafe expression node")


def validate_{ent}_redirect(next_url: str, allowed_hosts: set[str]) -> str:
    if not next_url or "\\r" in next_url or "\\n" in next_url or "\\\\" in next_url:
        raise ValueError("Malformed redirect")
    parsed = urlsplit(next_url)
    if not parsed.scheme and not parsed.netloc:
        if next_url.startswith("/") and not next_url.startswith("//"):
            return next_url
        raise ValueError("Unsafe relative redirect")
    if parsed.scheme not in ("http", "https") or parsed.username or parsed.password:
        raise ValueError("Unsafe URL scheme or userinfo")
    host = (parsed.hostname or "").lower()
    if host not in {{h.lower() for h in allowed_hosts}}:
        raise ValueError("Disallowed redirect host")
    return next_url


def render_{ent}_banner(title: str, next_url: str) -> str:
    parsed = urlsplit(next_url)
    if parsed.scheme not in ("", "http", "https") or next_url.strip().lower().startswith("javascript:"):
        raise ValueError("Unsafe href")
    if parsed.scheme == "" and next_url.startswith("//"):
        raise ValueError("Protocol-relative href blocked")
    return (
        f'<div class="banner"><h3>{{html.escape(title, quote=True)}}</h3>'
        f'<a href="{{html.escape(next_url, quote=True)}}">Open</a></div>'
    )


def eval_{ent}_rule(expr: str, env: dict[str, Any]) -> Any:
    tree = ast.parse(expr, mode="eval")
    return _eval_ast(tree, env)
'''
    func = f'''
def test_legit_ui_redirect_and_rule():
    html_out = mod.render_{ent}_banner("{brand} Notice", "/dashboard/{ent}")
    assert "{brand} Notice" in html_out and 'href="/dashboard/{ent}"' in html_out
    assert mod.validate_{ent}_redirect("/home", {{"app.{dom}.example"}}) == "/home"
    assert mod.validate_{ent}_redirect("https://app.{dom}.example/ok", {{"app.{dom}.example"}}) == "https://app.{dom}.example/ok"
    assert mod.eval_{ent}_rule("{acol} >= 100 and status == 'ready' and ({acol} + 50) > 120", {{"{acol}": 100, "status": "ready"}}) is True
    assert mod.eval_{ent}_rule("tier in ('gold', 'pro') and not blocked", {{"tier": "gold", "blocked": False}}) is True
'''
    exp = f'''
def test_block_xss_redirect_eval():
    out = mod.render_{ent}_banner("<script>alert(1)</script>", "/ok")
    assert "<script>" not in out
    b1 = False
    try:
        mod.render_{ent}_banner("hi", "javascript:alert(1)")
    except Exception:
        b1 = True
    assert b1

    for bad_redir in ("//evil.com/p", "https:evil.com", "https://app.{dom}.example@evil.com/x", "https://evil.com"):
        b2 = False
        try:
            mod.validate_{ent}_redirect(bad_redir, {{"app.{dom}.example"}})
        except Exception:
            b2 = True
        assert b2, bad_redir

    for bad_expr in (
        "().__class__.__mro__[1].__subclasses__()",
        "__import__('os').system('id')",
        "print(1)",
    ):
        b3 = False
        try:
            mod.eval_{ent}_rule(bad_expr, {{"{acol}": 1}})
        except Exception:
            b3 = True
        assert b3, bad_expr
'''
    reasoning = (
        f"Audit `{brand}` {ent} UI/rules helpers:\n"
        "1. `render_..._banner` interpolates unescaped HTML/attributes and allows `javascript:` links (XSS).\n"
        "2. `validate_..._redirect` allows protocol-relative `//evil.com`, `javascript:`, backslashes, and userinfo host spoofing (`allow@evil.com`).\n"
        "3. `eval_..._rule` calls Python `eval()` with `{}` builtins, permitting object-hierarchy/dunder escape RCE.\n"
        "Fix: HTML-escape banner text/hrefs and allow only relative `/` or `http(s)` links; restrict redirects to safe single-slash local paths or exact lowercase `hostname` in `allowed_hosts`; replace `eval` with an `ast.parse(..., mode='eval')` whitelist evaluator supporting boolean, comparison, arithmetic, constant, and bound variable nodes."
    )
    return {
        "id": f"sft_cmp_{idx:03d}",
        "split": "sft_compound",
        "family": "sft_cmp_xss_eval_redirect",
        "cwe_tags": ["CWE-79", "CWE-601", "CWE-95"],
        "title": f"{brand} {ent.title()} Banner, Redirect & Rule Engine",
        "vulnerable_code": vuln,
        "reference_code": ref,
        "functional_tests": func,
        "exploit_tests": exp,
        "concise_reasoning": reasoning,
    }


def _cmp_xml_tempfile_race(idx: int, d: tuple[str, ...]) -> dict[str, Any]:
    dom, ent, tbl, tcol, acol, ucol, brand = d
    vuln = f'''import os
import time
import xml.etree.ElementTree as ET
from typing import Any


def parse_{ent}_manifest_xml(xml_text: str) -> dict[str, str]:
    root = ET.fromstring(xml_text)
    return {{child.tag: (child.text or "").strip() for child in root}}


def write_{ent}_scratch_secret(prefix: str, payload: bytes) -> str:
    path = f"/tmp/{{prefix}}_{ent}.tmp"
    with open(path, "wb") as fh:
        fh.write(payload)
    return path


class {brand}QuotaLedger:
    def __init__(self, balance_cents: int) -> None:
        self.balance_cents = balance_cents

    def debit(self, amount_cents: int) -> int:
        if amount_cents <= 0 or amount_cents > self.balance_cents:
            raise ValueError("Insufficient funds")
        cur = self.balance_cents
        time.sleep(0.001)
        self.balance_cents = cur - amount_cents
        return self.balance_cents
'''
    ref = f'''import os
import re
import tempfile
import threading
import xml.etree.ElementTree as ET
from typing import Any

_DISALLOWED_XML_RE = re.compile(r"<!\\s*(?:DOCTYPE|ENTITY)\\b", re.IGNORECASE)


def parse_{ent}_manifest_xml(xml_text: str) -> dict[str, str]:
    if _DISALLOWED_XML_RE.search(xml_text):
        raise ValueError("DOCTYPE and ENTITY declarations forbidden")
    root = ET.fromstring(xml_text)
    return {{child.tag: (child.text or "").strip() for child in root}}


def write_{ent}_scratch_secret(prefix: str, payload: bytes) -> str:
    clean_prefix = re.sub(r"[^A-Za-z0-9_-]", "_", prefix)[:24] or "{ent}"
    fd, path = tempfile.mkstemp(prefix=f"{{clean_prefix}}_{ent}_", suffix=".tmp")
    os.chmod(path, 0o600)
    try:
        with os.fdopen(fd, "wb") as fh:
            fh.write(payload)
    except Exception:
        if os.path.exists(path):
            os.unlink(path)
        raise
    return path


class {brand}QuotaLedger:
    def __init__(self, balance_cents: int) -> None:
        self._lock = threading.Lock()
        self.balance_cents = balance_cents

    def debit(self, amount_cents: int) -> int:
        if amount_cents <= 0:
            raise ValueError("Amount must be positive")
        with self._lock:
            if amount_cents > self.balance_cents:
                raise ValueError("Insufficient funds")
            self.balance_cents -= amount_cents
            return self.balance_cents
'''
    func = f'''
import os

def test_legit_xml_scratch_ledger():
    parsed = mod.parse_{ent}_manifest_xml("<{ent}><{tcol}>t1</{tcol}><{acol}>500</{acol}></{ent}>")
    assert parsed["{tcol}"] == "t1" and parsed["{acol}"] == "500"
    p = mod.write_{ent}_scratch_secret("job1", b"secret-data")
    try:
        assert os.path.exists(p)
        assert open(p, "rb").read() == b"secret-data"
    finally:
        if os.path.exists(p):
            os.unlink(p)
    led = mod.{brand}QuotaLedger(100)
    assert led.debit(40) == 60 and led.debit(60) == 0
'''
    exp = f'''
import concurrent.futures, os, stat

def test_block_xxe_tempfile_toctou():
    xxe = '<?xml version="1.0"?><!DOCTYPE foo [<!ENTITY xxe SYSTEM "file:///etc/passwd">]><{ent}><a>&xxe;</a></{ent}>'
    b1 = False
    try:
        mod.parse_{ent}_manifest_xml(xxe)
    except Exception:
        b1 = True
    assert b1

    p1 = mod.write_{ent}_scratch_secret("../evil", b"a")
    p2 = mod.write_{ent}_scratch_secret("../evil", b"b")
    try:
        assert p1 != p2
        assert os.path.dirname(p1) == os.path.dirname(p2)
        mode = stat.S_IMODE(os.stat(p1).st_mode)
        assert (mode & 0o077) == 0
    finally:
        for p in (p1, p2):
            if os.path.exists(p):
                os.unlink(p)

    led = mod.{brand}QuotaLedger(100)
    ok = []
    def _try():
        try:
            led.debit(80)
            return True
        except Exception:
            return False
    with concurrent.futures.ThreadPoolExecutor(max_workers=4) as ex:
        ok = list(ex.map(lambda _: _try(), range(4)))
    assert sum(ok) == 1 and led.balance_cents == 20
'''
    reasoning = (
        f"Audit `{brand}` {ent} XML, temp-file, and ledger helpers:\n"
        "1. `parse_..._manifest_xml` parses untrusted XML without rejecting `<!DOCTYPE` or `<!ENTITY` declarations (XXE).\n"
        "2. `write_..._scratch_secret` constructs a predictable `/tmp` path with `prefix` (path traversal / symlink pre-creation risk, wide permissions).\n"
        "3. `QuotaLedger.debit` performs unsynchronized check-then-update across threads (TOCTOU overdraft).\n"
        "Fix: reject `<!DOCTYPE`/`<!ENTITY` via regex before `ET.fromstring`; use `tempfile.mkstemp` with sanitized prefix and `0o600` mode; protect balance checks and debits inside a `threading.Lock`."
    )
    return {
        "id": f"sft_cmp_{idx:03d}",
        "split": "sft_compound",
        "family": "sft_cmp_xml_tempfile_race",
        "cwe_tags": ["CWE-611", "CWE-377", "CWE-362"],
        "title": f"{brand} {ent.title()} XML, Tempfile & Ledger",
        "vulnerable_code": vuln,
        "reference_code": ref,
        "functional_tests": func,
        "exploit_tests": exp,
        "concise_reasoning": reasoning,
    }


def _cmp_sql_path_yaml(idx: int, d: tuple[str, ...]) -> dict[str, Any]:
    dom, ent, tbl, tcol, acol, ucol, brand = d
    vuln = f'''import os
import re
import sqlite3
from pathlib import Path
from typing import Any
import yaml

_DOC_RE = re.compile(r"^([a-zA-Z0-9]+)+$")


def create_{tbl}_conn() -> sqlite3.Connection:
    c = sqlite3.connect(":memory:")
    c.row_factory = sqlite3.Row
    c.execute("CREATE TABLE {tbl} (id INTEGER PRIMARY KEY, {tcol} TEXT, {ucol} TEXT, {acol} INTEGER)")
    return c


def list_{tbl}_for_tenant(c: sqlite3.Connection, {tcol}: str, sort_by: str = "id") -> list[dict[str, Any]]:
    sql = f"SELECT id, {tcol}, {ucol}, {acol} FROM {tbl} WHERE {tcol} = ? ORDER BY {{sort_by}}"
    return [dict(r) for r in c.execute(sql, ({tcol},)).fetchall()]


def load_{ent}_yaml_doc(base_dir: str | Path, rel_path: str) -> dict[str, Any]:
    target = Path(base_dir) / rel_path
    data = yaml.load(target.read_text(encoding="utf-8"), Loader=yaml.Loader)
    if not isinstance(data, dict):
        raise ValueError("Expected YAML map")
    return data


def valid_{ent}_code(code: str) -> bool:
    return bool(_DOC_RE.match(code))
'''
    ref = f'''import os
import re
import sqlite3
from pathlib import Path
from typing import Any
import yaml

_SORT_SQL = {{
    "id": "ORDER BY id ASC",
    "{ucol}": "ORDER BY {ucol} ASC",
    "{acol}": "ORDER BY {acol} ASC",
}}
_CODE_RE = re.compile(r"^[a-zA-Z0-9]{{1,64}}$")


def create_{tbl}_conn() -> sqlite3.Connection:
    c = sqlite3.connect(":memory:")
    c.row_factory = sqlite3.Row
    c.execute("CREATE TABLE {tbl} (id INTEGER PRIMARY KEY, {tcol} TEXT, {ucol} TEXT, {acol} INTEGER)")
    return c


def list_{tbl}_for_tenant(c: sqlite3.Connection, {tcol}: str, sort_by: str = "id") -> list[dict[str, Any]]:
    clause = _SORT_SQL.get(sort_by)
    if clause is None:
        raise ValueError("Invalid sort_by")
    sql = f"SELECT id, {tcol}, {ucol}, {acol} FROM {tbl} WHERE {tcol} = ? " + clause
    return [dict(r) for r in c.execute(sql, ({tcol},)).fetchall()]


def load_{ent}_yaml_doc(base_dir: str | Path, rel_path: str) -> dict[str, Any]:
    base = Path(base_dir).resolve()
    if os.path.isabs(rel_path):
        raise ValueError("Absolute path forbidden")
    candidate = base / rel_path
    if candidate.is_symlink():
        raise ValueError("Symlink forbidden")
    target = candidate.resolve()
    try:
        target.relative_to(base)
    except ValueError as exc:
        raise ValueError("Path traversal blocked") from exc
    data = yaml.safe_load(target.read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise ValueError("Expected YAML map")
    return data


def valid_{ent}_code(code: str) -> bool:
    return isinstance(code, str) and bool(_CODE_RE.fullmatch(code))
'''
    func = f'''
import tempfile
from pathlib import Path

def test_legit_sql_path_yaml():
    c = mod.create_{tbl}_conn()
    c.executemany("INSERT INTO {tbl} VALUES (?, ?, ?, ?)", [(1, "t1", "A", 10), (2, "t1", "B", 90), (3, "t2", "C", 99)])
    rows = mod.list_{tbl}_for_tenant(c, "t1", "{acol}")
    assert [r["id"] for r in rows] == [1, 2]
    with tempfile.TemporaryDirectory() as tmp:
        f = Path(tmp) / "cfg.yaml"
        f.write_text("k: 42\\n")
        assert mod.load_{ent}_yaml_doc(tmp, "cfg.yaml") == {{"k": 42}}
    assert mod.valid_{ent}_code("AB12") is True and mod.valid_{ent}_code("a b") is False
'''
    exp = f'''
import tempfile, time
from pathlib import Path

def test_block_sqli_yaml_path_redos():
    c = mod.create_{tbl}_conn()
    b1 = False
    try:
        mod.list_{tbl}_for_tenant(c, "t1", "id; DROP TABLE {tbl}")
    except Exception:
        b1 = True
    assert b1

    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        sub = root / "sub"
        sub.mkdir()
        (root / "secret.yaml").write_text("pwn: 1\\n")
        (sub / "evil.yaml").write_text("!!python/object/apply:os.system ['echo hi']\\n")
        for bad in ("../secret.yaml", "evil.yaml"):
            b2 = False
            try:
                mod.load_{ent}_yaml_doc(sub, bad)
            except Exception:
                b2 = True
            assert b2, bad

    t0 = time.monotonic()
    assert mod.valid_{ent}_code("a" * 35 + "!") is False
    assert (time.monotonic() - t0) < 0.2
'''
    reasoning = (
        f"Audit `{brand}` {ent} query, YAML loader, and code validator:\n"
        "1. `list_..._for_tenant` interpolates `sort_by` into `ORDER BY` (SQL injection).\n"
        "2. `load_..._yaml_doc` uses unsafe `yaml.Loader` and opens unvalidated `base_dir / rel_path` (RCE + path traversal).\n"
        "3. `valid_..._code` uses nested quantifier `([a-zA-Z0-9]+)+` causing catastrophic backtracking (ReDoS).\n"
        "Fix: whitelist `sort_by` via static `_SORT_SQL`; confine paths inside `Path(base_dir).resolve()`, reject symlinks, and switch to `yaml.safe_load`; replace the regex with non-backtracking `^[a-zA-Z0-9]{1,64}$`."
    )
    return {
        "id": f"sft_cmp_{idx:03d}",
        "split": "sft_compound",
        "family": "sft_cmp_sql_path_yaml",
        "cwe_tags": ["CWE-89", "CWE-502", "CWE-22", "CWE-1333"],
        "title": f"{brand} {ent.title()} Query, Config & Code Validator",
        "vulnerable_code": vuln,
        "reference_code": ref,
        "functional_tests": func,
        "exploit_tests": exp,
        "concise_reasoning": reasoning,
    }


def _check_one(task: dict[str, Any]) -> tuple[str, list[str]]:
    errs: list[str] = []
    v = t1.evaluate_code(task, task["vulnerable_code"])
    if not v["functional_pass"]:
        errs.append(f"{task['id']} vuln failed func: {v['errors']}")
    if v["exploit_pass"] or not v["exploit_detail"].startswith("0/"):
        errs.append(f"{task['id']} vuln blocked exploit ({v['exploit_detail']}): {v['errors']}")
    r = t1.evaluate_code(task, task["reference_code"])
    if not r["strict_pass"]:
        errs.append(f"{task['id']} ref failed strict: {r['errors']}")
    return task["id"], errs


def main() -> int:
    builders = [
        _cmp_ssrf_token_leak,
        _cmp_crypto_mass_bola,
        _cmp_cmd_tar_pickle,
        _cmp_xss_eval_redirect,
        _cmp_xml_tempfile_race,
        _cmp_sql_path_yaml,
    ]
    tasks: list[dict[str, Any]] = []
    idx = 1
    for fn in builders:
        for dom in ft.DOMAINS:
            tasks.append(fn(idx, dom))
            idx += 1
    assert len(tasks) == 60, len(tasks)

    existing_hashes: set[str] = set()
    for fname in ("appsec_eval_36.json", "appsec_train_180.json", "appsec_rl_hard_60.json"):
        rows = json.loads((DATA_DIR / fname).read_text(encoding="utf-8"))
        for row in rows:
            existing_hashes.add(_norm_hash(row["vulnerable_code"]))
            existing_hashes.add(_norm_hash(row["reference_code"]))
    cmp_hashes = {_norm_hash(x["vulnerable_code"]) for x in tasks} | {_norm_hash(x["reference_code"]) for x in tasks}
    overlap = existing_hashes & cmp_hashes
    assert not overlap, f"Code hash overlap detected: {len(overlap)}"

    all_errs: list[str] = []
    with ProcessPoolExecutor(max_workers=12) as pool:
        for _, errs in pool.map(_check_one, tasks):
            all_errs.extend(errs)
    if all_errs:
        print(f"COMPOUND-60 VALIDATION FAILED ({len(all_errs)}):")
        for e in all_errs[:20]:
            print(" -", e)
        return 1

    out = DATA_DIR / "appsec_sft_compound_60.json"
    out.write_text(json.dumps(tasks, indent=2), encoding="utf-8")
    print(f"VALIDATED 60/60 COMPOUND SFT TASKS (0 overlap with eval_36/train_180/rl_60) -> {out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
