#!/usr/bin/env python3
"""Local CLI chat fork — same idea as interactive `/fork`.

Copies ~/.cursor/chats/<md5(cwd)>/<source>/store.db blobs into a new UUID
session, rewrites agentId/name/createdAt, keeps blobEncryptionKey + history tip.

Usage:
  fork-chat.py --from <chatId> [--workspace <dir>] [--name <suffix>]
  fork-chat.py --from <chatId> --print-path   # also print session dir

Prints the new chat id on stdout. Unsupported / best-effort (no ownership rebind).
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import shutil
import sqlite3
import sys
import time
import uuid
from pathlib import Path


def chats_root(workspace: Path) -> Path:
    key = hashlib.md5(str(workspace.resolve()).encode()).hexdigest()
    return Path.home() / ".cursor" / "chats" / key


def read_meta_row(con: sqlite3.Connection) -> dict:
    row = con.execute("SELECT value FROM meta WHERE key = '0'").fetchone()
    if not row:
        raise SystemExit("source store.db has no meta row")
    val = row[0]
    if isinstance(val, bytes):
        val = val.decode()
    raw = bytes.fromhex(val).decode() if all(c in "0123456789abcdefABCDEF" for c in val) else val
    return json.loads(raw)


def write_meta_row(con: sqlite3.Connection, meta: dict) -> None:
    encoded = json.dumps(meta, separators=(",", ":"), ensure_ascii=False).encode().hex()
    con.execute("INSERT OR REPLACE INTO meta(key, value) VALUES ('0', ?)", (encoded,))


def copy_store(src_dir: Path, dst_dir: Path) -> Path:
    """Copy store.db (+ wal/shm if present), checkpoint into a clean dst db."""
    dst_dir.mkdir(parents=False, exist_ok=False)
    src_db = src_dir / "store.db"
    for name in ("store.db", "store.db-wal", "store.db-shm"):
        p = src_dir / name
        if p.is_file():
            shutil.copy2(p, dst_dir / name)

    dst_db = dst_dir / "store.db"
    con = sqlite3.connect(dst_db, timeout=30)
    try:
        con.execute("PRAGMA wal_checkpoint(TRUNCATE)")
        con.commit()
    finally:
        con.close()
    for name in ("store.db-wal", "store.db-shm"):
        p = dst_dir / name
        if p.exists():
            p.unlink()
    return dst_db


def fork(source_id: str, workspace: Path, name_suffix: str) -> tuple[str, Path]:
    root = chats_root(workspace)
    src_dir = root / source_id
    src_db = src_dir / "store.db"
    if not src_db.is_file():
        raise SystemExit(
            f"source session not found: {src_db}\n"
            f"(CLI chats live under {root}; IDE composer ids are not forkable this way)"
        )

    new_id = str(uuid.uuid4())
    dst_dir = root / new_id
    if dst_dir.exists():
        raise SystemExit(f"refusing to overwrite existing session dir: {dst_dir}")

    try:
        dst_db = copy_store(src_dir, dst_dir)
    except Exception:
        if dst_dir.exists():
            for p in dst_dir.iterdir():
                p.unlink()
            dst_dir.rmdir()
        raise

    con = sqlite3.connect(dst_db)
    try:
        meta = read_meta_row(con)
        old_name = (meta.get("name") or "Agent").strip() or "Agent"
        if not old_name.endswith(name_suffix):
            meta["name"] = f"{old_name}{name_suffix}"
        meta["agentId"] = new_id
        meta["createdAt"] = int(time.time() * 1000)
        # Keep blobEncryptionKey + latestRootBlobId + mode/approval — required for history.
        if not meta.get("blobEncryptionKey"):
            raise SystemExit("source meta missing blobEncryptionKey; refuse to fork")
        tip = meta.get("latestRootBlobId")
        if tip is None or tip == "" or tip == []:
            raise SystemExit("source has no messages (empty latestRootBlobId); refuse to fork")
        write_meta_row(con, meta)
        con.commit()
    finally:
        con.close()

    # Sidecar — mirrors create-chat / fork meta.json shape.
    now_ms = int(time.time() * 1000)
    sidecar = {
        "schemaVersion": 1,
        "createdAtMs": now_ms,
        "hasConversation": True,
        "updatedAtMs": now_ms,
        "cwd": str(workspace.resolve()),
    }
    src_meta = src_dir / "meta.json"
    if src_meta.is_file():
        try:
            prev = json.loads(src_meta.read_text())
            if isinstance(prev.get("cwd"), str) and prev["cwd"]:
                sidecar["cwd"] = prev["cwd"]
        except json.JSONDecodeError:
            pass
    (dst_dir / "meta.json").write_text(json.dumps(sidecar, separators=(",", ":")))

    return new_id, dst_dir


def main() -> int:
    ap = argparse.ArgumentParser(description="Fork a local Cursor CLI chat session")
    ap.add_argument("--from", dest="source", required=True, help="Source chat UUID")
    ap.add_argument(
        "--workspace",
        default=os.getcwd(),
        help="Workspace cwd used for chats/<md5(cwd)> (default: pwd)",
    )
    ap.add_argument("--name", default=" (forked)", help="Suffix appended to session name")
    ap.add_argument("--print-path", action="store_true", help="Print session dir on stderr")
    args = ap.parse_args()

    new_id, dst_dir = fork(args.source, Path(args.workspace), args.name)
    if args.print_path:
        print(dst_dir, file=sys.stderr)
    print(new_id)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
