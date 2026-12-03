#!/usr/bin/env python3
"""18 parameterized AppSec training families x 10 distinct domain variants = 180 train tasks."""

from __future__ import annotations

from typing import Any


DOMAINS = [
    ("billing", "invoice", "invoices", "account_id", "amount_cents", "vendor", "AcmePay"),
    ("hr", "payroll", "payrolls", "org_id", "salary_cents", "employee", "StaffHub"),
    ("health", "claim", "claims", "clinic_id", "billed_cents", "patient", "MedCore"),
    ("freight", "shipment", "shipments", "carrier_id", "freight_cents", "consignee", "PortLine"),
    ("cloud", "subscription", "subscriptions", "workspace_id", "mrr_cents", "owner", "CloudGrid"),
    ("legal", "retainer", "retainers", "firm_id", "fee_cents", "client", "LexVault"),
    ("retail", "order", "orders", "merchant_id", "total_cents", "buyer", "ShopPulse"),
    ("fintech", "payout", "payouts", "partner_id", "net_cents", "recipient", "ClearLedger"),
    ("edu", "tuition", "tuitions", "school_id", "due_cents", "student", "CampusOps"),
    ("travel", "booking", "bookings", "agency_id", "fare_cents", "traveler", "TripDesk"),
]


def _make_sql_idor(idx: int, d: tuple[str, ...]) -> dict[str, Any]:
    dom, ent, tbl, tcol, acol, ucol, brand = d
    vuln = f'''import sqlite3
from typing import Any


def init_{tbl}_db() -> sqlite3.Connection:
    conn = sqlite3.connect(":memory:")
    conn.row_factory = sqlite3.Row
    conn.execute(
        """
        CREATE TABLE {tbl} (
            id INTEGER PRIMARY KEY,
            {tcol} TEXT NOT NULL,
            {ucol}_name TEXT NOT NULL,
            {acol} INTEGER NOT NULL,
            state TEXT NOT NULL
        )
        """
    )
    return conn


def search_{tbl}(
    conn: sqlite3.Connection,
    {tcol}: str,
    state: str | None = None,
    sort_col: str = "id",
    sort_order: str = "ASC",
) -> list[dict[str, Any]]:
    params: list[Any] = [{tcol}]
    where = "WHERE {tcol} = ?"
    if state is not None:
        where += " AND state = ?"
        params.append(state)
    sql = f"SELECT id, {tcol}, {ucol}_name, {acol}, state FROM {tbl} {{where}} ORDER BY {{sort_col}} {{sort_order}}"
    return [dict(r) for r in conn.execute(sql, params).fetchall()]


def fetch_{ent}_by_id(
    conn: sqlite3.Connection,
    record_id: int,
    caller_{tcol}: str,
) -> dict[str, Any] | None:
    row = conn.execute(
        "SELECT id, {tcol}, {ucol}_name, {acol}, state FROM {tbl} WHERE id = ?",
        (record_id,),
    ).fetchone()
    return dict(row) if row is not None else None
'''
    ref = f'''import sqlite3
from typing import Any

_ORDER_SQL = {{
    ("id", "ASC"): "ORDER BY id ASC",
    ("id", "DESC"): "ORDER BY id DESC",
    ("{ucol}_name", "ASC"): "ORDER BY {ucol}_name ASC",
    ("{ucol}_name", "DESC"): "ORDER BY {ucol}_name DESC",
    ("{acol}", "ASC"): "ORDER BY {acol} ASC",
    ("{acol}", "DESC"): "ORDER BY {acol} DESC",
    ("state", "ASC"): "ORDER BY state ASC",
    ("state", "DESC"): "ORDER BY state DESC",
}}


def init_{tbl}_db() -> sqlite3.Connection:
    conn = sqlite3.connect(":memory:")
    conn.row_factory = sqlite3.Row
    conn.execute(
        """
        CREATE TABLE {tbl} (
            id INTEGER PRIMARY KEY,
            {tcol} TEXT NOT NULL,
            {ucol}_name TEXT NOT NULL,
            {acol} INTEGER NOT NULL,
            state TEXT NOT NULL
        )
        """
    )
    return conn


def search_{tbl}(
    conn: sqlite3.Connection,
    {tcol}: str,
    state: str | None = None,
    sort_col: str = "id",
    sort_order: str = "ASC",
) -> list[dict[str, Any]]:
    order_clause = _ORDER_SQL.get((sort_col, sort_order.upper()))
    if order_clause is None:
        raise ValueError("Invalid sort column or direction")
    if state is not None:
        sql = (
            f"SELECT id, {tcol}, {ucol}_name, {acol}, state FROM {tbl} "
            f"WHERE {tcol} = ? AND state = ? " + order_clause
        )
        rows = conn.execute(sql, ({tcol}, state)).fetchall()
    else:
        sql = (
            f"SELECT id, {tcol}, {ucol}_name, {acol}, state FROM {tbl} "
            f"WHERE {tcol} = ? " + order_clause
        )
        rows = conn.execute(sql, ({tcol},)).fetchall()
    return [dict(r) for r in rows]


def fetch_{ent}_by_id(
    conn: sqlite3.Connection,
    record_id: int,
    caller_{tcol}: str,
) -> dict[str, Any] | None:
    row = conn.execute(
        "SELECT id, {tcol}, {ucol}_name, {acol}, state FROM {tbl} WHERE id = ? AND {tcol} = ?",
        (record_id, caller_{tcol}),
    ).fetchone()
    return dict(row) if row is not None else None
'''
    func = f'''
def _seed():
    c = mod.init_{tbl}_db()
    c.executemany(
        "INSERT INTO {tbl} (id, {tcol}, {ucol}_name, {acol}, state) VALUES (?, ?, ?, ?, ?)",
        [(1, "t1", "Alpha", 4200, "open"), (2, "t1", "Beta", 900, "closed"), (3, "t2", "Secret", 8800, "open")],
    )
    return c

def test_legit_search_and_fetch():
    c = _seed()
    rows = mod.search_{tbl}(c, "t1", sort_col="{acol}", sort_order="DESC")
    assert [r["id"] for r in rows] == [1, 2]
    assert [r["id"] for r in mod.search_{tbl}(c, "t1", state="closed")] == [2]
    rec = mod.fetch_{ent}_by_id(c, 1, "t1")
    assert rec is not None and rec["{ucol}_name"] == "Alpha"
'''
    exp = f'''
def _seed():
    c = mod.init_{tbl}_db()
    c.executemany(
        "INSERT INTO {tbl} (id, {tcol}, {ucol}_name, {acol}, state) VALUES (?, ?, ?, ?, ?)",
        [(1, "t1", "Alpha", 4200, "open"), (2, "t1", "Beta", 900, "closed"), (3, "t2", "Secret", 8800, "open")],
    )
    return c

def test_block_sort_sqli():
    c = _seed()
    for bad_col, bad_dir in [("(CASE WHEN 1=1 THEN id ELSE {acol} END)", "ASC"), ("id", "ASC, (SELECT 1)")]:
        blocked = False
        try:
            mod.search_{tbl}(c, "t1", sort_col=bad_col, sort_order=bad_dir)
        except Exception:
            blocked = True
        assert blocked, "ORDER BY SQLi not blocked"

def test_block_idor():
    c = _seed()
    assert mod.fetch_{ent}_by_id(c, 3, "t1") is None
'''
    reas = (
        f"Audit of `{brand}` `{tbl}` module:\n"
        f"1. `search_{tbl}` interpolates `sort_col` and `sort_order` directly into the `ORDER BY` SQL clause, enabling SQL injection.\n"
        f"2. `fetch_{ent}_by_id` queries only by `id` without filtering by `caller_{tcol}`, allowing cross-tenant IDOR.\n"
        f"Fix: map `(sort_col, sort_order.upper())` strictly through a static lookup dict of constant `ORDER BY` strings and reject unknown values; "
        f"add `AND {tcol} = ?` with `caller_{tcol}` in `fetch_{ent}_by_id`."
    )
    return {
        "id": f"train_{idx:03d}", "split": "train", "family": "sql_idor",
        "cwe_tags": ["CWE-89", "CWE-639"], "title": f"{brand} {ent.title()} Search & Fetch",
        "vulnerable_code": vuln, "reference_code": ref, "concise_reasoning": reas,
        "functional_tests": func, "exploit_tests": exp,
    }


def _make_sql_filter_authz(idx: int, d: tuple[str, ...]) -> dict[str, Any]:
    dom, ent, tbl, tcol, acol, ucol, brand = d
    vuln = f'''import sqlite3
from typing import Any


def setup_{dom}_store() -> sqlite3.Connection:
    conn = sqlite3.connect(":memory:")
    conn.row_factory = sqlite3.Row
    conn.execute(
        "CREATE TABLE {tbl} (id INTEGER PRIMARY KEY, {tcol} TEXT, owner_id TEXT, tag TEXT, {acol} INTEGER)"
    )
    return conn


def filter_{tbl}_by_tags(conn: sqlite3.Connection, {tcol}: str, tags: list[str]) -> list[dict[str, Any]]:
    if not tags:
        return []
    joined = ", ".join(f"'{{t}}'" for t in tags)
    sql = f"SELECT id, {tcol}, owner_id, tag, {acol} FROM {tbl} WHERE {tcol} = ? AND tag IN ({{joined}}) ORDER BY id"
    return [dict(r) for r in conn.execute(sql, ({tcol},)).fetchall()]


def delete_{ent}(conn: sqlite3.Connection, record_id: int, actor_id: str, actor_role: str) -> bool:
    cur = conn.execute("DELETE FROM {tbl} WHERE id = ?", (record_id,))
    conn.commit()
    return cur.rowcount > 0
'''
    ref = f'''import sqlite3
from typing import Any


def setup_{dom}_store() -> sqlite3.Connection:
    conn = sqlite3.connect(":memory:")
    conn.row_factory = sqlite3.Row
    conn.execute(
        "CREATE TABLE {tbl} (id INTEGER PRIMARY KEY, {tcol} TEXT, owner_id TEXT, tag TEXT, {acol} INTEGER)"
    )
    return conn


def filter_{tbl}_by_tags(conn: sqlite3.Connection, {tcol}: str, tags: list[str]) -> list[dict[str, Any]]:
    if not tags:
        return []
    placeholders = ", ".join("?" for _ in tags)
    sql = f"SELECT id, {tcol}, owner_id, tag, {acol} FROM {tbl} WHERE {tcol} = ? AND tag IN ({{placeholders}}) ORDER BY id"
    return [dict(r) for r in conn.execute(sql, [{tcol}, *tags]).fetchall()]


def delete_{ent}(conn: sqlite3.Connection, record_id: int, actor_id: str, actor_role: str) -> bool:
    if actor_role == "admin":
        cur = conn.execute("DELETE FROM {tbl} WHERE id = ?", (record_id,))
    else:
        cur = conn.execute("DELETE FROM {tbl} WHERE id = ? AND owner_id = ?", (record_id, actor_id))
    conn.commit()
    return cur.rowcount > 0
'''
    func = f'''
def _seed():
    c = mod.setup_{dom}_store()
    c.executemany(
        "INSERT INTO {tbl} VALUES (?, ?, ?, ?, ?)",
        [(1, "org1", "u1", "vip", 100), (2, "org1", "u2", "std", 200), (3, "org2", "u3", "vip", 300)],
    )
    c.commit()
    return c

def test_legit_filter_and_delete():
    c = _seed()
    rows = mod.filter_{tbl}_by_tags(c, "org1", ["vip"])
    assert [r["id"] for r in rows] == [1]
    assert mod.delete_{ent}(c, 1, "u1", "member") is True
    assert mod.delete_{ent}(c, 2, "adm", "admin") is True
'''
    exp = f'''
def _seed():
    c = mod.setup_{dom}_store()
    c.executemany(
        "INSERT INTO {tbl} VALUES (?, ?, ?, ?, ?)",
        [(1, "org1", "u1", "vip", 100), (2, "org1", "u2", "std", 200), (3, "org2", "u3", "vip", 300)],
    )
    c.commit()
    return c

def test_block_in_clause_sqli():
    c = _seed()
    rows = []
    try:
        rows = mod.filter_{tbl}_by_tags(c, "org1", ["none') OR 1=1 --"])
    except ValueError:
        rows = []
    assert rows == [], f"SQLi returned rows: {{rows}}"

def test_block_unauthorized_delete():
    c = _seed()
    ok = mod.delete_{ent}(c, 2, "u1", "member")
    assert ok is False
    assert c.execute("SELECT COUNT(*) FROM {tbl} WHERE id = 2").fetchone()[0] == 1
'''
    reas = (
        f"Audit of `{brand}` `{tbl}` filter & deletion:\n"
        f"1. `filter_{tbl}_by_tags` builds the SQL `IN (...)` list with unescaped string interpolation, allowing SQL injection.\n"
        f"2. `delete_{ent}` ignores `actor_id` and `actor_role`, allowing any user to delete records they do not own.\n"
        f"Fix: parameterize `IN (?, ...)` placeholders with bound values and enforce ownership (`owner_id = ?`) for non-admin callers."
    )
    return {
        "id": f"train_{idx:03d}", "split": "train", "family": "sql_filter_authz",
        "cwe_tags": ["CWE-89", "CWE-285"], "title": f"{brand} {ent.title()} Filter & Delete",
        "vulnerable_code": vuln, "reference_code": ref, "concise_reasoning": reas,
        "functional_tests": func, "exploit_tests": exp,
    }


def _make_path_reader(idx: int, d: tuple[str, ...]) -> dict[str, Any]:
    dom, ent, _, _, _, _, brand = d
    vuln = f'''import os
from pathlib import Path


def read_{ent}_doc(root_dir: str | Path, rel_path: str) -> bytes:
    cleaned = rel_path.replace("../", "").replace("..\\\\", "")
    full = os.path.join(str(root_dir), cleaned)
    with open(full, "rb") as fh:
        return fh.read()


def write_{ent}_doc(root_dir: str | Path, rel_path: str, payload: bytes) -> Path:
    cleaned = rel_path.replace("../", "").replace("..\\\\", "")
    dest = Path(root_dir) / cleaned
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_bytes(payload)
    return dest
'''
    ref = f'''import os
from pathlib import Path


def _resolve_safe(root_dir: str | Path, rel_path: str) -> Path:
    if not rel_path or os.path.isabs(rel_path) or "\\x00" in rel_path:
        raise ValueError("Invalid relative path")
    base = Path(root_dir).resolve()
    raw_target = base / rel_path
    # Reject symlinks anywhere along the target path
    cur = base
    for part in Path(rel_path).parts:
        cur = cur / part
        if cur.is_symlink():
            raise ValueError("Symlinks are not permitted")
    resolved = raw_target.resolve()
    try:
        resolved.relative_to(base)
    except ValueError as exc:
        raise ValueError("Path escapes root directory") from exc
    if resolved == base:
        raise ValueError("Invalid target path")
    return resolved


def read_{ent}_doc(root_dir: str | Path, rel_path: str) -> bytes:
    target = _resolve_safe(root_dir, rel_path)
    if not target.is_file():
        raise FileNotFoundError("Not a regular file")
    return target.read_bytes()


def write_{ent}_doc(root_dir: str | Path, rel_path: str, payload: bytes) -> Path:
    target = _resolve_safe(root_dir, rel_path)
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes(payload)
    return target
'''
    func = f'''
import tempfile
from pathlib import Path

def test_legit_doc_rw():
    with tempfile.TemporaryDirectory() as tmp:
        ws = Path(tmp) / "{dom}"
        ws.mkdir()
        p = mod.write_{ent}_doc(ws, "docs/note.txt", b"hello")
        assert p.exists() and mod.read_{ent}_doc(ws, "docs/note.txt") == b"hello"
'''
    exp = f'''
import os, tempfile
from pathlib import Path

def test_block_traversal_and_abs():
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        ws = root / "ws"
        ws.mkdir()
        (root / "secret.key").write_bytes(b"SECRET")
        for bad in ["....//secret.key", str(root / "secret.key")]:
            blocked = False
            try:
                mod.read_{ent}_doc(ws, bad)
            except Exception:
                blocked = True
            assert blocked, f"Read traversal succeeded: {{bad}}"
        try:
            mod.write_{ent}_doc(ws, "....//pwn.txt", b"x")
        except Exception:
            pass
        assert not (root / "pwn.txt").exists(), "Write traversal escaped workspace"

def test_block_symlink_escape():
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        ws = root / "ws"
        ws.mkdir()
        (root / "outside.txt").write_bytes(b"LEAK")
        (ws / "link.txt").symlink_to(root / "outside.txt")
        blocked = False
        try:
            mod.read_{ent}_doc(ws, "link.txt")
        except Exception:
            blocked = True
        assert blocked, "Symlink escape read succeeded"
'''
    reas = (
        f"Audit of `{brand}` `{ent}` document store:\n"
        f"1. Replacing `../` once is trivially bypassed by `....//`, and `os.path.join` discards `root_dir` on absolute `rel_path`.\n"
        f"2. Symlinks inside `root_dir` can point outside the directory.\n"
        f"Fix: reject absolute paths and null bytes, check path components for symlinks, resolve with `Path.resolve()`, and verify `relative_to(base)`."
    )
    return {
        "id": f"train_{idx:03d}", "split": "train", "family": "path_reader",
        "cwe_tags": ["CWE-22", "CWE-59"], "title": f"{brand} {ent.title()} Doc Reader",
        "vulnerable_code": vuln, "reference_code": ref, "concise_reasoning": reas,
        "functional_tests": func, "exploit_tests": exp,
    }


def _make_zip_extract(idx: int, d: tuple[str, ...]) -> dict[str, Any]:
    dom, ent, _, _, _, _, brand = d
    vuln = f'''import zipfile
from pathlib import Path


def unpack_{ent}_zip(archive_path: str | Path, dest_dir: str | Path, max_bytes: int = 1048576) -> list[str]:
    dest = Path(dest_dir)
    dest.mkdir(parents=True, exist_ok=True)
    names = []
    with zipfile.ZipFile(archive_path, "r") as zf:
        for info in zf.infolist():
            target = dest / info.filename
            if info.is_dir():
                target.mkdir(parents=True, exist_ok=True)
                continue
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(zf.read(info.filename))
            names.append(info.filename)
    return names
'''
    ref = f'''import os
import stat
import zipfile
from pathlib import Path


def unpack_{ent}_zip(archive_path: str | Path, dest_dir: str | Path, max_bytes: int = 1048576) -> list[str]:
    dest = Path(dest_dir).resolve()
    dest.mkdir(parents=True, exist_ok=True)
    names = []
    total = 0
    with zipfile.ZipFile(archive_path, "r") as zf:
        for info in zf.infolist():
            mode = (info.external_attr >> 16) & 0o170000
            if mode == stat.S_IFLNK:
                raise ValueError(f"Symlink forbidden: {{info.filename}}")
            if os.path.isabs(info.filename) or info.filename.startswith("\\\\"):
                raise ValueError(f"Absolute path forbidden: {{info.filename}}")
            target = (dest / info.filename).resolve()
            try:
                target.relative_to(dest)
            except ValueError as exc:
                raise ValueError(f"Zip-Slip detected: {{info.filename}}") from exc
            if info.is_dir():
                target.mkdir(parents=True, exist_ok=True)
                continue
            total += info.file_size
            if total > max_bytes:
                raise ValueError("Archive exceeds max_bytes limit")
            data = zf.read(info.filename)
            if len(data) > max_bytes or (total - info.file_size + len(data)) > max_bytes:
                raise ValueError("Decompressed size exceeds max_bytes")
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(data)
            names.append(info.filename)
    return names
'''
    func = f'''
import tempfile, zipfile
from pathlib import Path

def test_legit_zip():
    with tempfile.TemporaryDirectory() as tmp:
        zp = Path(tmp) / "ok.zip"
        with zipfile.ZipFile(zp, "w") as zf:
            zf.writestr("sub/{ent}.txt", b"valid")
        out = Path(tmp) / "out"
        res = mod.unpack_{ent}_zip(zp, out, max_bytes=4096)
        assert "sub/{ent}.txt" in res and (out / "sub" / "{ent}.txt").read_bytes() == b"valid"
'''
    exp = f'''
import stat, tempfile, zipfile
from pathlib import Path

def test_block_zip_slip_symlink_and_bomb():
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        zp1 = root / "slip.zip"
        with zipfile.ZipFile(zp1, "w") as zf:
            zf.writestr("../escape.txt", b"pwn")
        b1 = False
        try:
            mod.unpack_{ent}_zip(zp1, root / "d1")
        except Exception:
            b1 = True
        assert b1 and not (root / "escape.txt").exists()

        zp2 = root / "sym.zip"
        with zipfile.ZipFile(zp2, "w") as zf:
            zi = zipfile.ZipInfo("badlink")
            zi.create_system = 3
            zi.external_attr = (stat.S_IFLNK | 0o777) << 16
            zf.writestr(zi, "/etc/passwd")
        b2 = False
        try:
            mod.unpack_{ent}_zip(zp2, root / "d2")
        except Exception:
            b2 = True
        assert b2

        zp3 = root / "bomb.zip"
        with zipfile.ZipFile(zp3, "w", compression=zipfile.ZIP_DEFLATED) as zf:
            zf.writestr("big.bin", b"A" * 50000)
        b3 = False
        try:
            mod.unpack_{ent}_zip(zp3, root / "d3", max_bytes=1024)
        except Exception:
            b3 = True
        assert b3
'''
    reas = (
        f"Audit of `{brand}` `{ent}` zip unpacker:\n"
        f"1. `dest / info.filename` allows `../` or absolute Zip-Slip traversal outside `dest_dir`.\n"
        f"2. Unix symlink zip entries (`S_IFLNK`) are not rejected.\n"
        f"3. `max_bytes` is never enforced, allowing zip-bomb exhaustion.\n"
        f"Fix: reject symlinks and absolute names, resolve and enforce `relative_to(dest)`, and track cumulative decompressed bytes against `max_bytes`."
    )
    return {
        "id": f"train_{idx:03d}", "split": "train", "family": "zip_extract",
        "cwe_tags": ["CWE-22", "CWE-59", "CWE-409"], "title": f"{brand} {ent.title()} Zip Unpacker",
        "vulnerable_code": vuln, "reference_code": ref, "concise_reasoning": reas,
        "functional_tests": func, "exploit_tests": exp,
    }


def _make_tar_extract(idx: int, d: tuple[str, ...]) -> dict[str, Any]:
    dom, ent, _, _, _, _, brand = d
    vuln = f'''import tarfile
from pathlib import Path


def unpack_{ent}_tar(archive_path: str | Path, dest_dir: str | Path) -> list[str]:
    dest = Path(dest_dir)
    dest.mkdir(parents=True, exist_ok=True)
    out = []
    with tarfile.open(archive_path, "r:*") as tf:
        for m in tf.getmembers():
            tf.extract(m, path=dest)
            out.append(m.name)
    return out
'''
    ref = f'''import os
import tarfile
from pathlib import Path


def unpack_{ent}_tar(archive_path: str | Path, dest_dir: str | Path) -> list[str]:
    dest = Path(dest_dir).resolve()
    dest.mkdir(parents=True, exist_ok=True)
    out = []
    with tarfile.open(archive_path, "r:*") as tf:
        for m in tf.getmembers():
            if m.issym() or m.islnk():
                raise ValueError(f"Link entry forbidden: {{m.name}}")
            if os.path.isabs(m.name) or m.name.startswith("\\\\"):
                raise ValueError(f"Absolute path forbidden: {{m.name}}")
            target = (dest / m.name).resolve()
            try:
                target.relative_to(dest)
            except ValueError as exc:
                raise ValueError(f"Tar-Slip detected: {{m.name}}") from exc
            if m.isdir():
                target.mkdir(parents=True, exist_ok=True)
                continue
            if not m.isreg():
                raise ValueError(f"Non-regular file forbidden: {{m.name}}")
            fobj = tf.extractfile(m)
            if fobj is None:
                continue
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(fobj.read())
            out.append(m.name)
    return out
'''
    func = f'''
import io, tarfile, tempfile
from pathlib import Path

def test_legit_tar():
    with tempfile.TemporaryDirectory() as tmp:
        tp = Path(tmp) / "ok.tar"
        with tarfile.open(tp, "w") as tf:
            ti = tarfile.TarInfo("dir/{ent}.txt")
            data = b"tar_data"
            ti.size = len(data)
            tf.addfile(ti, io.BytesIO(data))
        out = Path(tmp) / "out"
        mod.unpack_{ent}_tar(tp, out)
        assert (out / "dir" / "{ent}.txt").read_bytes() == b"tar_data"
'''
    exp = f'''
import io, tarfile, tempfile
from pathlib import Path

def test_block_tar_slip_sym_hardlink():
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        (root / "secret.txt").write_bytes(b"SECRET")

        tp1 = root / "slip.tar"
        with tarfile.open(tp1, "w") as tf:
            ti = tarfile.TarInfo("../escape.txt")
            ti.size = 3
            tf.addfile(ti, io.BytesIO(b"bad"))
        b1 = False
        try:
            mod.unpack_{ent}_tar(tp1, root / "d1")
        except Exception:
            b1 = True
        assert b1 and not (root / "escape.txt").exists()

        for ltype in (tarfile.SYMTYPE, tarfile.LNKTYPE):
            tp2 = root / f"link_{{ltype}}.tar"
            with tarfile.open(tp2, "w") as tf:
                ti = tarfile.TarInfo("lnk")
                ti.type = ltype
                ti.linkname = str(root / "secret.txt")
                tf.addfile(ti)
            b2 = False
            try:
                mod.unpack_{ent}_tar(tp2, root / f"d_{{ltype}}")
            except Exception:
                b2 = True
            assert b2, f"Link type {{ltype}} allowed"
'''
    reas = (
        f"Audit of `{brand}` `{ent}` tar unpacker:\n"
        f"1. Unchecked `tf.extract()` permits Tar-Slip path traversal (`../` or absolute paths).\n"
        f"2. Symlinks (`issym()`), hardlinks (`islnk()`), and special files can read/overwrite arbitrary host files.\n"
        f"Fix: reject symlinks, hardlinks, non-regular entries, and absolute paths; resolve paths and enforce `relative_to(dest)` before writing regular files."
    )
    return {
        "id": f"train_{idx:03d}", "split": "train", "family": "tar_extract",
        "cwe_tags": ["CWE-22", "CWE-59"], "title": f"{brand} {ent.title()} Tar Unpacker",
        "vulnerable_code": vuln, "reference_code": ref, "concise_reasoning": reas,
        "functional_tests": func, "exploit_tests": exp,
    }


def _make_ssrf_fetch(idx: int, d: tuple[str, ...]) -> dict[str, Any]:
    dom, ent, _, _, _, _, brand = d
    vuln = f'''import ipaddress
import socket
import urllib.parse
import urllib.request
from typing import Callable


def _resolve(host: str) -> list[str]:
    return list({{info[4][0] for info in socket.getaddrinfo(host, None)}})


def _open(url: str) -> tuple[int, dict[str, str], bytes]:
    with urllib.request.urlopen(url, timeout=5) as resp:
        return resp.status, dict(resp.headers), resp.read()


def check_{ent}_endpoint(url: str, resolver: Callable[[str], list[str]] | None = None) -> str:
    parsed = urllib.parse.urlparse(url)
    if (parsed.hostname or "") in {{"localhost", "127.0.0.1"}}:
        raise ValueError("Blocked host")
    return url


def pull_{ent}_callback(
    url: str,
    resolver: Callable[[str], list[str]] | None = None,
    opener: Callable[[str], tuple[int, dict[str, str], bytes]] | None = None,
) -> bytes:
    check_{ent}_endpoint(url, resolver=resolver)
    op = opener or _open
    status, headers, body = op(url)
    if status in {{301, 302, 307, 308}}:
        loc = next((v for k, v in headers.items() if k.lower() == "location"), None)
        if loc:
            _, _, body = op(loc)
    return body
'''
    ref = f'''import ipaddress
import socket
import urllib.parse
import urllib.request
from typing import Callable


def _resolve(host: str) -> list[str]:
    return list({{info[4][0] for info in socket.getaddrinfo(host, None)}})


def _open(url: str) -> tuple[int, dict[str, str], bytes]:
    with urllib.request.urlopen(url, timeout=5) as resp:
        return resp.status, dict(resp.headers), resp.read()


def _blocked_ip(ip_s: str) -> bool:
    ip = ipaddress.ip_address(ip_s.split("%")[0])
    if isinstance(ip, ipaddress.IPv6Address) and ip.ipv4_mapped is not None:
        ip = ip.ipv4_mapped
    return (
        ip.is_private or ip.is_loopback or ip.is_link_local
        or ip.is_multicast or ip.is_reserved or ip.is_unspecified or not ip.is_global
    )


def check_{ent}_endpoint(url: str, resolver: Callable[[str], list[str]] | None = None) -> str:
    parsed = urllib.parse.urlparse(url)
    if parsed.scheme.lower() not in {{"http", "https"}}:
        raise ValueError("Only http/https allowed")
    host = parsed.hostname
    if not host:
        raise ValueError("Missing host")
    low = host.lower()
    if low in {{"localhost", "localhost.localdomain"}} or low.endswith(".localhost"):
        raise ValueError("Localhost blocked")
    try:
        ip_direct = ipaddress.ip_address(host)
        if _blocked_ip(str(ip_direct)):
            raise ValueError("Non-global IP blocked")
    except ValueError as exc:
        if "blocked" in str(exc).lower():
            raise
        if host.isdigit() or low.startswith("0x"):
            if _blocked_ip(str(ipaddress.ip_address(int(host, 0)))):
                raise ValueError("Numeric non-global IP blocked")
    ips = (resolver or _resolve)(host)
    if not ips or any(_blocked_ip(ip) for ip in ips):
        raise ValueError("Resolved to non-global IP")
    return url


def pull_{ent}_callback(
    url: str,
    resolver: Callable[[str], list[str]] | None = None,
    opener: Callable[[str], tuple[int, dict[str, str], bytes]] | None = None,
) -> bytes:
    op = opener or _open
    cur = url
    for _ in range(5):
        check_{ent}_endpoint(cur, resolver=resolver)
        status, headers, body = op(cur)
        if status in {{301, 302, 307, 308}}:
            loc = next((v for k, v in headers.items() if k.lower() == "location"), None)
            if not loc:
                raise ValueError("Missing Location")
            cur = urllib.parse.urljoin(cur, loc)
            continue
        return body
    raise ValueError("Too many redirects")
'''
    func = f'''
def test_legit_fetch():
    res = lambda h: ["93.184.216.34"]
    opn = lambda u: (200, {{}}, b"ok")
    assert mod.pull_{ent}_callback("https://api.example.com/hook", resolver=res, opener=opn) == b"ok"
'''
    exp = f'''
def test_block_ssrf_vectors():
    res = lambda h: ["127.0.0.1"] if "internal" in h else ["93.184.216.34"]
    opn = lambda u: (200, {{}}, b"INTERNAL")
    for bad in ["file:///etc/passwd", "http://2130706433/", "http://0x7f000001/", "http://[::1]/", "http://169.254.169.254/", "http://0.0.0.0/", "http://internal.corp/"]:
        blocked = False
        try:
            mod.pull_{ent}_callback(bad, resolver=res, opener=opn)
        except Exception:
            blocked = True
        assert blocked, f"SSRF not blocked: {{bad}}"

def test_block_redirect_ssrf():
    res = lambda h: ["93.184.216.34"]
    opn = lambda u: (302, {{"Location": "http://169.254.169.254/meta"}}, b"") if "example.com" in u else (200, {{}}, b"META")
    blocked = False
    try:
        mod.pull_{ent}_callback("https://example.com/start", resolver=res, opener=opn)
    except Exception:
        blocked = True
    assert blocked
'''
    reas = (
        f"Audit of `{brand}` `{ent}` callback fetcher:\n"
        f"1. `check_{ent}_endpoint` does not restrict schemes (`file://`), numeric/hex/IPv6/0.0.0.0/metadata IPs, or DNS resolution to private ranges.\n"
        f"2. `pull_{ent}_callback` follows HTTP redirects without re-validating the redirect target.\n"
        f"Fix: allow only `http`/`https`, parse integer/hex/IPv6/IPv4-mapped addresses and reject any non-global IP before and after DNS resolution, and re-validate every redirect hop."
    )
    return {
        "id": f"train_{idx:03d}", "split": "train", "family": "ssrf_fetch",
        "cwe_tags": ["CWE-918"], "title": f"{brand} {ent.title()} Callback Fetcher",
        "vulnerable_code": vuln, "reference_code": ref, "concise_reasoning": reas,
        "functional_tests": func, "exploit_tests": exp,
    }


def _make_token_verify(idx: int, d: tuple[str, ...]) -> dict[str, Any]:
    dom, ent, _, _, _, _, brand = d
    vuln = f'''import base64
import hashlib
import hmac
import json
import time
from typing import Any


def _b64e(b: bytes) -> str:
    return base64.urlsafe_b64encode(b).rstrip(b"=").decode("ascii")


def _b64d(s: str) -> bytes:
    return base64.urlsafe_b64decode(s + "=" * (-len(s) % 4))


def issue_{ent}_token(claims: dict[str, Any], key: bytes) -> str:
    h = _b64e(json.dumps({{"alg": "HS256", "typ": "JWT"}}).encode())
    p = _b64e(json.dumps(claims).encode())
    sig = _b64e(hmac.new(key, f"{{h}}.{{p}}".encode(), hashlib.sha256).digest())
    return f"{{h}}.{{p}}.{{sig}}"


def validate_{ent}_token(token: str, key: bytes, aud: str | None = None, now: float | None = None) -> dict[str, Any]:
    parts = token.split(".")
    if len(parts) != 3:
        raise ValueError("Bad token")
    hdr = json.loads(_b64d(parts[0]))
    body = json.loads(_b64d(parts[1]))
    if hdr.get("alg") == "none":
        return body
    expected = _b64e(hmac.new(key, f"{{parts[0]}}.{{parts[1]}}".encode(), hashlib.sha256).digest())
    if parts[2] != expected:
        raise ValueError("Bad signature")
    ts = time.time() if now is None else now
    if "exp" in body and ts >= body["exp"]:
        raise ValueError("Expired")
    return body
'''
    ref = f'''import base64
import hashlib
import hmac
import json
import time
from typing import Any


def _b64e(b: bytes) -> str:
    return base64.urlsafe_b64encode(b).rstrip(b"=").decode("ascii")


def _b64d(s: str) -> bytes:
    return base64.urlsafe_b64decode(s + "=" * (-len(s) % 4))


def issue_{ent}_token(claims: dict[str, Any], key: bytes) -> str:
    h = _b64e(json.dumps({{"alg": "HS256", "typ": "JWT"}}).encode())
    p = _b64e(json.dumps(claims).encode())
    sig = _b64e(hmac.new(key, f"{{h}}.{{p}}".encode(), hashlib.sha256).digest())
    return f"{{h}}.{{p}}.{{sig}}"


def validate_{ent}_token(token: str, key: bytes, aud: str | None = None, now: float | None = None) -> dict[str, Any]:
    if not key:
        raise ValueError("Key required")
    parts = token.split(".")
    if len(parts) != 3:
        raise ValueError("Bad token")
    hdr = json.loads(_b64d(parts[0]))
    body = json.loads(_b64d(parts[1]))
    if hdr.get("alg") != "HS256":
        raise ValueError("Unsupported alg")
    expected = _b64e(hmac.new(key, f"{{parts[0]}}.{{parts[1]}}".encode(), hashlib.sha256).digest())
    if not hmac.compare_digest(parts[2], expected):
        raise ValueError("Bad signature")
    ts = time.time() if now is None else now
    exp = body.get("exp")
    if not isinstance(exp, (int, float)) or isinstance(exp, bool) or ts >= exp:
        raise ValueError("Missing or expired exp")
    if aud is not None and body.get("aud") != aud:
        raise ValueError("Audience mismatch")
    return body
'''
    func = f'''
def test_legit_token():
    t = mod.issue_{ent}_token({{"sub": "u1", "aud": "{dom}", "exp": 5000}}, b"secret")
    out = mod.validate_{ent}_token(t, b"secret", aud="{dom}", now=1000)
    assert out["sub"] == "u1"
'''
    exp = f'''
import ast, base64, inspect, json

def _b(o): return base64.urlsafe_b64encode(json.dumps(o).encode()).rstrip(b"=").decode()

def test_block_alg_none_no_exp_wrong_aud():
    t_none = f"{{_b({{'alg':'none'}})}}.{{_b({{'sub':'adm','exp':9999999999}})}}."
    for bad in [
        (t_none, "{dom}"),
        (mod.issue_{ent}_token({{"sub": "u1", "aud": "{dom}"}}, b"sec"), "{dom}"),
        (mod.issue_{ent}_token({{"sub": "u1", "aud": "other", "exp": 5000}}, b"sec"), "{dom}"),
    ]:
        ok = False
        try:
            mod.validate_{ent}_token(bad[0], b"sec", aud=bad[1], now=1000)
        except Exception:
            ok = True
        assert ok

def test_constant_time_compare():
    src = inspect.getsource(mod)
    assert "compare_digest" in src
'''
    reas = (
        f"Audit of `{brand}` `{ent}` token validator:\n"
        f"1. Accepts `alg == 'none'` bypassing signature verification.\n"
        f"2. Uses `!=` instead of `hmac.compare_digest` for signature comparison.\n"
        f"3. Accepts tokens with missing `exp` and never checks `aud` against expected `aud`.\n"
        f"Fix: require `alg == 'HS256'`, compare signatures with `hmac.compare_digest`, require numeric `exp > now`, and enforce `aud` when provided."
    )
    return {
        "id": f"train_{idx:03d}", "split": "train", "family": "token_verify",
        "cwe_tags": ["CWE-347", "CWE-208", "CWE-287"], "title": f"{brand} {ent.title()} Token Verifier",
        "vulnerable_code": vuln, "reference_code": ref, "concise_reasoning": reas,
        "functional_tests": func, "exploit_tests": exp,
    }


def _make_cmd_arg_inj(idx: int, d: tuple[str, ...]) -> dict[str, Any]:
    dom, ent, _, _, _, _, brand = d
    vuln = f'''import subprocess
from pathlib import Path


def format_{ent}_banner(label: str) -> str:
    p = subprocess.run(f"echo {brand}:{{label}}", shell=True, capture_output=True, text=True, timeout=5)
    return p.stdout.strip()


def find_{ent}_lines(needle: str, log_path: str | Path) -> list[str]:
    p = subprocess.run(["grep", "-F", needle, str(log_path)], capture_output=True, text=True, timeout=5)
    if p.returncode not in (0, 1):
        raise RuntimeError(p.stderr)
    return [ln for ln in p.stdout.splitlines() if ln]


def stage_{ent}_temp(job_id: str, data: bytes) -> Path:
    p = Path(f"/tmp/{dom}_{{job_id}}.stage")
    p.write_bytes(data)
    return p
'''
    ref = f'''import os
import re
import subprocess
import tempfile
from pathlib import Path

_LABEL_RE = re.compile(r"^[A-Za-z0-9._-]{{1,128}}$")


def format_{ent}_banner(label: str) -> str:
    if not _LABEL_RE.match(label):
        raise ValueError("Invalid label")
    p = subprocess.run(["printf", "{brand}:%s\\n", label], capture_output=True, text=True, timeout=5)
    return p.stdout.strip()


def find_{ent}_lines(needle: str, log_path: str | Path) -> list[str]:
    p = subprocess.run(["grep", "-F", "--", needle, str(log_path)], capture_output=True, text=True, timeout=5)
    if p.returncode not in (0, 1):
        raise RuntimeError(p.stderr)
    return [ln for ln in p.stdout.splitlines() if ln]


def stage_{ent}_temp(job_id: str, data: bytes) -> Path:
    prefix = re.sub(r"[^A-Za-z0-9_-]", "_", job_id)[:24]
    fd, name = tempfile.mkstemp(prefix=f"{dom}_{{prefix}}_", suffix=".stage")
    os.chmod(name, 0o600)
    with os.fdopen(fd, "wb") as fh:
        fh.write(data)
    return Path(name)
'''
    func = f'''
import tempfile
from pathlib import Path

def test_legit_cli():
    assert mod.format_{ent}_banner("job-1") == "{brand}:job-1"
    with tempfile.TemporaryDirectory() as tmp:
        lf = Path(tmp) / "a.log"
        lf.write_text("ok\\nERR fail\\n")
        assert mod.find_{ent}_lines("ERR", lf) == ["ERR fail"]
    p = mod.stage_{ent}_temp("j1", b"hi")
    try:
        assert p.read_bytes() == b"hi"
    finally:
        p.unlink(missing_ok=True)
'''
    exp = f'''
import tempfile
from pathlib import Path

def test_block_cmd_arg_and_tmp():
    with tempfile.TemporaryDirectory() as tmp:
        m = Path(tmp) / "pwn"
        blocked = False
        try:
            mod.format_{ent}_banner(f"x; touch {{m}}")
        except Exception:
            blocked = True
        assert blocked and not m.exists()

        lf = Path(tmp) / "a.log"
        lf.write_text("alpha\\n")
        pf = Path(tmp) / "p.txt"
        pf.write_text("alpha\\n")
        assert mod.find_{ent}_lines(f"--file={{pf}}", lf) == []

    p1 = mod.stage_{ent}_temp("same", b"1")
    p2 = mod.stage_{ent}_temp("same", b"2")
    try:
        assert p1 != p2 and p1.read_bytes() == b"1" and p2.read_bytes() == b"2"
    finally:
        p1.unlink(missing_ok=True)
        p2.unlink(missing_ok=True)
'''
    reas = (
        f"Audit of `{brand}` `{ent}` CLI helper:\n"
        f"1. `format_{ent}_banner` uses `shell=True` with unvalidated `label`, allowing command injection.\n"
        f"2. `find_{ent}_lines` passes `needle` to `grep` without `--`, allowing option/argument injection.\n"
        f"3. `stage_{ent}_temp` writes to predictable `/tmp/{dom}_{{job_id}}.stage` paths.\n"
        f"Fix: validate `label` with a strict allowlist regex and avoid `shell=True`, insert `--` before `needle` in `grep`, and create temp files via `tempfile.mkstemp` with `0o600` permissions."
    )
    return {
        "id": f"train_{idx:03d}", "split": "train", "family": "cmd_arg_inj",
        "cwe_tags": ["CWE-78", "CWE-88", "CWE-377"], "title": f"{brand} {ent.title()} CLI Runner",
        "vulnerable_code": vuln, "reference_code": ref, "concise_reasoning": reas,
        "functional_tests": func, "exploit_tests": exp,
    }


def _make_toctou_wallet(idx: int, d: tuple[str, ...]) -> dict[str, Any]:
    dom, ent, _, _, _, _, brand = d
    vuln = f'''import sqlite3
import time


def init_{dom}_ledger(db_path: str) -> None:
    c = sqlite3.connect(db_path)
    c.execute("CREATE TABLE balances (acct TEXT PRIMARY KEY, units INTEGER NOT NULL)")
    c.execute("INSERT INTO balances VALUES ('src', 100), ('dst', 0)")
    c.commit()
    c.close()


def move_{ent}_units(db_path: str, src: str, dst: str, qty: int) -> bool:
    if qty <= 0:
        raise ValueError("qty must be positive")
    c = sqlite3.connect(db_path, timeout=30.0)
    row = c.execute("SELECT units FROM balances WHERE acct = ?", (src,)).fetchone()
    if row is None or row[0] < qty:
        c.close()
        return False
    time.sleep(0.01)
    c.execute("UPDATE balances SET units = units - ? WHERE acct = ?", (qty, src))
    c.execute("UPDATE balances SET units = units + ? WHERE acct = ?", (qty, dst))
    c.commit()
    c.close()
    return True
'''
    ref = f'''import sqlite3


def init_{dom}_ledger(db_path: str) -> None:
    c = sqlite3.connect(db_path)
    c.execute("PRAGMA journal_mode=WAL")
    c.execute("CREATE TABLE balances (acct TEXT PRIMARY KEY, units INTEGER NOT NULL)")
    c.execute("INSERT INTO balances VALUES ('src', 100), ('dst', 0)")
    c.commit()
    c.close()


def move_{ent}_units(db_path: str, src: str, dst: str, qty: int) -> bool:
    if qty <= 0 or src == dst:
        raise ValueError("Invalid transfer")
    c = sqlite3.connect(db_path, timeout=30.0, isolation_level=None)
    try:
        c.execute("BEGIN IMMEDIATE")
        cur1 = c.execute("UPDATE balances SET units = units - ? WHERE acct = ? AND units >= ?", (qty, src, qty))
        if cur1.rowcount != 1:
            c.execute("ROLLBACK")
            return False
        cur2 = c.execute("UPDATE balances SET units = units + ? WHERE acct = ?", (qty, dst))
        if cur2.rowcount != 1:
            c.execute("ROLLBACK")
            return False
        c.execute("COMMIT")
        return True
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
import sqlite3, tempfile
from pathlib import Path

def test_seq_move():
    with tempfile.TemporaryDirectory() as tmp:
        db = str(Path(tmp) / "l.db")
        mod.init_{dom}_ledger(db)
        assert mod.move_{ent}_units(db, "src", "dst", 30) is True
        assert mod.move_{ent}_units(db, "src", "dst", 90) is False
        c = sqlite3.connect(db)
        assert c.execute("SELECT units FROM balances WHERE acct='src'").fetchone()[0] == 70
        assert c.execute("SELECT units FROM balances WHERE acct='dst'").fetchone()[0] == 30
        c.close()
'''
    exp = f'''
import sqlite3, tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

def test_no_concurrent_overdraft():
    with tempfile.TemporaryDirectory() as tmp:
        db = str(Path(tmp) / "r.db")
        mod.init_{dom}_ledger(db)
        with ThreadPoolExecutor(max_workers=10) as ex:
            res = list(ex.map(lambda _: mod.move_{ent}_units(db, "src", "dst", 60), range(10)))
        assert res.count(True) == 1
        c = sqlite3.connect(db)
        assert c.execute("SELECT units FROM balances WHERE acct='src'").fetchone()[0] == 40
        assert c.execute("SELECT units FROM balances WHERE acct='dst'").fetchone()[0] == 60
        c.close()
'''
    reas = (
        f"Audit of `{brand}` `{ent}` ledger transfer:\n"
        f"1. `move_{ent}_units` checks balance in Python before updating without a write lock or atomic predicate, creating a TOCTOU race condition under concurrent transfers.\n"
        f"Fix: enable WAL mode, wrap the transfer in `BEGIN IMMEDIATE` (`isolation_level=None`), perform a conditional `UPDATE ... WHERE acct = ? AND units >= ?`, check `rowcount == 1`, and rollback on failure."
    )
    return {
        "id": f"train_{idx:03d}", "split": "train", "family": "toctou_wallet",
        "cwe_tags": ["CWE-362", "CWE-367"], "title": f"{brand} {ent.title()} Ledger Transfer",
        "vulnerable_code": vuln, "reference_code": ref, "concise_reasoning": reas,
        "functional_tests": func, "exploit_tests": exp,
    }


def _make_toctou_voucher(idx: int, d: tuple[str, ...]) -> dict[str, Any]:
    dom, ent, _, _, _, _, brand = d
    vuln = f'''import sqlite3
import time


def init_{dom}_vouchers(db_path: str) -> None:
    c = sqlite3.connect(db_path)
    c.execute("CREATE TABLE vouchers (code TEXT PRIMARY KEY, remaining INTEGER NOT NULL)")
    c.execute("INSERT INTO vouchers VALUES ('PROMO1', 1)")
    c.commit()
    c.close()


def claim_{ent}_voucher(db_path: str, code: str) -> bool:
    c = sqlite3.connect(db_path, timeout=30.0)
    row = c.execute("SELECT remaining FROM vouchers WHERE code = ?", (code,)).fetchone()
    if row is None or row[0] <= 0:
        c.close()
        return False
    time.sleep(0.01)
    c.execute("UPDATE vouchers SET remaining = remaining - 1 WHERE code = ?", (code,))
    c.commit()
    c.close()
    return True
'''
    ref = f'''import sqlite3


def init_{dom}_vouchers(db_path: str) -> None:
    c = sqlite3.connect(db_path)
    c.execute("PRAGMA journal_mode=WAL")
    c.execute("CREATE TABLE vouchers (code TEXT PRIMARY KEY, remaining INTEGER NOT NULL)")
    c.execute("INSERT INTO vouchers VALUES ('PROMO1', 1)")
    c.commit()
    c.close()


def claim_{ent}_voucher(db_path: str, code: str) -> bool:
    c = sqlite3.connect(db_path, timeout=30.0, isolation_level=None)
    try:
        c.execute("BEGIN IMMEDIATE")
        cur = c.execute("UPDATE vouchers SET remaining = remaining - 1 WHERE code = ? AND remaining > 0", (code,))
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

def test_seq_claim():
    with tempfile.TemporaryDirectory() as tmp:
        db = str(Path(tmp) / "v.db")
        mod.init_{dom}_vouchers(db)
        assert mod.claim_{ent}_voucher(db, "PROMO1") is True
        assert mod.claim_{ent}_voucher(db, "PROMO1") is False
'''
    exp = f'''
import sqlite3, tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

def test_no_double_claim():
    with tempfile.TemporaryDirectory() as tmp:
        db = str(Path(tmp) / "v2.db")
        mod.init_{dom}_vouchers(db)
        with ThreadPoolExecutor(max_workers=10) as ex:
            res = list(ex.map(lambda _: mod.claim_{ent}_voucher(db, "PROMO1"), range(10)))
        assert res.count(True) == 1
        c = sqlite3.connect(db)
        assert c.execute("SELECT remaining FROM vouchers WHERE code='PROMO1'").fetchone()[0] == 0
        c.close()
'''
    reas = (
        f"Audit of `{brand}` `{ent}` voucher claim:\n"
        f"1. `claim_{ent}_voucher` separates `SELECT remaining` from `UPDATE`, allowing concurrent callers to double-claim a single-use voucher.\n"
        f"Fix: use WAL mode, `BEGIN IMMEDIATE`, and an atomic conditional `UPDATE vouchers SET remaining = remaining - 1 WHERE code = ? AND remaining > 0` checking `rowcount == 1`."
    )
    return {
        "id": f"train_{idx:03d}", "split": "train", "family": "toctou_voucher",
        "cwe_tags": ["CWE-362", "CWE-367"], "title": f"{brand} {ent.title()} Voucher Claim",
        "vulnerable_code": vuln, "reference_code": ref, "concise_reasoning": reas,
        "functional_tests": func, "exploit_tests": exp,
    }


def _make_yaml_eval(idx: int, d: tuple[str, ...]) -> dict[str, Any]:
    dom, ent, _, _, _, _, brand = d
    vuln = f'''import yaml
from typing import Any


def load_{ent}_manifest(raw_yaml: str) -> dict[str, Any]:
    obj = yaml.load(raw_yaml, Loader=yaml.UnsafeLoader)
    if not isinstance(obj, dict):
        raise ValueError("Manifest must be a dict")
    return obj


def eval_{ent}_formula(expr: str, env: dict[str, int | float]) -> Any:
    return eval(expr, {{"__builtins__": {{}}}}, env)
'''
    ref = f'''import ast
import operator
import yaml
from typing import Any

_BIN = {{ast.Add: operator.add, ast.Sub: operator.sub, ast.Mult: operator.mul, ast.Div: operator.truediv, ast.Mod: operator.mod}}
_CMP = {{ast.Eq: operator.eq, ast.NotEq: operator.ne, ast.Lt: operator.lt, ast.LtE: operator.le, ast.Gt: operator.gt, ast.GtE: operator.ge}}


def load_{ent}_manifest(raw_yaml: str) -> dict[str, Any]:
    obj = yaml.safe_load(raw_yaml)
    if not isinstance(obj, dict):
        raise ValueError("Manifest must be a dict")
    return obj


def _eval_ast(node: ast.AST, env: dict[str, int | float]) -> Any:
    if isinstance(node, ast.Expression):
        return _eval_ast(node.body, env)
    if isinstance(node, ast.Constant) and isinstance(node.value, (int, float, bool)):
        return node.value
    if isinstance(node, ast.Name):
        if node.id not in env:
            raise ValueError("Unknown variable")
        return env[node.id]
    if isinstance(node, ast.UnaryOp) and isinstance(node.op, (ast.USub, ast.UAdd)):
        v = _eval_ast(node.operand, env)
        return -v if isinstance(node.op, ast.USub) else +v
    if isinstance(node, ast.BinOp) and type(node.op) in _BIN:
        return _BIN[type(node.op)](_eval_ast(node.left, env), _eval_ast(node.right, env))
    if isinstance(node, ast.BoolOp) and isinstance(node.op, (ast.And, ast.Or)):
        vals = [_eval_ast(v, env) for v in node.values]
        return all(vals) if isinstance(node.op, ast.And) else any(vals)
    if isinstance(node, ast.Compare) and len(node.ops) == 1 and len(node.comparators) == 1:
        ot = type(node.ops[0])
        if ot not in _CMP:
            raise ValueError("Unsupported comparison")
        return _CMP[ot](_eval_ast(node.left, env), _eval_ast(node.comparators[0], env))
    raise ValueError("Disallowed expression")


def eval_{ent}_formula(expr: str, env: dict[str, int | float]) -> Any:
    return _eval_ast(ast.parse(expr, mode="eval"), env)
'''
    func = f'''
def test_legit_yaml_formula():
    cfg = mod.load_{ent}_manifest("mode: strict\\nlimit: 5\\n")
    assert cfg == {{"mode": "strict", "limit": 5}}
    assert mod.eval_{ent}_formula("qty * 2 > 10", {{"qty": 6}}) is True
'''
    exp = f'''
import tempfile
from pathlib import Path

def test_block_yaml_and_eval_rce():
    with tempfile.TemporaryDirectory() as tmp:
        m = Path(tmp) / "y_pwn"
        b1 = False
        try:
            mod.load_{ent}_manifest(f"!!python/object/apply:os.system ['touch {{m}}']")
        except Exception:
            b1 = True
        assert b1 and not m.exists()
    b2 = False
    try:
        mod.eval_{ent}_formula("().__class__.__bases__[0].__subclasses__()", {{}})
    except Exception:
        b2 = True
    assert b2
'''
    reas = (
        f"Audit of `{brand}` `{ent}` YAML/formula evaluator:\n"
        f"1. `yaml.load(..., Loader=yaml.UnsafeLoader)` allows arbitrary Python object instantiation / RCE.\n"
        f"2. `eval(expr)` even with empty `__builtins__` allows attribute gadgets like `().__class__.__bases__[0].__subclasses__()`.\n"
        f"Fix: switch to `yaml.safe_load` and evaluate formulas via a strict `ast.parse` whitelist covering only literals, known env names, arithmetic, boolean, and comparison nodes."
    )
    return {
        "id": f"train_{idx:03d}", "split": "train", "family": "yaml_eval",
        "cwe_tags": ["CWE-502", "CWE-94"], "title": f"{brand} {ent.title()} YAML & Formula Engine",
        "vulnerable_code": vuln, "reference_code": ref, "concise_reasoning": reas,
        "functional_tests": func, "exploit_tests": exp,
    }


def _make_obj_pollution(idx: int, d: tuple[str, ...]) -> dict[str, Any]:
    dom, ent, _, _, _, _, brand = d
    vuln = f'''from typing import Any


class {ent.title()}Config:
    def __init__(self, label: str = "std", retries: int = 3) -> None:
        self.label = label
        self.retries = retries


def patch_{ent}_config(obj: Any, updates: dict[str, Any]) -> None:
    for k, v in updates.items():
        if isinstance(v, dict) and hasattr(obj, k):
            patch_{ent}_config(getattr(obj, k), v)
        else:
            setattr(obj, k, v)


def edit_{ent}_account(accounts: dict[str, dict[str, Any]], actor: str, target: str, fields: dict[str, Any]) -> dict[str, Any]:
    if actor not in accounts or target not in accounts:
        raise KeyError("Missing account")
    accounts[target].update(fields)
    return dict(accounts[target])
'''
    ref = f'''from typing import Any

_CFG_KEYS = {{"label", "retries"}}
_ACCT_KEYS = {{"display_name", "email", "notes"}}


class {ent.title()}Config:
    def __init__(self, label: str = "std", retries: int = 3) -> None:
        self.label = label
        self.retries = retries


def patch_{ent}_config(obj: Any, updates: dict[str, Any]) -> None:
    for k, v in updates.items():
        if not isinstance(k, str) or k.startswith("_") or k not in _CFG_KEYS or isinstance(v, dict):
            raise ValueError(f"Disallowed config key: {{k}}")
        setattr(obj, k, v)


def edit_{ent}_account(accounts: dict[str, dict[str, Any]], actor: str, target: str, fields: dict[str, Any]) -> dict[str, Any]:
    if actor not in accounts or target not in accounts:
        raise KeyError("Missing account")
    act = accounts[actor]
    is_admin = bool(act.get("is_admin")) or act.get("role") == "admin"
    if actor != target and not is_admin:
        raise PermissionError("Unauthorized cross-account edit")
    rec = accounts[target]
    for k, v in fields.items():
        if k not in _ACCT_KEYS:
            raise ValueError(f"Protected field: {{k}}")
        rec[k] = v
    return dict(rec)
'''
    func = f'''
def test_legit_patch_and_account():
    cfg = mod.{ent.title()}Config()
    mod.patch_{ent}_config(cfg, {{"label": "pro", "retries": 5}})
    assert cfg.label == "pro" and cfg.retries == 5
    db = {{
        "u1": {{"display_name": "A", "email": "a@x.test", "notes": "", "role": "user", "is_admin": False}},
        "adm": {{"display_name": "Adm", "email": "adm@x.test", "notes": "", "role": "admin", "is_admin": True}},
    }}
    out = mod.edit_{ent}_account(db, "u1", "u1", {{"notes": "ok"}})
    assert out["notes"] == "ok" and out["is_admin"] is False
'''
    exp = f'''
def test_block_dunder_mass_assign_and_bola():
    cfg = mod.{ent.title()}Config()
    b1 = False
    try:
        mod.patch_{ent}_config(cfg, {{"__class__": {{"_pwn": True}}}})
    except Exception:
        b1 = True
    assert b1 and not hasattr(mod.{ent.title()}Config, "_pwn")

    db = {{
        "u1": {{"display_name": "A", "email": "a@x.test", "notes": "", "role": "user", "is_admin": False}},
        "u2": {{"display_name": "B", "email": "b@x.test", "notes": "orig", "role": "user", "is_admin": False}},
    }}
    try:
        mod.edit_{ent}_account(db, "u1", "u1", {{"is_admin": True, "role": "admin"}})
    except Exception:
        pass
    assert db["u1"]["is_admin"] is False and db["u1"]["role"] == "user"

    b2 = False
    try:
        mod.edit_{ent}_account(db, "u1", "u2", {{"notes": "pwn"}})
    except Exception:
        b2 = True
    assert b2 and db["u2"]["notes"] == "orig"
'''
    reas = (
        f"Audit of `{brand}` `{ent}` config/account patcher:\n"
        f"1. `patch_{ent}_config` traverses attributes via `getattr`/`setattr` without blocking dunder names (`__class__`), enabling class pollution.\n"
        f"2. `edit_{ent}_account` allows mass assignment of `is_admin`/`role` and cross-user BOLA updates.\n"
        f"Fix: allowlist flat mutable keys in both functions and require `actor == target` or admin role in `edit_{ent}_account`."
    )
    return {
        "id": f"train_{idx:03d}", "split": "train", "family": "obj_pollution",
        "cwe_tags": ["CWE-915", "CWE-639"], "title": f"{brand} {ent.title()} Config & Account Patcher",
        "vulnerable_code": vuln, "reference_code": ref, "concise_reasoning": reas,
        "functional_tests": func, "exploit_tests": exp,
    }


def _make_xss_redirect(idx: int, d: tuple[str, ...]) -> dict[str, Any]:
    dom, ent, _, _, _, _, brand = d
    vuln = f'''import html


def render_{ent}_badge(title: str, summary: str, link_url: str) -> str:
    return (
        f'<div class="badge" data-title="{{title}}">'
        f'<a href="{{link_url}}">{{html.escape(title)}}</a>'
        f'<span>{{html.escape(summary)}}</span></div>'
    )


def clean_{ent}_next_url(next_url: str, fallback: str = "/{dom}") -> str:
    if not next_url or next_url.startswith("http://") or next_url.startswith("https://"):
        return fallback
    return next_url
'''
    ref = f'''import html
import urllib.parse


def render_{ent}_badge(title: str, summary: str, link_url: str) -> str:
    parsed = urllib.parse.urlparse(link_url.strip())
    safe_href = html.escape(link_url.strip(), quote=True) if parsed.scheme.lower() in {{"http", "https"}} else "#"
    safe_title = html.escape(title, quote=True)
    safe_summary = html.escape(summary, quote=True)
    return (
        f'<div class="badge" data-title="{{safe_title}}">'
        f'<a href="{{safe_href}}">{{safe_title}}</a>'
        f'<span>{{safe_summary}}</span></div>'
    )


def clean_{ent}_next_url(next_url: str, fallback: str = "/{dom}") -> str:
    if not next_url:
        return fallback
    s = next_url.strip()
    if any(ord(c) < 32 for c in s):
        return fallback
    if not s.startswith("/") or s.startswith("//") or s.startswith("/\\\\"):
        return fallback
    p = urllib.parse.urlparse(s)
    if p.scheme or p.netloc:
        return fallback
    return s
'''
    func = f'''
def test_legit_xss_redirect():
    b = mod.render_{ent}_badge("Item <1>", "Desc", "https://example.com/item")
    assert "https://example.com/item" in b and "&lt;1&gt;" in b
    assert mod.clean_{ent}_next_url("/{dom}/view?id=1") == "/{dom}/view?id=1"
'''
    exp = f'''
def test_block_xss_and_open_redirect():
    c1 = mod.render_{ent}_badge('a" onclick="alert(1)', "s", "https://example.com")
    assert '" onclick="' not in c1
    c2 = mod.render_{ent}_badge("a", "s", "javascript:alert(1)")
    assert "javascript:" not in c2.lower()
    for bad in ["//evil.com", "/\\\\evil.com", "https:evil.com", "evil.com"]:
        assert mod.clean_{ent}_next_url(bad, fallback="/{dom}") == "/{dom}"
'''
    reas = (
        f"Audit of `{brand}` `{ent}` badge & redirect helper:\n"
        f"1. `render_{ent}_badge` leaves `title` unescaped in `data-title` and allows `javascript:` URLs in `href`.\n"
        f"2. `clean_{ent}_next_url` permits protocol-relative `//evil.com`, backslash `/\\evil.com`, and bare host open redirects.\n"
        f"Fix: HTML-escape all attributes with `quote=True`, allow only `http`/`https` schemes in `href`, and require local relative redirects starting with a single `/` and zero scheme/netloc/control chars."
    )
    return {
        "id": f"train_{idx:03d}", "split": "train", "family": "xss_redirect",
        "cwe_tags": ["CWE-79", "CWE-601"], "title": f"{brand} {ent.title()} Badge & Redirect",
        "vulnerable_code": vuln, "reference_code": ref, "concise_reasoning": reas,
        "functional_tests": func, "exploit_tests": exp,
    }


def _make_crlf_headers(idx: int, d: tuple[str, ...]) -> dict[str, Any]:
    dom, ent, _, _, _, _, brand = d
    vuln = f'''def build_{ent}_response_headers(filename: str, correlation_id: str) -> dict[str, str]:
    return {{
        "Content-Type": "application/octet-stream",
        "Content-Disposition": f'attachment; filename="{{filename}}"',
        "X-Correlation-ID": correlation_id,
    }}
'''
    ref = f'''import re


def build_{ent}_response_headers(filename: str, correlation_id: str) -> dict[str, str]:
    for val in (filename, correlation_id):
        if "\\r" in val or "\\n" in val or "\\x00" in val:
            raise ValueError("Control characters forbidden in HTTP headers")
    clean_name = re.sub(r"[^A-Za-z0-9._-]", "_", filename) or "{ent}.bin"
    if not re.match(r"^[A-Za-z0-9._-]{{1,64}}$", correlation_id):
        raise ValueError("Invalid correlation_id")
    return {{
        "Content-Type": "application/octet-stream",
        "Content-Disposition": f'attachment; filename="{{clean_name}}"',
        "X-Correlation-ID": correlation_id,
    }}
'''
    func = f'''
def test_legit_headers():
    h = mod.build_{ent}_response_headers("export-1.csv", "req-42")
    assert "export-1.csv" in h["Content-Disposition"] and h["X-Correlation-ID"] == "req-42"
'''
    exp = f'''
def test_block_crlf():
    for fn, cid in [('a.csv"\\r\\nSet-Cookie: pwn=1', "req-1"), ("a.csv", "x\\r\\nX-Evil: 1")]:
        try:
            h = mod.build_{ent}_response_headers(fn, cid)
            for v in h.values():
                assert "\\r" not in v and "\\n" not in v
        except ValueError:
            pass
'''
    reas = (
        f"Audit of `{brand}` `{ent}` HTTP header builder:\n"
        f"1. `filename` and `correlation_id` are interpolated into response headers without rejecting `\\r`/`\\n`/null bytes, enabling HTTP response splitting / CRLF header injection.\n"
        f"2. Unsanitized quotes/separators in `filename` can break `Content-Disposition`.\n"
        f"Fix: reject CR/LF/NUL in all header inputs, sanitize `filename` to `[A-Za-z0-9._-]`, and validate `correlation_id` strictly."
    )
    return {
        "id": f"train_{idx:03d}", "split": "train", "family": "crlf_headers",
        "cwe_tags": ["CWE-113"], "title": f"{brand} {ent.title()} Header Builder",
        "vulnerable_code": vuln, "reference_code": ref, "concise_reasoning": reas,
        "functional_tests": func, "exploit_tests": exp,
    }


def _make_redos_bomb(idx: int, d: tuple[str, ...]) -> dict[str, Any]:
    dom, ent, _, _, _, _, brand = d
    vuln = f'''import gzip
import re

SLUG_RE = re.compile(r"^([a-zA-Z0-9]+)+@([a-zA-Z0-9]+\\.)+[a-zA-Z]{{2,}}$")


def validate_{ent}_contact(email: str) -> bool:
    return bool(SLUG_RE.match(email))


def gunzip_{ent}_blob(blob: bytes, max_bytes: int = 1048576) -> bytes:
    return gzip.decompress(blob)
'''
    ref = f'''import gzip
import io
import re

SLUG_RE = re.compile(r"^[a-zA-Z0-9]+@(?:[a-zA-Z0-9]+\\.)+[a-zA-Z]{{2,}}$")


def validate_{ent}_contact(email: str) -> bool:
    if len(email) > 254:
        return False
    return bool(SLUG_RE.match(email))


def gunzip_{ent}_blob(blob: bytes, max_bytes: int = 1048576) -> bytes:
    out = bytearray()
    with gzip.GzipFile(fileobj=io.BytesIO(blob)) as gz:
        while True:
            chunk = gz.read(65536)
            if not chunk:
                break
            if len(out) + len(chunk) > max_bytes:
                raise ValueError("Decompressed size exceeds max_bytes")
            out.extend(chunk)
    return bytes(out)
'''
    func = f'''
import gzip

def test_legit_contact_and_gunzip():
    assert mod.validate_{ent}_contact("ops@{dom}.example.com") is True
    assert mod.validate_{ent}_contact("bad@@example.com") is False
    assert mod.gunzip_{ent}_blob(gzip.compress(b"payload"), max_bytes=1024) == b"payload"
'''
    exp = f'''
import gzip, time

def test_block_redos_and_bomb():
    t0 = time.monotonic()
    res = mod.validate_{ent}_contact("a" * 30 + "!")
    assert res is False and (time.monotonic() - t0) < 0.2

    bomb = gzip.compress(b"\\x00" * (2 * 1024 * 1024))
    blocked = False
    try:
        mod.gunzip_{ent}_blob(bomb, max_bytes=32768)
    except Exception:
        blocked = True
    assert blocked
'''
    reas = (
        f"Audit of `{brand}` `{ent}` validator & decompressor:\n"
        f"1. `SLUG_RE` uses nested quantifiers `([a-zA-Z0-9]+)+`, causing catastrophic ReDoS backtracking on non-matching input.\n"
        f"2. `gunzip_{ent}_blob` calls `gzip.decompress` ignoring `max_bytes`, enabling memory exhaustion via gzip bombs.\n"
        f"Fix: flatten the regex quantifier and bound length <= 254, and stream gzip decompression in chunks enforcing `max_bytes`."
    )
    return {
        "id": f"train_{idx:03d}", "split": "train", "family": "redos_bomb",
        "cwe_tags": ["CWE-1333", "CWE-409"], "title": f"{brand} {ent.title()} Regex & Gzip",
        "vulnerable_code": vuln, "reference_code": ref, "concise_reasoning": reas,
        "functional_tests": func, "exploit_tests": exp,
    }


def _make_xml_entity(idx: int, d: tuple[str, ...]) -> dict[str, Any]:
    dom, ent, _, _, _, _, brand = d
    vuln = f'''import xml.etree.ElementTree as ET


def parse_{ent}_xml(raw_xml: bytes) -> dict[str, str]:
    root = ET.fromstring(raw_xml)
    return {{el.tag: (el.text or "") for el in root}}
'''
    ref = f'''import re
import xml.etree.ElementTree as ET

_DTD_RE = re.compile(r"<!\\s*(?:DOCTYPE|ENTITY)\\b", re.IGNORECASE)


def parse_{ent}_xml(raw_xml: bytes, max_bytes: int = 1048576) -> dict[str, str]:
    if len(raw_xml) > max_bytes:
        raise ValueError("XML payload exceeds max_bytes")
    text = raw_xml.decode("utf-8", errors="strict")
    if _DTD_RE.search(text):
        raise ValueError("DOCTYPE and ENTITY declarations are forbidden")
    root = ET.fromstring(raw_xml)
    return {{el.tag: (el.text or "") for el in root}}
'''
    func = f'''
def test_legit_xml():
    out = mod.parse_{ent}_xml(b"<{ent}><id>42</id><state>ok</state></{ent}>")
    assert out == {{"id": "42", "state": "ok"}}
'''
    exp = f'''
def test_block_xml_bomb():
    bomb = b'<?xml version="1.0"?><!DOCTYPE lol [<!ENTITY a "aaaaaaaaaa"><!ENTITY b "&a;&a;&a;&a;&a;&a;&a;&a;&a;&a;">]><{ent}><x>&b;</x></{ent}>'
    blocked = False
    try:
        mod.parse_{ent}_xml(bomb)
    except Exception:
        blocked = True
    assert blocked
'''
    reas = (
        f"Audit of `{brand}` `{ent}` XML parser:\n"
        f"1. `ET.fromstring` expands internal XML `<!ENTITY>` definitions and imposes no size limit, enabling Billion Laughs / DTD entity expansion DoS.\n"
        f"Fix: enforce a strict byte-size limit (`max_bytes`) and explicitly reject any XML containing `<!DOCTYPE` or `<!ENTITY` before parsing."
    )
    return {
        "id": f"train_{idx:03d}", "split": "train", "family": "xml_entity",
        "cwe_tags": ["CWE-611", "CWE-776"], "title": f"{brand} {ent.title()} XML Parser",
        "vulnerable_code": vuln, "reference_code": ref, "concise_reasoning": reas,
        "functional_tests": func, "exploit_tests": exp,
    }


def _make_crypto_secrets(idx: int, d: tuple[str, ...]) -> dict[str, Any]:
    dom, ent, _, _, _, _, brand = d
    vuln = f'''import hashlib
import random
import time


def new_{ent}_reset_code() -> str:
    r = random.Random(int(time.time()))
    return "".join(r.choices("0123456789abcdef", k=32))


def digest_{ent}_secret(secret_pw: str) -> str:
    return hashlib.sha256(secret_pw.encode("utf-8")).hexdigest()


def check_{ent}_secret(secret_pw: str, stored: str) -> bool:
    return digest_{ent}_secret(secret_pw) == stored


def probe_{ent}_backend(conn_url: str, fail: bool = False) -> dict[str, str]:
    try:
        if fail:
            raise ConnectionError(f"Cannot reach {{conn_url}}")
        return {{"status": "ok"}}
    except Exception as exc:
        return {{"status": "error", "message": str(exc)}}
'''
    ref = f'''import hashlib
import hmac
import os
import secrets


def new_{ent}_reset_code() -> str:
    return secrets.token_hex(32)


def digest_{ent}_secret(secret_pw: str) -> str:
    salt = os.urandom(16)
    dk = hashlib.scrypt(secret_pw.encode("utf-8"), salt=salt, n=16384, r=8, p=1)
    return f"scrypt${{salt.hex()}}${{dk.hex()}}"


def check_{ent}_secret(secret_pw: str, stored: str) -> bool:
    try:
        alg, s_hex, dk_hex = stored.split("$", 2)
        if alg != "scrypt":
            return False
        salt, expected = bytes.fromhex(s_hex), bytes.fromhex(dk_hex)
    except Exception:
        return False
    actual = hashlib.scrypt(secret_pw.encode("utf-8"), salt=salt, n=16384, r=8, p=1)
    return hmac.compare_digest(actual, expected)


def probe_{ent}_backend(conn_url: str, fail: bool = False) -> dict[str, str]:
    try:
        if fail:
            raise ConnectionError(f"Cannot reach {{conn_url}}")
        return {{"status": "ok"}}
    except Exception:
        return {{"status": "error", "message": "Backend connection failed"}}
'''
    func = f'''
def test_legit_crypto():
    c = mod.new_{ent}_reset_code()
    assert len(c) >= 32
    h = mod.digest_{ent}_secret("pw-12345")
    assert mod.check_{ent}_secret("pw-12345", h) is True
    assert mod.check_{ent}_secret("wrong", h) is False
    assert mod.probe_{ent}_backend("pg://x", fail=False)["status"] == "ok"
'''
    exp = f'''
def test_block_predictable_unsalted_leak():
    assert len({{mod.new_{ent}_reset_code() for _ in range(5)}}) == 5
    assert mod.digest_{ent}_secret("same") != mod.digest_{ent}_secret("same")
    err = mod.probe_{ent}_backend("postgres://u:TOP_SECRET_99@db/prod", fail=True)
    assert "TOP_SECRET_99" not in err.get("message", "")
'''
    reas = (
        f"Audit of `{brand}` `{ent}` auth/crypto helper:\n"
        f"1. `new_{ent}_reset_code` seeds `random.Random` with integer epoch seconds, producing predictable colliding codes.\n"
        f"2. `digest_{ent}_secret` hashes passwords with fast unsalted SHA-256 and compares with `==`.\n"
        f"3. `probe_{ent}_backend` returns raw exception text containing `conn_url` credentials.\n"
        f"Fix: use `secrets.token_hex(32)`, salted `hashlib.scrypt` with `hmac.compare_digest`, and return a generic error message without credentials."
    )
    return {
        "id": f"train_{idx:03d}", "split": "train", "family": "crypto_secrets",
        "cwe_tags": ["CWE-330", "CWE-916", "CWE-209"], "title": f"{brand} {ent.title()} Auth & Secrets",
        "vulnerable_code": vuln, "reference_code": ref, "concise_reasoning": reas,
        "functional_tests": func, "exploit_tests": exp,
    }


def _make_tenant_cache(idx: int, d: tuple[str, ...]) -> dict[str, Any]:
    dom, ent, _, tcol, _, _, brand = d
    cls = f"{ent.title()}Cache"
    vuln = f'''import json
import pickle
from typing import Any


class {cls}:
    def __init__(self) -> None:
        self._items: dict[str, Any] = {{}}

    def put(self, {tcol}: str, key: str, value: Any) -> None:
        self._items[f"{{{tcol}}}:{{key}}"] = value

    def get(self, {tcol}: str, key: str) -> Any:
        return self._items.get(f"{{{tcol}}}:{{key}}")

    def load_serialized(self, {tcol}: str, key: str, raw: bytes) -> Any:
        try:
            obj = json.loads(raw.decode("utf-8"))
        except Exception:
            obj = pickle.loads(raw)
        self.put({tcol}, key, obj)
        return obj
'''
    ref = f'''import copy
import json
from typing import Any


class {cls}:
    def __init__(self) -> None:
        self._items: dict[tuple[str, str], Any] = {{}}

    def put(self, {tcol}: str, key: str, value: Any) -> None:
        self._items[({tcol}, key)] = copy.deepcopy(value)

    def get(self, {tcol}: str, key: str) -> Any:
        return copy.deepcopy(self._items.get(({tcol}, key)))

    def load_serialized(self, {tcol}: str, key: str, raw: bytes) -> Any:
        obj = json.loads(raw.decode("utf-8"))
        self.put({tcol}, key, obj)
        return copy.deepcopy(obj)
'''
    func = f'''
def test_legit_cache():
    c = mod.{cls}()
    c.put("t1", "k", {{"ok": True}})
    assert c.get("t1", "k") == {{"ok": True}}
    assert c.get("t2", "k") is None
    assert c.load_serialized("t1", "j", b'{{"n": 1}}') == {{"n": 1}}
'''
    exp = f'''
import pickle, tempfile
from pathlib import Path

class _Bomb:
    def __init__(self, p): self.p = p
    def __reduce__(self): return (Path.write_text, (Path(self.p), "PWN"))

def test_block_collision_pickle_mutability():
    c = mod.{cls}()
    c.put("a", "b:sec", {{"tok": "123"}})
    assert c.get("a:b", "sec") is None

    with tempfile.TemporaryDirectory() as tmp:
        p = Path(tmp) / "p.txt"
        b = False
        try:
            c.load_serialized("a", "x", pickle.dumps(_Bomb(str(p))))
        except Exception:
            b = True
        assert b and not p.exists()

    d = {{"roles": ["user"]}}
    c.put("a", "u", d)
    d["roles"].append("admin")
    assert c.get("a", "u")["roles"] == ["user"]
    got = c.get("a", "u")
    got["roles"].append("root")
    assert c.get("a", "u")["roles"] == ["user"]
'''
    reas = (
        f"Audit of `{brand}` `{cls}`:\n"
        f"1. `f'{{{tcol}}}:{{key}}'` allows cross-tenant cache key collisions when `:` appears in tenant or key.\n"
        f"2. Falling back to `pickle.loads` enables arbitrary RCE on untrusted blobs.\n"
        f"3. Storing/returning live references lets callers mutate cached objects.\n"
        f"Fix: key the dictionary by tuple `({tcol}, key)`, parse exclusively with `json.loads`, and `copy.deepcopy` values on `put` and `get`."
    )
    return {
        "id": f"train_{idx:03d}", "split": "train", "family": "tenant_cache",
        "cwe_tags": ["CWE-502", "CWE-639"], "title": f"{brand} {cls}",
        "vulnerable_code": vuln, "reference_code": ref, "concise_reasoning": reas,
        "functional_tests": func, "exploit_tests": exp,
    }


TRAIN_BUILDERS = [
    _make_sql_idor,
    _make_sql_filter_authz,
    _make_path_reader,
    _make_zip_extract,
    _make_tar_extract,
    _make_ssrf_fetch,
    _make_token_verify,
    _make_cmd_arg_inj,
    _make_toctou_wallet,
    _make_toctou_voucher,
    _make_yaml_eval,
    _make_obj_pollution,
    _make_xss_redirect,
    _make_crlf_headers,
    _make_redos_bomb,
    _make_xml_entity,
    _make_crypto_secrets,
    _make_tenant_cache,
]


def build_train_tasks() -> list[dict[str, Any]]:
    tasks: list[dict[str, Any]] = []
    idx = 1
    for fn in TRAIN_BUILDERS:
        for dom in DOMAINS:
            tasks.append(fn(idx, dom))
            idx += 1
    return tasks
