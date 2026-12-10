#!/usr/bin/env python3
"""Resolusi workflow: lokal (.agents/workflows) -> global (~/.gemini/team-orch/workflows) -> default bawaan."""
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
TEAM_ORCH = REPO_ROOT / "cmd" / "team-orch"


def wf_yaml(wf_id: str, name: str) -> str:
    return (
        f'workflow_id: "{wf_id}"\n'
        f'name: "{name}"\n'
        'description: "uji"\n'
        'stages:\n'
        '  - id: "requirement"\n'
        '    name: "Req"\n'
        '    role: "project-manager"\n'
        '    input_artifacts: []\n'
        '    output_artifacts:\n'
        '      - "01-requirements.md"\n'
    )


class TestWorkflowResolution(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="wf_resolution_"))
        self.home = self.tmp / "home"
        self.ws = self.tmp / "ws"
        self.global_wf = self.home / ".gemini" / "team-orch" / "workflows"
        self.local_wf = self.ws / ".agents" / "workflows"
        self.global_wf.mkdir(parents=True)
        self.local_wf.mkdir(parents=True)
        (self.ws / ".agents" / "tasks" / "active").mkdir(parents=True)
        self.env = dict(os.environ, HOME=str(self.home))
        self.env.pop("TEAM_ORCH_DOMAIN", None)
        (self.global_wf / "global-alpha.yaml").write_text(wf_yaml("global-alpha", "Global Alpha"), encoding="utf-8")
        (self.global_wf / "shared.yaml").write_text(wf_yaml("shared", "Shared GLOBAL"), encoding="utf-8")

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def orch(self, *args):
        res = subprocess.run([sys.executable, str(TEAM_ORCH), *args], cwd=self.ws, env=self.env,
                             capture_output=True, text=True)
        self.assertEqual(res.returncode, 0, res.stderr + res.stdout)
        return res.stdout

    def test_global_workflows_found_when_local_dir_empty(self):
        out = self.orch("workflow", "list")
        self.assertIn("global-alpha", out)
        self.assertIn("shared", out)
        self.assertIn("GLOBAL ALPHA", self.orch("workflow", "show", "global-alpha").upper())

    def test_local_custom_workflow_merged_and_overrides_global_id(self):
        (self.local_wf / "my-custom.yaml").write_text(wf_yaml("my-custom", "Custom Lokal"), encoding="utf-8")
        (self.local_wf / "shared.yaml").write_text(wf_yaml("shared", "Shared LOKAL"), encoding="utf-8")
        out = self.orch("workflow", "list")
        self.assertIn("my-custom", out)
        self.assertIn("global-alpha", out)
        self.assertEqual(out.count("Shared LOKAL") + out.count("SHARED LOKAL"), 1)
        self.assertNotIn("Shared GLOBAL", out)
        self.assertIn("SHARED LOKAL", self.orch("workflow", "show", "shared").upper())

    def test_unknown_or_unsafe_id_falls_back_to_default(self):
        self.assertIn("standard-software-house", self.orch("workflow", "show", "tidak-ada"))
        self.assertIn("standard-software-house", self.orch("workflow", "show", "../../etc/passwd"))

    def test_init_project_with_global_workflow(self):
        self.orch("init", "proj-x", "--workflow", "global-alpha")
        manifest = (self.ws / ".agents" / "tasks" / "active" / "proj-x" / "project.yaml").read_text(encoding="utf-8")
        self.assertIn("global-alpha", manifest)


if __name__ == "__main__":
    unittest.main()
