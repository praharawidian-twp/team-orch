#!/usr/bin/env python3
"""
test_agent_adapters.py - Unit test lapisan runtime-agnostic team-orch v1.3.0.

Mencakup:
  * agent_adapters: managed block rules, sync global/project (rules, skills, subagents, hooks),
    idempotensi, preservasi konfigurasi pihak lain, remove (uninstall), helper worker.
  * universal-guard.py: normalisasi payload 5 format runtime + pemeriksaan git/gate/heredoc.
  * herdr-orch v0.6.0: worker non-agy (herdr agent start --kind, slash per runtime).
Zero external dependency. HOME & TEAM_ORCH_HOME diarahkan ke direktori sementara.
"""

import importlib.util
import json
import os
import subprocess
import sys
import tempfile
import unittest
from importlib.machinery import SourceFileLoader
from pathlib import Path
from unittest.mock import patch

REPO_ROOT = Path(__file__).resolve().parent.parent
CMD_DIR = REPO_ROOT / "cmd"
GUARD = REPO_ROOT / ".agents" / "hooks" / "universal-guard.py"
sys.path.insert(0, str(CMD_DIR))

import agent_adapters as aa  # noqa: E402


def _load(name, path):
    loader = SourceFileLoader(name, str(path))
    spec = importlib.util.spec_from_loader(loader.name, loader)
    mod = importlib.util.module_from_spec(spec)
    loader.exec_module(mod)
    return mod


class _TempHome(unittest.TestCase):
    """Isolasi HOME + TEAM_ORCH_HOME + workspace."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.home = self.root / "home"
        self.home.mkdir()
        self.orch_home = self.home / ".gemini" / "team-orch"
        self._env = {k: os.environ.get(k) for k in ("HOME", "TEAM_ORCH_HOME", "TEAM_ORCH_WORKER_AGENT")}
        os.environ["HOME"] = str(self.home)
        os.environ["TEAM_ORCH_HOME"] = str(self.orch_home)
        os.environ.pop("TEAM_ORCH_WORKER_AGENT", None)
        # Instalasi minimal: guard + rules + skills disalin dari repo
        (self.orch_home / "hooks").mkdir(parents=True)
        for f in (REPO_ROOT / ".agents" / "hooks").glob("*.py"):
            (self.orch_home / "hooks" / f.name).write_text(f.read_text(encoding="utf-8"), encoding="utf-8")
        self.ws = self.root / "proj"
        (self.ws / ".agents").mkdir(parents=True)

    def tearDown(self):
        for k, v in self._env.items():
            if v is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = v
        self.tmp.cleanup()

    def sync(self, tools, scope="global", **kw):
        return aa.sync(tools=tools, scope=scope, workspace=self.ws, **kw)


class TestManagedBlock(unittest.TestCase):
    def test_create_append_update_legacy(self):
        block = f"{aa.BEGIN_MARK}\nRULES v1\n{aa.END_MARK}"
        new, act = aa.apply_managed_block(None, block, [])
        self.assertEqual(act, "create")
        user = "# Catatan pribadi\nJangan dihapus.\n"
        new, act = aa.apply_managed_block(user, block, [])
        self.assertEqual(act, "append")
        self.assertIn("Jangan dihapus.", new)
        block2 = block.replace("v1", "v2")
        new2, act = aa.apply_managed_block(new, block2, [])
        self.assertEqual(act, "update")
        self.assertIn("RULES v2", new2)
        self.assertNotIn("RULES v1", new2)
        self.assertIn("Jangan dihapus.", new2)
        _, act = aa.apply_managed_block(new2, block2, [])
        self.assertEqual(act, "unchanged")
        legacy = "# Agent Rules: Herdr Orchestration\nold framework rules"
        new3, act = aa.apply_managed_block(legacy, block, ["# Agent Rules: Herdr Orchestration"])
        self.assertEqual(act, "replace-legacy")
        self.assertNotIn("old framework rules", new3)


class TestSyncGlobal(_TempHome):
    def test_full_sync_all_runtimes(self):
        # Konfigurasi pihak lain yang harus dipertahankan
        (self.home / ".claude").mkdir()
        (self.home / ".claude" / "settings.json").write_text(json.dumps({
            "model": "opus",
            "hooks": {"SessionStart": [{"hooks": [{"type": "command", "command": "bash herdr-agent-state.sh session"}]}]},
        }))
        (self.home / ".claude" / "CLAUDE.md").write_text("# Preferensi saya\nSelalu jawab ringkas.\n")
        (self.home / ".codex").mkdir()
        (self.home / ".codex" / "hooks.json").write_text(json.dumps(
            {"hooks": {"SessionStart": [{"hooks": [{"type": "command", "command": "bash '/x/herdr.sh' session"}]}]}}))

        plan = self.sync("agy,claude,codex,gemini,cursor")
        self.assertTrue(plan.rows)

        claude_md = (self.home / ".claude" / "CLAUDE.md").read_text()
        self.assertIn("Selalu jawab ringkas.", claude_md)
        self.assertIn(aa.BEGIN_MARK, claude_md)
        self.assertIn("Aturan Inti Multi-Agen", claude_md)
        self.assertIn("Khusus Claude Code", claude_md)
        self.assertNotIn("{TEAM_ORCH_HOME}", claude_md)

        gem = (self.home / ".gemini" / "GEMINI.md").read_text()
        self.assertEqual(gem.count("Aturan Inti Multi-Agen"), 1, "core dirender sekali per file bersama")
        self.assertIn("Khusus Antigravity", gem)
        self.assertIn("Khusus Gemini CLI", gem)
        self.assertIn("Khusus OpenAI Codex", (self.home / ".codex" / "AGENTS.md").read_text())

        settings = json.loads((self.home / ".claude" / "settings.json").read_text())
        self.assertEqual(settings["model"], "opus")
        self.assertEqual(len(settings["hooks"]["SessionStart"]), 1)
        pre = settings["hooks"]["PreToolUse"]
        self.assertEqual(len(pre), 1)
        self.assertIn("universal-guard.py' --format claude", pre[0]["hooks"][0]["command"])
        self.assertIn("Bash(git push:*)", settings["permissions"]["deny"])

        codex = json.loads((self.home / ".codex" / "hooks.json").read_text())
        self.assertEqual(len(codex["hooks"]["SessionStart"]), 1)
        self.assertIn("--format codex", codex["hooks"]["PreToolUse"][0]["hooks"][0]["command"])

        cursor = json.loads((self.home / ".cursor" / "hooks.json").read_text())
        self.assertEqual(cursor["version"], 1)
        self.assertIn("--format cursor", cursor["hooks"]["beforeShellExecution"][0]["command"])
        self.assertIn("beforeReadFile", cursor["hooks"])

        agy = json.loads((self.home / ".gemini" / "config" / "hooks.json").read_text())
        self.assertIn("--format antigravity", agy["team-orch-guard"]["PreToolUse"][0]["hooks"][0]["command"])

        gsettings = json.loads((self.home / ".gemini" / "settings.json").read_text())
        self.assertIn("--format gemini", gsettings["hooks"]["BeforeTool"][0]["hooks"][0]["command"])

        link = self.home / ".claude" / "skills" / "agent-governance"
        self.assertTrue(link.is_symlink())
        self.assertTrue((link / "SKILL.md").is_file())
        self.assertTrue((self.home / ".codex" / "skills" / "team-orch-roles" / "SKILL.md").is_file())
        self.assertTrue((self.home / ".gemini" / "config" / "skills" / "team-orchestrator" / "SKILL.md").is_file())

        analyst = (self.home / ".claude" / "agents" / "analyst.md").read_text()
        self.assertIn("model: opus", analyst)
        self.assertIn(aa.SUBAGENT_MARK, analyst)
        self.assertIn("model: haiku", (self.home / ".claude" / "agents" / "documenter.md").read_text())

        # Idempoten
        plan2 = self.sync("agy,claude,codex,gemini,cursor")
        changed = [r for r in plan2.rows if r[2] not in ("unchanged",) and not r[2].startswith("skip")]
        self.assertEqual(changed, [], f"sync kedua seharusnya tanpa perubahan: {changed}")

        # Backup dibuat untuk file yang diubah
        self.assertTrue(any((self.orch_home / "backups").rglob("settings.json")))

    def test_dry_run_writes_nothing(self):
        self.sync("claude,codex", dry_run=True)
        self.assertFalse((self.home / ".claude").exists())
        self.assertFalse((self.home / ".codex").exists())

    def test_user_owned_skill_and_subagent_not_clobbered(self):
        own = self.home / ".claude" / "skills" / "agent-governance"
        own.mkdir(parents=True)
        (own / "SKILL.md").write_text("milik pengguna")
        (self.home / ".claude" / "agents").mkdir(parents=True)
        (self.home / ".claude" / "agents" / "coder.md").write_text("subagent coder buatan pengguna")
        self.sync("claude")
        self.assertEqual((own / "SKILL.md").read_text(), "milik pengguna")
        self.assertEqual((self.home / ".claude" / "agents" / "coder.md").read_text(), "subagent coder buatan pengguna")
        self.sync("claude", force=True)
        self.assertTrue(own.is_symlink())

    def test_existing_agy_skill_copy_kept_without_force(self):
        dst = self.home / ".gemini" / "config" / "skills" / "tech-lead-analyst"
        dst.mkdir(parents=True)
        (dst / "SKILL.md").write_text("---\nname: tech-lead-analyst\n---\nkustomisasi domain")
        self.sync("agy,claude")
        self.assertIn("kustomisasi domain", (dst / "SKILL.md").read_text())
        # Runtime lain berbagi salinan fisik yang sama (skill_sources mendahulukan salinan agy)
        self.assertEqual(os.readlink(self.home / ".claude" / "skills" / "tech-lead-analyst"), str(dst))

    def test_remove_reverts_and_preserves_third_party(self):
        (self.home / ".claude").mkdir()
        (self.home / ".claude" / "CLAUDE.md").write_text("# Preferensi saya\n")
        (self.home / ".claude" / "settings.json").write_text(json.dumps({
            "hooks": {"SessionStart": [{"hooks": [{"type": "command", "command": "bash herdr.sh"}]}]},
            "permissions": {"deny": ["Bash(rm -rf:*)"]}}))
        self.sync("claude,codex,cursor,agy")
        aa.remove(tools="claude,codex,cursor,agy", scope="global", workspace=self.ws)
        claude_md = (self.home / ".claude" / "CLAUDE.md").read_text()
        self.assertIn("Preferensi saya", claude_md)
        self.assertNotIn(aa.BEGIN_MARK, claude_md)
        settings = json.loads((self.home / ".claude" / "settings.json").read_text())
        self.assertNotIn("PreToolUse", settings.get("hooks", {}))
        self.assertEqual(settings["permissions"]["deny"], ["Bash(rm -rf:*)"])
        self.assertEqual(len(settings["hooks"]["SessionStart"]), 1)
        self.assertFalse((self.home / ".codex" / "AGENTS.md").exists(), "file yang hanya berisi blok dihapus")
        self.assertFalse((self.home / ".claude" / "skills" / "agent-governance").exists())
        self.assertFalse((self.home / ".claude" / "agents" / "analyst.md").exists())
        self.assertNotIn("team-orch-guard", json.loads((self.home / ".gemini" / "config" / "hooks.json").read_text()))
        self.assertEqual(json.loads((self.home / ".cursor" / "hooks.json").read_text())["hooks"], {})


class TestSyncProject(_TempHome):
    def test_project_scope_targets(self):
        self.sync("codex,generic,cursor,claude", scope="project")
        agents_md = (self.ws / "AGENTS.md").read_text()
        self.assertEqual(agents_md.count("Aturan Inti Multi-Agen"), 1)
        self.assertIn("Khusus OpenAI Codex", agents_md)
        self.assertIn("Agen Lain", agents_md)
        mdc = (self.ws / ".cursor" / "rules" / "team-orch.mdc").read_text()
        self.assertTrue(mdc.startswith("---\ndescription:"))
        self.assertIn("alwaysApply: true", mdc)
        self.assertTrue((self.ws / "CLAUDE.md").is_file())
        self.assertIn("--format claude", (self.ws / ".claude" / "settings.json").read_text())

    def test_project_scope_requires_workspace(self):
        empty = self.root / "bukan-workspace"
        empty.mkdir()
        prev = os.getcwd()
        os.chdir(empty)
        try:
            with self.assertRaises(ValueError):
                aa.sync(tools="claude", scope="project")
        finally:
            os.chdir(prev)


class TestWorkerHelpers(_TempHome):
    def test_model_resolution_and_launch(self):
        self.assertEqual(aa.resolve_worker_model("claude", "high"), "opus")
        self.assertEqual(aa.resolve_worker_model("claude", "low"), "haiku")
        self.assertEqual(aa.resolve_worker_model("claude", "claude-opus-5-5"), "claude-opus-5-5")
        self.assertEqual(aa.resolve_worker_model("agy", "high", agy_resolver=lambda t: f"gem-{t}"), "gem-high")
        launch = aa.build_launch("codex", "gpt-5.5")
        self.assertEqual(launch["herdr_kind"], "codex")
        self.assertEqual(launch["args"], ["-m", "gpt-5.5"])
        self.assertEqual(aa.build_launch("claude", None)["args"], [])
        self.assertIsNone(aa.slash_for("codex", "model", "gpt-5.5"))
        self.assertEqual(aa.slash_for("claude", "reset"), "/clear")
        self.assertEqual(aa.slash_for("agy", "model", "m1"), "/model m1")

    def test_worker_agent_precedence(self):
        self.assertEqual(aa.resolve_worker_agent(None, self.ws), "agy")
        os.environ["TEAM_ORCH_WORKER_AGENT"] = "codex"
        self.assertEqual(aa.resolve_worker_agent(None, self.ws), "codex")
        self.assertEqual(aa.resolve_worker_agent("Claude", self.ws), "claude")

    def test_workspace_override_registry(self):
        (self.ws / ".agents" / "config").mkdir(parents=True)
        (self.ws / ".agents" / "config" / "agent-runtimes.json").write_text(json.dumps(
            {"default_worker_agent": "claude", "runtimes": {"claude": {"worker": {"tier_models": {"high": "claude-opus-5-5"}}}}}))
        reg = aa.load_registry(self.ws)
        self.assertEqual(reg["default_worker_agent"], "claude")
        self.assertEqual(reg["runtimes"]["claude"]["worker"]["tier_models"]["high"], "claude-opus-5-5")
        self.assertEqual(reg["runtimes"]["claude"]["worker"]["tier_models"]["low"], "haiku")  # deep merge


class TestUniversalGuard(_TempHome):
    def guard(self, fmt, payload):
        r = subprocess.run([sys.executable, str(GUARD), "--format", fmt], input=json.dumps(payload),
                           capture_output=True, text=True, cwd=str(self.ws))
        return r.returncode == 2 or '"deny"' in r.stdout

    def cl(self, tool, ti):
        return {"tool_name": tool, "tool_input": ti, "cwd": str(self.ws)}

    def test_shell_policy_precision(self):
        deny = ["git commit -m x", "cd a && git push", "bash -lc 'git add .'", "echo $(git stash)",
                "git -C ../r rebase main", "git checkout -b f", "team-orch complete p",
                "FOO=1 team-orch knowledge approve d1", "sudo git reset --hard",
                "git tag v1.3.0", "git tag -a v1.3.0 -m rilis", "git tag -d v1.2.0", "git stash",
                "git stash pop", "git apply x.patch"]
        allow = ["git status", "git diff | head", "git log --oneline | grep commit", "echo 'jangan git commit'",
                 "team-orch status", "grep -rn complete .", "git checkout -- a.txt",
                 "cat > f.md <<'EOF'\nteam-orch approve x\ngit push\nEOF", "team-orch agents sync",
                 "git tag", "git tag -l 'v1.*'", "git tag --list", "git tag --contains HEAD",
                 "git tag --sort=-creatordate", "git tag -n5", "git stash list", "git stash show -p",
                 "git apply --check x.patch"]
        for c in deny:
            self.assertTrue(self.guard("claude", self.cl("Bash", {"command": c})), f"harus DENY: {c}")
        for c in allow:
            self.assertFalse(self.guard("claude", self.cl("Bash", {"command": c})), f"harus ALLOW: {c}")

    def test_file_policies_and_formats(self):
        ws = str(self.ws)
        self.assertTrue(self.guard("claude", self.cl("Write", {"file_path": ws + "/.agents/knowledge/topics/a.md", "content": "x"})))
        self.assertTrue(self.guard("claude", self.cl("Write", {"file_path": ws + "/.agents/tasks/active/p/01-requirements.md", "content": "# PRD"})))
        self.assertFalse(self.guard("claude", self.cl("Write", {"file_path": ws + "/.agents/tasks/active/p/01-requirements.md",
                                                                 "content": "## 0. Discovery Log & Tanya-Jawab Kebutuhan Pengguna\n## Referensi Boilerplate Resmi"})))
        self.assertTrue(self.guard("claude", self.cl("Read", {"file_path": ws + "/.env"})))
        # Token palsu disusun saat runtime agar string berformat token GitHub tidak tersimpan di repo
        # (menghindari false alarm secret scanning GitHub/scanner lain).
        fake_token = "gh" + "p_" + "Ab3D" * 9
        self.assertTrue(self.guard("claude", self.cl("Write", {"file_path": ws + "/a.py",
                                                                "content": f'T="{fake_token}"'})))
        # cmd/ di proyek non-framework TIDAK diblokir
        self.assertFalse(self.guard("claude", {"tool_name": "Write", "cwd": str(self.root),
                                               "tool_input": {"file_path": str(self.root / "goapp" / "cmd" / "main.go"), "content": "package main"}}))
        self.assertTrue(self.guard("codex", self.cl("Bash", {"command": ["bash", "-lc", "git push"]})))
        self.assertTrue(self.guard("codex", self.cl("apply_patch", {"command": "*** Begin Patch\n*** Add File: .agents/knowledge/topics/z.md\n+hi\n*** End Patch"})))
        self.assertFalse(self.guard("codex", self.cl("apply_patch", {"command": "*** Begin Patch\n*** Add File: src/z.py\n+print(1)\n*** End Patch"})))
        self.assertTrue(self.guard("gemini", {"hook_event_name": "BeforeTool", "tool_name": "run_shell_command",
                                              "tool_input": {"command": "git commit -am x"}, "cwd": ws}))
        self.assertTrue(self.guard("cursor", {"hook_event_name": "beforeShellExecution", "command": "git push", "cwd": ws}))
        self.assertFalse(self.guard("cursor", {"hook_event_name": "beforeShellExecution", "command": "ls", "cwd": ws}))
        self.assertTrue(self.guard("antigravity", {"toolCall": {"name": "run_command", "args": {"CommandLine": "git commit -m x"}}}))
        self.assertTrue(self.guard("auto", {"hook_event_name": "beforeShellExecution", "command": "team-orch approve p", "cwd": ws}))

    def test_output_contracts(self):
        p = self.cl("Bash", {"command": "git push"})
        r = subprocess.run([sys.executable, str(GUARD), "--format", "claude"], input=json.dumps(p), capture_output=True, text=True)
        self.assertEqual(r.returncode, 0)
        self.assertEqual(json.loads(r.stdout)["hookSpecificOutput"]["permissionDecision"], "deny")
        r = subprocess.run([sys.executable, str(GUARD), "--format", "codex"], input=json.dumps(p), capture_output=True, text=True)
        self.assertEqual(r.returncode, 2)
        self.assertIn("READ-ONLY GIT POLICY", r.stderr)
        c = {"hook_event_name": "beforeShellExecution", "command": "ls", "cwd": str(self.ws)}
        r = subprocess.run([sys.executable, str(GUARD), "--format", "cursor"], input=json.dumps(c), capture_output=True, text=True)
        self.assertEqual(json.loads(r.stdout), {"permission": "allow"})
        r = subprocess.run([sys.executable, str(GUARD), "--check-cmd", "git push"], capture_output=True, text=True)
        self.assertEqual(r.returncode, 1)
        self.assertFalse(json.loads(r.stdout)["allowed"])

    def test_meta_architect_marker_protected(self):
        fw = self.root / "fw"
        (fw / ".agents").mkdir(parents=True)
        (fw / "cmd").mkdir()
        (fw / "cmd" / "team-orch").write_text("#!/usr/bin/env python3\n")
        target = str(fw / "cmd" / "x.py")
        payload = {"tool_name": "Write", "tool_input": {"file_path": target, "content": "x"}, "cwd": str(fw)}
        self.assertTrue(self.guard("claude", payload), "cmd/ framework terkunci tanpa marker")
        self.assertTrue(self.guard("claude", {"tool_name": "Bash", "cwd": str(fw),
                                              "tool_input": {"command": "touch .agents/.meta-architect-session"}}))
        (fw / ".agents" / ".meta-architect-session").write_text("")
        self.assertFalse(self.guard("claude", payload), "marker manusia membuka cmd/ framework")
        old = os.path.getmtime(fw / ".agents" / ".meta-architect-session") - 9 * 3600
        os.utime(fw / ".agents" / ".meta-architect-session", (old, old))
        self.assertTrue(self.guard("claude", payload), "marker kedaluwarsa setelah 8 jam")


class TestFrameworkGenericity(unittest.TestCase):
    """Framework harus generik: hal spesifik Pengguna diresolusi dari domain aktif, bukan di-hardcode.
    (Sengaja TIDAK memakai daftar kata institusi agar kata tersebut tidak ikut tersimpan di repo.)"""

    def _framework_files(self):
        out = subprocess.run(["git", "ls-files", "--cached", "--others", "--exclude-standard"],
                             cwd=REPO_ROOT, capture_output=True, text=True)
        if out.returncode != 0:
            self.skipTest("bukan repo git")
        skip_ext = (".docx", ".xlsx", ".pptx", ".pdf", ".png", ".jpg", ".pyc")
        return [REPO_ROOT / f for f in out.stdout.splitlines() if f and not f.endswith(skip_ext)]

    def test_workflows_use_domain_boilerplate_refs(self):
        from comm_io import load_simple_yaml
        for wf in sorted((REPO_ROOT / ".agents" / "workflows").glob("*.yaml")):
            data = load_simple_yaml(wf) or {}
            services = ((data.get("split_deployment_invariants") or {}).get("isolated_services")) or []
            for svc in services:
                self.assertNotIn("boilerplate", svc,
                                 f"{wf.name}: service '{svc.get('id')}' meng-hardcode boilerplate; pakai boilerplate_ref")
            if any("boilerplate_ref" in s for s in services):
                res = data.get("boilerplate_resolution") or {}
                self.assertEqual(res.get("source"), "active_domain", wf.name)
                self.assertEqual(res.get("on_missing"), "ask_user", wf.name)
                self.assertEqual(res.get("persist_to"), "user_domain", wf.name)

    def test_no_machine_specific_absolute_paths(self):
        import re as _re
        pat = _re.compile(r"(/Users/|/home/)(?!<|\[|\.\.\.|user\b|username\b|you\b|name\b)[A-Za-z0-9._-]+/")
        offenders = []
        for f in self._framework_files():
            if f.name == Path(__file__).name:
                continue
            try:
                txt = f.read_text(encoding="utf-8")
            except (UnicodeDecodeError, OSError):
                continue
            for i, line in enumerate(txt.splitlines(), 1):
                if pat.search(line):
                    offenders.append(f"{f.relative_to(REPO_ROOT)}:{i}")
        self.assertEqual(offenders, [], f"Path absolut spesifik mesin ditemukan: {offenders[:10]}")

    def test_core_rules_state_generic_principle(self):
        core = (REPO_ROOT / ".agents" / "rules" / "core.md").read_text(encoding="utf-8")
        self.assertIn("Framework Generik, Domain Spesifik", core)
        self.assertIn("tanyakan Pengguna", core)


class TestHerdrMultiRuntime(_TempHome):
    def setUp(self):
        super().setUp()
        self.herdr = _load("herdr_orch_multi", CMD_DIR / "herdr-orch")
        self.state_file = self.root / ".pane-state.json"
        os.environ["HERDR_PANE_STATE_FILE"] = str(self.state_file)
        os.environ["HERDR_PANE_ID"] = "w1:p1"

    def tearDown(self):
        os.environ.pop("HERDR_PANE_STATE_FILE", None)
        super().tearDown()

    def _fake(self, has_agent):
        calls = []
        state = {"started": not has_agent}

        def fake(args, timeout=15):
            calls.append(args)
            if args[:2] == ["agent", "get"]:
                if has_agent or len([c for c in calls if c[:2] == ["agent", "start"]]):
                    return 0, "active", ""
                return 1, "", "no agent"
            return 0, "OK", ""
        return calls, fake

    def test_delegate_starts_claude_worker_with_tier_model(self):
        calls, fake = self._fake(has_agent=False)
        with patch.object(self.herdr, "run_herdr_cmd", side_effect=fake), patch.object(self.herdr.time, "sleep"):
            res = self.herdr.delegate_task("w1:p2", "kerjakan stage", model="gemini-x-high", tier="high",
                                           role="analyst", agent="claude", allow_self=True)
        self.assertEqual(res["status"], "success")
        start = [c for c in calls if c[:2] == ["agent", "start"]][0]
        self.assertIn("--kind", start)
        self.assertEqual(start[start.index("--kind") + 1], "claude")
        self.assertEqual(start[-2:], ["--model", "opus"])
        st = json.loads(self.state_file.read_text())
        self.assertEqual(st["w1:p2"]["active_agent"], "claude")
        self.assertEqual(res["lifecycle_actions"]["agent"], "claude")

    def test_role_change_uses_runtime_reset_and_skips_unsupported_model_switch(self):
        self.state_file.write_text(json.dumps({"w1:p2": {"active_agent": "codex", "active_role": "coder",
                                                         "active_model": "gpt-5.4-mini", "task_count_since_compact": 0}}))
        calls, fake = self._fake(has_agent=True)
        with patch.object(self.herdr, "run_herdr_cmd", side_effect=fake):
            res = self.herdr.delegate_task("w1:p2", "review", tier="high", role="analyst",
                                           reset_on_role_change=True, allow_self=True)
        prompts = [c[3] for c in calls if c[:2] == ["agent", "prompt"]]
        self.assertIn("/new", prompts)  # codex reset
        self.assertFalse(any(p.startswith("/model") for p in prompts), "codex tidak punya /model <x>")
        self.assertEqual(res["lifecycle_actions"].get("model_switch_unsupported"), "gpt-5.5")

    def test_claude_reset_is_clear(self):
        self.state_file.write_text(json.dumps({"w1:p2": {"active_agent": "claude"}}))
        calls, fake = self._fake(has_agent=True)
        with patch.object(self.herdr, "run_herdr_cmd", side_effect=fake):
            self.herdr.reset_pane("w1:p2")
        self.assertEqual([c[3] for c in calls if c[:2] == ["agent", "prompt"]], ["/clear"])

    def test_default_agy_unchanged(self):
        calls, fake = self._fake(has_agent=False)
        with patch.object(self.herdr, "run_herdr_cmd", side_effect=fake), patch.object(self.herdr.time, "sleep"):
            self.herdr.delegate_task("w1:p2", "x", model="gemini-3.8-flash-high", allow_self=True)
        start = [c for c in calls if c[:2] == ["agent", "start"]][0]
        self.assertEqual(start[start.index("--kind") + 1], "agy")
        self.assertIn("--dangerously-skip-permissions", start)


if __name__ == "__main__":
    unittest.main()
