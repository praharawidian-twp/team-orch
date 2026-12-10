#!/usr/bin/env python3
"""Penyalin aset framework yang aman untuk upgrade (dipanggil oleh install.sh).

Setiap file tujuan diklasifikasikan:
  new        : belum ada di tujuan                       -> disalin.
  unchanged  : sudah identik dengan upstream             -> dibiarkan.
  updated    : berbeda, tetapi BELUM diubah pengguna     -> diperbarui (versi lama dibackup).
  customized : berbeda dan DIUBAH pengguna               -> dipertahankan; versi upstream baru
                                                            ditaruh di upgrade-pending/<ts>/ untuk ditinjau.
  merged     : registry knowledge kustom                 -> entri upstream yang belum ada ditambahkan.

"Belum diubah pengguna" dideteksi dari manifest instalasi sebelumnya (.install-manifest.json) atau,
untuk instalasi lama tanpa manifest, dari riwayat git repo sumber (versi yang pernah dirilis).
Tanpa manifest dan tanpa git, file yang berbeda diperlakukan sebagai kustomisasi (aman/konservatif).
File yang hanya ada di tujuan (role/workflow/skill buatan pengguna) tidak pernah disentuh.

Env: TEAM_ORCH_ASSETS_FORCE=1 menimpa file kustom juga (tetap dibackup). --dry-run hanya menampilkan rencana.
"""
import argparse
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import time
from pathlib import Path

SKIP_NAMES = {"__pycache__", ".DS_Store"}


def git_blob_sha(data: bytes) -> str:
    return hashlib.sha1(b"blob %d\0" % len(data) + data).hexdigest()


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def released_blobs(repo: Path) -> dict:
    """path (relatif repo) -> set blob sha dari seluruh riwayat git. Kosong bila bukan repo git."""
    try:
        out = subprocess.run(
            ["git", "-C", str(repo), "log", "--all", "--raw", "--no-abbrev", "--no-renames", "--format=", "--", ".agents"],
            capture_output=True, text=True, timeout=60,
        )
    except (OSError, subprocess.TimeoutExpired):
        return {}
    if out.returncode != 0:
        return {}
    hist = {}
    for line in out.stdout.splitlines():
        if not line.startswith(":") or "\t" not in line:
            continue
        meta, path = line.split("\t", 1)
        parts = meta.split()
        for blob in parts[2:4]:
            if blob.strip("0"):
                hist.setdefault(path, set()).add(blob)
    return hist


def iter_files(root: Path):
    for p in sorted(root.rglob("*")):
        if p.is_file() and not any(part in SKIP_NAMES for part in p.parts) and p.suffix != ".pyc":
            yield p


ID_RE = re.compile(r'^\s*-\s*id:\s*["\']?([A-Za-z0-9_.-]+)["\']?\s*$')


def merge_registry(dest_text: str, src_text: str):
    """Tambahkan blok entri upstream yang id-nya belum ada di registry pengguna. None bila format tak dikenali."""
    if "knowledge_catalog:" not in dest_text or "knowledge_catalog:" not in src_text:
        return None
    have = {m.group(1) for m in map(ID_RE.match, dest_text.splitlines()) if m}
    blocks, cur = [], None
    for line in src_text.splitlines():
        m = ID_RE.match(line)
        if m:
            cur = [m.group(1), [line]]
            blocks.append(cur)
        elif cur is not None and (line.startswith("    ") or not line.strip()):
            cur[1].append(line)
        else:
            cur = None
    missing = [b for b in blocks if b[0] not in have]
    if not missing:
        return dest_text, []
    out = dest_text.rstrip("\n") + "\n"
    for _, lines in missing:
        out += "\n".join(lines).rstrip("\n") + "\n"
    return out, [b[0] for b in missing]


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--repo", required=True, help="Root repo sumber framework")
    ap.add_argument("--install-dir", required=True, help="TEAM_ORCH_HOME (lokasi manifest, backup, upgrade-pending)")
    ap.add_argument("--map", action="append", default=[], metavar="SRC=DEST",
                    help="Direktori sumber (relatif repo) = direktori tujuan (absolut). Dapat diulang.")
    ap.add_argument("--version", default="", help="Versi yang sedang dipasang (informasi manifest)")
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()

    repo = Path(args.repo).resolve()
    home = Path(args.install_dir).expanduser()
    force = os.environ.get("TEAM_ORCH_ASSETS_FORCE") == "1"
    ts = time.strftime("%Y%m%d-%H%M%S")
    backup_root = home / "backups" / f"upgrade-{ts}"
    pending_root = home / "upgrade-pending" / ts
    manifest_file = home / ".install-manifest.json"

    try:
        manifest = json.loads(manifest_file.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        manifest = {}
    known = manifest.get("files", {}) if isinstance(manifest.get("files"), dict) else {}
    prev_version = manifest.get("version") or "tidak diketahui (instalasi lama tanpa manifest)"
    hist = released_blobs(repo)

    report = {k: [] for k in ("new", "unchanged", "updated", "customized", "merged", "forced")}
    new_known = dict(known)

    def stash(root: Path, dest: Path, data: bytes = None):
        try:
            rel = dest.relative_to(home)
        except ValueError:
            try:
                rel = Path("_home") / dest.relative_to(Path.home())
            except ValueError:
                rel = Path("_abs") / str(dest).lstrip("/")
        target = root / rel
        if not args.dry_run:
            target.parent.mkdir(parents=True, exist_ok=True)
            if data is None:
                shutil.copy2(dest, target)
            else:
                target.write_bytes(data)
        return target

    for spec in args.map:
        if "=" not in spec:
            print(f"[!] --map tidak valid: {spec}", file=sys.stderr)
            return 2
        src_rel, dest_s = spec.split("=", 1)
        src_dir, dest_dir = repo / src_rel, Path(dest_s).expanduser()
        if not src_dir.is_dir():
            continue
        for src in iter_files(src_dir):
            rel = src.relative_to(src_dir)
            dest = dest_dir / rel
            key = str(dest)
            data = src.read_bytes()
            new_known[key] = sha256(data)
            if not dest.exists():
                report["new"].append(dest)
                if not args.dry_run:
                    dest.parent.mkdir(parents=True, exist_ok=True)
                    shutil.copy2(src, dest)
                continue
            cur = dest.read_bytes()
            if cur == data:
                report["unchanged"].append(dest)
                continue
            repo_path = (src_rel.rstrip("/") + "/" + rel.as_posix())
            pristine = known.get(key) == sha256(cur) or git_blob_sha(cur) in hist.get(repo_path, set())
            if pristine or force:
                stash(backup_root, dest)
                report["updated" if pristine else "forced"].append(dest)
                if not args.dry_run:
                    shutil.copy2(src, dest)
                continue
            if rel.name == "registry.yaml" and "knowledge" in src_rel:
                merged = merge_registry(cur.decode("utf-8", "ignore"), data.decode("utf-8", "ignore"))
                if merged is not None:
                    text, added = merged
                    if added:
                        stash(backup_root, dest)
                        report["merged"].append((dest, added))
                        if not args.dry_run:
                            dest.write_text(text, encoding="utf-8")
                    else:
                        report["customized"].append((dest, None))
                    continue
            if known.get(key) == sha256(data):
                # Upstream tidak berubah sejak instalasi terakhir: pengguna sudah pernah diberi tahu.
                report["customized"].append((dest, "known"))
                continue
            report["customized"].append((dest, stash(pending_root, dest, data)))

    if not args.dry_run:
        home.mkdir(parents=True, exist_ok=True)
        manifest_file.write_text(json.dumps({
            "version": args.version or manifest.get("version", ""),
            "installed_at": ts,
            "files": new_known,
        }, indent=2, sort_keys=True), encoding="utf-8")

    tag = "[DRY-RUN] " if args.dry_run else ""
    print(f"{tag}Upgrade aset: {prev_version} -> {args.version or '-'}")
    print(f"  baru {len(report['new'])} | tetap {len(report['unchanged'])} | diperbarui {len(report['updated'])} | "
          f"kustom dipertahankan {len(report['customized'])} | registry digabung {len(report['merged'])}"
          + (f" | DITIMPA paksa {len(report['forced'])}" if report["forced"] else ""))
    if report["updated"] or report["forced"] or report["merged"]:
        print(f"  Backup versi lama : {backup_root}")
    for dest, added in report["merged"]:
        print(f"  [merge] {dest}: +{', '.join(added)}")
    for dest in report["forced"]:
        print(f"  [force] {dest}")
    for dest, pending in report["customized"]:
        if pending is None:
            print(f"  [kustom] {dest} (tidak ada entri upstream baru untuk digabung)")
            continue
        if pending == "known":
            continue
        print(f"  [kustom] {dest}")
        print(f"           versi upstream baru: {pending}")
    if any(p not in (None, "known") for _, p in report["customized"]):
        print("  Tinjau perbedaannya (mis. `diff -u <kustom> <versi baru>`) lalu gabungkan manual bila perlu,")
        print("  atau jalankan ulang dengan TEAM_ORCH_ASSETS_FORCE=1 untuk menimpa (versi Anda dibackup).")
    return 0


if __name__ == "__main__":
    sys.exit(main())
