#!/usr/bin/env python3
"""Unit test installer/sync_assets.py: upgrade aman yang mempertahankan kustomisasi pengguna."""
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
SYNC = REPO_ROOT / "installer" / "sync_assets.py"

REG_V1 = 'version: "1.0.0"\nknowledge_catalog:\n  - id: "a"\n    title: "A"\n    file: "topics/a.md"\n'
REG_V2 = REG_V1 + '  - id: "b"\n    title: "B"\n    file: "topics/b.md"\n    access: "*"\n'


class TestSyncAssets(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="sync_assets_"))
        self.repo = self.tmp / "repo"          # bukan repo git: deteksi hanya lewat manifest
        self.home = self.tmp / "install"
        self.src = self.repo / ".agents"
        self.write(self.src / "roles" / "coder.yaml", "id: coder\nv: 1\n")
        self.write(self.src / "config" / "models.yaml", "tier: v1\n")
        self.write(self.src / "knowledge" / "registry.yaml", REG_V1)

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    @staticmethod
    def write(path: Path, text: str):
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")

    def run_sync(self, *extra, env=None):
        maps = []
        for d in ("roles", "config", "knowledge"):
            maps += ["--map", f".agents/{d}={self.home / d}"]
        e = dict(os.environ)
        e.pop("TEAM_ORCH_ASSETS_FORCE", None)
        e.update(env or {})
        res = subprocess.run([sys.executable, str(SYNC), "--repo", str(self.repo), "--install-dir", str(self.home),
                              "--version", "vT", *maps, *extra], capture_output=True, text=True, env=e)
        self.assertEqual(res.returncode, 0, res.stderr)
        return res.stdout

    def dest(self, rel):
        return (self.home / rel).read_text(encoding="utf-8")

    def pending_dirs(self):
        p = self.home / "upgrade-pending"
        return sorted(p.iterdir()) if p.exists() else []

    def test_fresh_install_then_idempotent(self):
        out = self.run_sync()
        self.assertIn("baru 3", out)
        self.assertEqual(self.dest("roles/coder.yaml"), "id: coder\nv: 1\n")
        self.assertTrue((self.home / ".install-manifest.json").is_file())
        self.assertIn("tetap 3", self.run_sync())

    def test_upgrade_updates_untouched_and_keeps_customized(self):
        self.run_sync()
        self.write(self.home / "config" / "models.yaml", "tier: MILIK-PENGGUNA\n")      # kustomisasi
        self.write(self.home / "roles" / "my-role.yaml", "id: my-role\n")                 # file milik pengguna
        self.write(self.src / "roles" / "coder.yaml", "id: coder\nv: 2\n")                # rilis baru
        self.write(self.src / "config" / "models.yaml", "tier: v2\n")

        out = self.run_sync()
        self.assertEqual(self.dest("roles/coder.yaml"), "id: coder\nv: 2\n")            # diperbarui
        self.assertEqual(self.dest("config/models.yaml"), "tier: MILIK-PENGGUNA\n")      # dipertahankan
        self.assertEqual(self.dest("roles/my-role.yaml"), "id: my-role\n")               # tak disentuh
        pend = self.pending_dirs()
        self.assertEqual(len(pend), 1)
        self.assertEqual((pend[0] / "config" / "models.yaml").read_text(), "tier: v2\n")
        backups = list((self.home / "backups").glob("upgrade-*/roles/coder.yaml"))
        self.assertEqual([b.read_text() for b in backups], ["id: coder\nv: 1\n"])
        self.assertIn("[kustom]", out)

        # Jalankan ulang tanpa rilis baru: tidak ada pending baru (pengguna sudah diberi tahu).
        self.run_sync()
        self.assertEqual(len(self.pending_dirs()), 1)

    def test_no_manifest_and_no_git_is_conservative(self):
        self.write(self.home / "roles" / "coder.yaml", "id: coder\nv: lama-tak-dikenal\n")
        self.run_sync()
        self.assertEqual(self.dest("roles/coder.yaml"), "id: coder\nv: lama-tak-dikenal\n")
        self.assertEqual(len(self.pending_dirs()), 1)

    def test_force_overwrites_with_backup(self):
        self.run_sync()
        self.write(self.home / "config" / "models.yaml", "tier: MILIK-PENGGUNA\n")
        self.write(self.src / "config" / "models.yaml", "tier: v2\n")
        self.run_sync(env={"TEAM_ORCH_ASSETS_FORCE": "1"})
        self.assertEqual(self.dest("config/models.yaml"), "tier: v2\n")
        backups = list((self.home / "backups").glob("upgrade-*/config/models.yaml"))
        self.assertEqual([b.read_text() for b in backups], ["tier: MILIK-PENGGUNA\n"])

    def test_dry_run_changes_nothing(self):
        out = self.run_sync("--dry-run")
        self.assertIn("[DRY-RUN]", out)
        self.assertFalse(self.home.exists())

    def test_customized_registry_gets_new_upstream_entries_merged(self):
        self.run_sync()
        self.write(self.home / "knowledge" / "registry.yaml",
                   REG_V1 + '  - id: "tim-sop"\n    title: "SOP Tim"\n    file: "topics/tim-sop.md"\n')
        self.write(self.src / "knowledge" / "registry.yaml", REG_V2)
        out = self.run_sync()
        reg = self.dest("knowledge/registry.yaml")
        self.assertIn('id: "tim-sop"', reg)                      # entri pengguna tetap
        self.assertIn('id: "b"', reg)                            # entri upstream baru ditambahkan
        self.assertEqual(reg.count('id: "a"'), 1)                # tanpa duplikasi
        self.assertIn("[merge]", out)

    def test_git_history_marks_old_release_as_pristine(self):
        if shutil.which("git") is None:
            self.skipTest("git tidak tersedia")
        g = ["git", "-C", str(self.repo), "-c", "user.name=t", "-c", "user.email=t@example.com"]
        subprocess.run(g[:3] + ["init", "-q"], check=True)
        subprocess.run(g + ["add", "-A"], check=True)
        subprocess.run(g + ["commit", "-qm", "v1"], check=True)
        # Instalasi lama (tanpa manifest) berisi file rilis v1 yang tidak diubah.
        self.write(self.home / "roles" / "coder.yaml", "id: coder\nv: 1\n")
        self.write(self.src / "roles" / "coder.yaml", "id: coder\nv: 2\n")
        self.run_sync()
        self.assertEqual(self.dest("roles/coder.yaml"), "id: coder\nv: 2\n")
        self.assertEqual(self.pending_dirs(), [])


if __name__ == "__main__":
    unittest.main()
