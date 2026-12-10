#!/usr/bin/env python3
"""
agent_adapters.py - Lapisan adapter runtime agen untuk team-orch (v1.3.0).

Menjadikan team-orch standar lintas runtime agen AI (Antigravity, Claude Code,
Codex, Gemini CLI, Cursor, dan agen lain yang membaca AGENTS.md):

  * Satu sumber aturan  : rules/core.md (+ addendum per runtime di rules/adapters/)
  * Satu katalog skill  : skills/<name>/SKILL.md  -> di-link/copy ke direktori skill runtime
  * Satu katalog role   : roles/<role>.md/.yaml   -> subagent native (bila runtime mendukung)
  * Satu guardrail      : hooks/universal-guard.py -> hook pre-tool tiap runtime
  * Satu registry       : config/agent-runtimes.json (juga dipakai herdr-orch untuk worker)

Dipakai oleh `team-orch agents ...`, `team-orch guard check`, dan `herdr-orch`.
Zero dependency (stdlib saja).
"""

import json
import os
import re
import shutil
import subprocess
import sys
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

BEGIN_MARK = "<!-- team-orch:begin (dikelola oleh `team-orch agents sync`; edit rules/core.md, bukan blok ini) -->"
END_MARK = "<!-- team-orch:end -->"
_BLOCK_RE = re.compile(r"<!-- team-orch:begin[^\n]*-->.*?<!-- team-orch:end -->", re.S)
SUBAGENT_MARK = "<!-- team-orch:managed-subagent -->"
GUARD_SCRIPT = "universal-guard.py"
GUARD_SIGNATURES = ("universal-guard.py", "claude_guard.py")
TIERS = ("low", "medium", "high")


# ---------------------------------------------------------------------------
# Lokasi
# ---------------------------------------------------------------------------

def team_orch_home() -> Path:
    return Path(os.environ.get("TEAM_ORCH_HOME", str(Path.home() / ".gemini" / "team-orch"))).expanduser()


def find_workspace(start: Optional[Path] = None) -> Optional[Path]:
    p = (start or Path.cwd()).resolve()
    for cand in [p, *p.parents]:
        if (cand / ".agents").is_dir():
            return cand
    return None


def _repo_dir() -> Optional[Path]:
    """Repo framework (bila modul dijalankan dari repo, bukan dari instalasi global)."""
    here = Path(__file__).resolve().parent
    root = here.parent
    if (root / ".agents" / "config" / "agent-runtimes.json").is_file() and (here / "team-orch").is_file():
        return root
    return None


def asset_bases(scope: str, workspace: Optional[Path]) -> List[Path]:
    """Urutan pencarian aset (rules/skills/roles/hooks/config).

    global : TEAM_ORCH_HOME dulu (agar file global menunjuk instalasi stabil), lalu repo.
    project: .agents/ workspace dulu, lalu TEAM_ORCH_HOME, lalu repo.
    """
    bases: List[Path] = []
    home = team_orch_home()
    repo = _repo_dir()
    if scope == "project" and workspace:
        bases.append(workspace / ".agents")
    bases.append(home)
    if repo:
        bases.append(repo / ".agents")
    seen, out = set(), []
    for b in bases:
        if str(b) not in seen:
            seen.add(str(b))
            out.append(b)
    return out


def find_asset(rel: str, scope: str, workspace: Optional[Path]) -> Optional[Path]:
    for base in asset_bases(scope, workspace):
        cand = base / rel
        if cand.exists():
            return cand
    return None


def find_skill(name: str, reg: Dict[str, Any], scope: str, workspace: Optional[Path]) -> Optional[Path]:
    """Sumber skill: workspace (scope project) -> registry.skill_sources -> aset framework."""
    cands: List[Path] = []
    if scope == "project" and workspace:
        cands.append(workspace / ".agents" / "skills" / name)
    for src in reg.get("skill_sources", []) or []:
        d = expand(src, "global", workspace)
        if d:
            cands.append(d / name)
    for base in asset_bases(scope, workspace):
        cands.append(base / "skills" / name)
    for c in cands:
        if (c / "SKILL.md").is_file():
            return c
    return None


def guard_path(scope: str, workspace: Optional[Path]) -> Path:
    found = find_asset(f"hooks/{GUARD_SCRIPT}", scope, workspace)
    return found or (team_orch_home() / "hooks" / GUARD_SCRIPT)


def expand(path: Optional[str], scope: str, workspace: Optional[Path]) -> Optional[Path]:
    if not path:
        return None
    path = path.replace("{TEAM_ORCH_HOME}", str(team_orch_home()))
    p = Path(path).expanduser()
    if scope == "project" and not p.is_absolute():
        if not workspace:
            return None
        p = workspace / p
    return p


def display_home() -> str:
    h = str(team_orch_home())
    home = str(Path.home())
    return "~" + h[len(home):] if h.startswith(home) else h


# ---------------------------------------------------------------------------
# Registry
# ---------------------------------------------------------------------------

def _deep_merge(base: Dict[str, Any], over: Dict[str, Any]) -> Dict[str, Any]:
    out = dict(base)
    for k, v in over.items():
        if isinstance(v, dict) and isinstance(out.get(k), dict):
            out[k] = _deep_merge(out[k], v)
        else:
            out[k] = v
    return out


def load_registry(workspace: Optional[Path] = None) -> Dict[str, Any]:
    """Registry efektif: repo/global default, ditimpa override workspace."""
    candidates: List[Path] = []
    repo = _repo_dir()
    home_cfg = team_orch_home() / "config" / "agent-runtimes.json"
    if home_cfg.is_file():
        candidates.append(home_cfg)
    elif repo:
        candidates.append(repo / ".agents" / "config" / "agent-runtimes.json")
    ws = workspace if workspace is not None else find_workspace()
    if ws:
        local = ws / ".agents" / "config" / "agent-runtimes.json"
        if local.is_file() and local not in candidates:
            candidates.append(local)
    reg: Dict[str, Any] = {"runtimes": {}}
    for c in candidates:
        try:
            reg = _deep_merge(reg, json.loads(c.read_text(encoding="utf-8")))
        except Exception as exc:  # registry rusak tidak boleh menjatuhkan CLI
            print(f"[!] Gagal membaca {c}: {exc}", file=sys.stderr)
    return reg


def runtime_ids(reg: Dict[str, Any]) -> List[str]:
    return list(reg.get("runtimes", {}).keys())


def detect_runtime(spec: Dict[str, Any]) -> Tuple[bool, List[str]]:
    hits: List[str] = []
    det = spec.get("detect", {}) or {}
    for b in det.get("binaries", []) or []:
        w = shutil.which(b)
        if w:
            hits.append(w)
    for p in det.get("paths", []) or []:
        if Path(p).expanduser().exists():
            hits.append(str(Path(p).expanduser()))
    return bool(hits), hits


# ---------------------------------------------------------------------------
# Worker spec (dipakai herdr-orch)
# ---------------------------------------------------------------------------

def resolve_worker_agent(explicit: Optional[str] = None, workspace: Optional[Path] = None) -> str:
    if explicit:
        return explicit.strip().lower()
    env = os.environ.get("TEAM_ORCH_WORKER_AGENT")
    if env:
        return env.strip().lower()
    return str(load_registry(workspace).get("default_worker_agent", "agy")).lower()


def get_worker_spec(agent: str, workspace: Optional[Path] = None) -> Dict[str, Any]:
    reg = load_registry(workspace)
    spec = (reg.get("runtimes", {}).get(agent) or {}).get("worker")
    if not spec:
        raise ValueError(f"Runtime '{agent}' tidak punya konfigurasi worker di agent-runtimes.json")
    return spec


def resolve_worker_model(agent: str, tier_or_model: Optional[str], agy_resolver=None,
                         workspace: Optional[Path] = None) -> Optional[str]:
    """Tier -> model untuk runtime worker. Model eksplisit (bukan nama tier) diteruskan apa adanya,
    kecuali model agy/gemini-x dikirim ke runtime non-agy (diganti padanan tier)."""
    if not tier_or_model:
        return None
    val = str(tier_or_model).strip()
    spec = get_worker_spec(agent, workspace)
    if spec.get("model_source") == "models.yaml":
        if val.lower() in TIERS and agy_resolver:
            return agy_resolver(val.lower())
        return val
    tier_models = spec.get("tier_models", {}) or {}
    if val.lower() in TIERS:
        return tier_models.get(val.lower())
    return val


def build_launch(agent: str, model: Optional[str], workspace: Optional[Path] = None) -> Dict[str, Any]:
    spec = get_worker_spec(agent, workspace)
    args: List[str] = []
    raw = spec.get("launch_args", []) or []
    i = 0
    while i < len(raw):
        a = raw[i]
        if "{model}" in a:
            if model:
                args.append(a.replace("{model}", model))
            elif args and args[-1].startswith("-"):
                args.pop()  # buang flag model tanpa nilai
        else:
            args.append(a)
        i += 1
    fallback = spec.get("fallback_command", "")
    if model:
        fallback = fallback.replace("{model}", model)
    else:
        fallback = re.sub(r"\s+-{1,2}[\w-]+\s+\{model\}", "", fallback).replace("{model}", "")
    return {"herdr_kind": spec.get("herdr_kind", agent), "args": args, "fallback_command": fallback.strip(),
            "slash": spec.get("slash", {}) or {}}


def slash_for(agent: str, action: str, model: Optional[str] = None,
              workspace: Optional[Path] = None) -> Optional[str]:
    try:
        tmpl = (get_worker_spec(agent, workspace).get("slash") or {}).get(action)
    except ValueError:
        tmpl = {"reset": "/new", "compact": "/compact", "model": "/model {model}"}.get(action)
    if not tmpl:
        return None
    return tmpl.replace("{model}", model or "")


# ---------------------------------------------------------------------------
# Rendering aturan
# ---------------------------------------------------------------------------

def render_rules(runtimes: List[str], reg: Dict[str, Any], scope: str, workspace: Optional[Path]) -> str:
    core_rel = reg.get("canonical_rules", "rules/core.md")
    core = find_asset(core_rel, scope, workspace)
    if not core:
        raise FileNotFoundError(f"Aturan inti '{core_rel}' tidak ditemukan (cek instalasi team-orch).")
    parts = [core.read_text(encoding="utf-8").strip()]
    seen = set()
    for rid in runtimes:
        add_rel = ((reg["runtimes"].get(rid) or {}).get("rules") or {}).get("addendum")
        if add_rel and add_rel not in seen:
            seen.add(add_rel)
            add = find_asset(add_rel, scope, workspace)
            if add:
                parts.append(add.read_text(encoding="utf-8").strip())
    body = "\n\n".join(parts).replace("{TEAM_ORCH_HOME}", display_home())
    return f"{BEGIN_MARK}\n{body}\n{END_MARK}"


def apply_managed_block(existing: Optional[str], block: str, legacy_signatures: List[str],
                        prefix: str = "") -> Tuple[str, str]:
    """Return (konten_baru, aksi). Hanya blok bertanda yang diganti; konten pengguna dipertahankan."""
    if existing is None or not existing.strip():
        return prefix + block + "\n", "create"
    if _BLOCK_RE.search(existing):
        new = _BLOCK_RE.sub(lambda _m: block, existing, count=1)
        return new, ("unchanged" if new == existing else "update")
    head = existing.lstrip()[:400]
    if any(sig and sig in head for sig in legacy_signatures):
        return prefix + block + "\n", "replace-legacy"
    return existing.rstrip() + "\n\n" + block + "\n", "append"


# ---------------------------------------------------------------------------
# Operasi file (dry-run aware, dengan backup)
# ---------------------------------------------------------------------------

class Plan:
    def __init__(self, dry_run: bool):
        self.dry_run = dry_run
        self.rows: List[Tuple[str, str, str, str]] = []
        self.stamp = datetime.now().strftime("%Y%m%d-%H%M%S")

    def add(self, runtime: str, component: str, action: str, target: Any) -> None:
        self.rows.append((runtime, component, action, str(target)))

    def backup(self, path: Path) -> None:
        if self.dry_run or not path.exists():
            return
        dest = team_orch_home() / "backups" / self.stamp / str(path.resolve()).lstrip("/")
        dest.parent.mkdir(parents=True, exist_ok=True)
        if path.is_dir() and not path.is_symlink():
            shutil.copytree(path, dest, symlinks=True, dirs_exist_ok=True)
        else:
            shutil.copy2(path, dest, follow_symlinks=False)

    def write_text(self, path: Path, content: str) -> None:
        if self.dry_run:
            return
        path.parent.mkdir(parents=True, exist_ok=True)
        self.backup(path)
        tmp = path.with_name(path.name + ".team-orch.tmp")
        tmp.write_text(content, encoding="utf-8")
        os.replace(tmp, path)


def _read(path: Path) -> Optional[str]:
    try:
        return path.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError):
        return None


def _load_json(path: Path, default: Any) -> Any:
    txt = _read(path)
    if not txt or not txt.strip():
        return default
    return json.loads(txt)


# ---------------------------------------------------------------------------
# Sync komponen
# ---------------------------------------------------------------------------

def sync_rules(plan: Plan, reg: Dict[str, Any], runtimes: List[str], scope: str, ws: Optional[Path]) -> None:
    groups: Dict[str, List[str]] = {}
    for rid in runtimes:
        target = ((reg["runtimes"][rid].get("rules") or {}).get(scope))
        p = expand(target, scope, ws)
        if p:
            groups.setdefault(str(p), []).append(rid)
        else:
            plan.add(rid, "rules", "skip (tidak ada target untuk scope ini)", "-")
    for target, rids in groups.items():
        path = Path(target)
        legacy: List[str] = []
        prefix = ""
        for rid in rids:
            r = reg["runtimes"][rid].get("rules") or {}
            legacy += r.get("legacy_signatures", []) or []
            prefix = prefix or r.get("frontmatter", "") or ""
        block = render_rules(rids, reg, scope, ws)
        existing = _read(path)
        if prefix and existing and not existing.startswith("---"):
            existing = prefix + existing
        new, action = apply_managed_block(existing, block, legacy, prefix)
        plan.add("+".join(rids), "rules", action, path)
        if action != "unchanged":
            plan.write_text(path, new)


def sync_skills(plan: Plan, reg: Dict[str, Any], rid: str, scope: str, ws: Optional[Path], force: bool) -> None:
    sk = reg["runtimes"][rid].get("skills")
    if not sk:
        return
    dest_root = expand(sk.get(scope), scope, ws)
    if not dest_root:
        return
    mode = sk.get("mode", "symlink")
    for name in reg.get("shared_skills", []):
        src = find_skill(name, reg, scope, ws)
        if not src or not (src / "SKILL.md").is_file():
            plan.add(rid, f"skill:{name}", "skip (sumber tidak ditemukan)", "-")
            continue
        dst = dest_root / name
        try:
            if dst.resolve() == src.resolve() and not dst.is_symlink():
                plan.add(rid, f"skill:{name}", "skip (sumber = tujuan)", dst)
                continue
        except OSError:
            pass
        if mode == "symlink":
            if dst.is_symlink():
                if os.readlink(dst) == str(src):
                    plan.add(rid, f"skill:{name}", "unchanged", dst)
                    continue
                action = "relink"
            elif dst.exists():
                if not force:
                    plan.add(rid, f"skill:{name}", "skip (direktori milik pengguna; pakai --force)", dst)
                    continue
                action = "replace-dir-with-link"
            else:
                action = "link"
            plan.add(rid, f"skill:{name}", action, dst)
            if not plan.dry_run:
                dest_root.mkdir(parents=True, exist_ok=True)
                if dst.is_symlink() or dst.is_file():
                    dst.unlink()
                elif dst.exists():
                    plan.backup(dst)
                    shutil.rmtree(dst)
                os.symlink(src, dst)
        else:  # copy (tidak pernah menimpa salinan yang ada tanpa --force: bisa berisi kustomisasi domain)
            if dst.exists() and not force:
                plan.add(rid, f"skill:{name}", "skip (sudah ada; --force untuk menimpa)", dst)
                continue
            action = "update-copy" if dst.exists() else "copy"
            plan.add(rid, f"skill:{name}", action, dst)
            if not plan.dry_run:
                dest_root.mkdir(parents=True, exist_ok=True)
                if dst.is_symlink() or dst.is_file():
                    dst.unlink()
                elif dst.exists():
                    plan.backup(dst)
                    shutil.rmtree(dst)
                shutil.copytree(src, dst, symlinks=False)


def _role_catalog(scope: str, ws: Optional[Path]) -> Dict[str, Dict[str, str]]:
    """role_id -> {md, yaml, tier, description}; role lokal workspace menimpa global."""
    dirs: List[Path] = []
    for base in reversed(asset_bases(scope, ws)):
        d = base / "roles"
        if d.is_dir():
            dirs.append(d)
    roles: Dict[str, Dict[str, str]] = {}
    for d in dirs:
        for y in sorted(d.glob("*.yaml")):
            txt = _read(y) or ""
            def grab(key: str) -> str:
                m = re.search(rf'^{key}:\s*"?([^"\n]*)"?\s*$', txt, re.M)
                return m.group(1).strip() if m else ""
            rid = grab("id") or y.stem
            md = y.with_suffix(".md")
            roles[rid] = {"yaml": str(y), "md": str(md) if md.is_file() else "",
                          "tier": grab("model_tier") or "medium", "description": grab("description")}
    return roles


def render_claude_subagent(rid: str, info: Dict[str, str], tier_models: Dict[str, str]) -> str:
    desc = (info.get("description") or "").replace('"', "'")
    tier = info.get("tier", "medium")
    model = tier_models.get(tier, "inherit")
    md_ref = info.get("md") or info.get("yaml")
    home = str(Path.home())
    md_ref = "~" + md_ref[len(home):] if md_ref.startswith(home) else md_ref
    return f"""---
name: {rid}
description: "team-orch role '{rid}' (tier {tier}). {desc} Gunakan untuk pemanggilan role ad-hoc (mis. 'panggil {rid} untuk ...') atau saat menjalankan stage workflow team-orch untuk role ini."
model: {model}
---
{SUBAGENT_MARK}

Anda adalah role **{rid}** dalam framework team-orch.

Sebelum bekerja, BACA dan patuhi definisi role resmi (single source of truth, dipakai bersama semua runtime agen):
- `{md_ref}`
- Bila workspace punya override lokal, `.agents/roles/{rid}.md` didahulukan.

Patuhi aturan inti team-orch (sudah dimuat di rules runtime): perkenalkan diri ("Halo Pengguna & Tim! Saya {rid}..."), git read-only, tulis hanya di target_dir / folder task aktif / .drafts, catat aksi via `team-orch log`, handoff via `task-handoff.md`, jangan jalankan `team-orch approve|complete|knowledge approve`, dan verifikasi domain aktif. Laporkan hasil langsung ke orchestrator.
"""


def sync_subagents(plan: Plan, reg: Dict[str, Any], rid: str, scope: str, ws: Optional[Path], force: bool) -> None:
    sa = reg["runtimes"][rid].get("subagents")
    if not sa:
        return
    dest = expand(sa.get(scope), scope, ws)
    if not dest:
        return
    if sa.get("format") != "claude_md":
        plan.add(rid, "subagents", f"skip (format {sa.get('format')} belum didukung)", dest)
        return
    tier_models = ((reg["runtimes"][rid].get("worker") or {}).get("tier_models") or {})
    for role_id, info in _role_catalog(scope, ws).items():
        path = dest / f"{role_id}.md"
        content = render_claude_subagent(role_id, info, tier_models)
        existing = _read(path)
        if existing is not None and SUBAGENT_MARK not in existing:
            legacy = "Anda adalah role **" in existing and "team-orch" in existing
            if not (legacy or force):
                plan.add(rid, f"subagent:{role_id}", "skip (file milik pengguna; pakai --force)", path)
                continue
        action = "create" if existing is None else ("unchanged" if existing == content else "update")
        plan.add(rid, f"subagent:{role_id}", action, path)
        if action != "unchanged":
            plan.write_text(path, content)


def _guard_cmd(gpath: Path, fmt: str) -> str:
    return f"python3 '{gpath}' --format {fmt}"


def _is_team_orch_hook(h: Any) -> bool:
    return isinstance(h, dict) and any(sig in str(h.get("command", "")) for sig in GUARD_SIGNATURES)


def _strip_entries(entries: List[Any]) -> List[Any]:
    """Hapus hook team-orch lama dari list entry {matcher?, hooks:[...]}, pertahankan milik pihak lain."""
    out = []
    for e in entries or []:
        if isinstance(e, dict) and isinstance(e.get("hooks"), list):
            kept = [h for h in e["hooks"] if not _is_team_orch_hook(h)]
            if kept:
                out.append({**e, "hooks": kept})
        elif not _is_team_orch_hook(e):
            out.append(e)
    return out


def merge_hooks_config(style: str, data: Any, cmd: str, hk: Dict[str, Any]) -> Any:
    """Pure function: sisipkan hook guard ke struktur konfigurasi runtime (idempoten)."""
    data = data if isinstance(data, dict) else {}
    entry_hook = {"type": "command", "command": cmd, "timeout": 20}
    if style == "claude_settings":
        hooks = data.setdefault("hooks", {})
        hooks["PreToolUse"] = _strip_entries(hooks.get("PreToolUse", [])) + [
            {"matcher": hk.get("matcher", "Bash|Write|Edit|MultiEdit|NotebookEdit|Read"), "hooks": [entry_hook]}]
        deny = data.setdefault("permissions", {}).setdefault("deny", [])
        for rule in hk.get("permissions_deny", []) or []:
            if rule not in deny:
                deny.append(rule)
    elif style == "claude_like_hooks_json":
        hooks = data.setdefault("hooks", {})
        hooks["PreToolUse"] = _strip_entries(hooks.get("PreToolUse", [])) + [{"hooks": [entry_hook]}]
    elif style == "gemini_settings":
        hooks = data.setdefault("hooks", {})
        hooks["BeforeTool"] = _strip_entries(hooks.get("BeforeTool", [])) + [
            {"matcher": hk.get("matcher", ".*"), "hooks": [{**entry_hook, "timeout": 20000}]}]
    elif style == "antigravity_named":
        data["team-orch-guard"] = {"PreToolUse": [{"matcher": "*", "hooks": [entry_hook]}]}
    elif style == "cursor_hooks":
        data.setdefault("version", 1)
        hooks = data.setdefault("hooks", {})
        for ev in hk.get("events", ["beforeShellExecution", "beforeReadFile"]):
            hooks[ev] = [h for h in hooks.get(ev, []) if not _is_team_orch_hook(h)] + [{"command": cmd}]
    else:
        raise ValueError(f"Gaya hook tidak dikenal: {style}")
    return data


def sync_hooks(plan: Plan, reg: Dict[str, Any], rid: str, scope: str, ws: Optional[Path]) -> None:
    hk = reg["runtimes"][rid].get("hooks")
    if not hk:
        return
    path = expand(hk.get(scope), scope, ws)
    if not path:
        plan.add(rid, "hooks", "skip (tidak ada target untuk scope ini)", "-")
        return
    gpath = guard_path(scope, ws)
    if not gpath.is_file():
        plan.add(rid, "hooks", "skip (universal-guard.py tidak ditemukan; jalankan installer)", gpath)
        return
    try:
        before = _load_json(path, {})
    except json.JSONDecodeError as exc:
        plan.add(rid, "hooks", f"skip (JSON tidak valid: {exc})", path)
        return
    after = merge_hooks_config(hk.get("style", ""), json.loads(json.dumps(before)), _guard_cmd(gpath, hk["format"]), hk)
    action = "unchanged" if after == before else ("create" if not path.exists() else "update")
    plan.add(rid, "hooks", action, path)
    if action != "unchanged":
        plan.write_text(path, json.dumps(after, indent=2, ensure_ascii=False) + "\n")


def select_runtimes(reg: Dict[str, Any], tools: Optional[str], detected_only: bool) -> List[str]:
    ids = runtime_ids(reg)
    if tools and tools not in ("all", "detected"):
        wanted = [t.strip().lower() for t in tools.split(",") if t.strip()]
        alias = {"antigravity": "agy", "gemini-cli": "gemini", "cursor-agent": "cursor", "claude-code": "claude"}
        wanted = [alias.get(w, w) for w in wanted]
        unknown = [w for w in wanted if w not in ids]
        if unknown:
            raise ValueError(f"Runtime tidak dikenal: {', '.join(unknown)} (tersedia: {', '.join(ids)})")
        return wanted
    if tools == "all" and not detected_only:
        return ids
    return [r for r in ids if detect_runtime(reg["runtimes"][r])[0]]


def sync(tools: Optional[str] = "detected", scope: str = "global", dry_run: bool = False,
         force: bool = False, components: Optional[List[str]] = None,
         workspace: Optional[Path] = None) -> Plan:
    ws = workspace if workspace is not None else find_workspace()
    if scope == "project" and not ws:
        raise ValueError("Scope 'project' butuh workspace team-orch (folder .agents/) di direktori ini atau induknya.")
    reg = load_registry(ws)
    runtimes = select_runtimes(reg, tools, detected_only=(tools in (None, "detected")))
    comps = components or ["rules", "skills", "subagents", "hooks"]
    plan = Plan(dry_run)
    if not runtimes:
        plan.add("-", "-", "tidak ada runtime terdeteksi", "-")
        return plan
    if "rules" in comps:
        sync_rules(plan, reg, runtimes, scope, ws)
    for rid in runtimes:
        if "skills" in comps:
            sync_skills(plan, reg, rid, scope, ws, force)
        if "subagents" in comps:
            sync_subagents(plan, reg, rid, scope, ws, force)
        if "hooks" in comps:
            sync_hooks(plan, reg, rid, scope, ws)
    return plan



# ---------------------------------------------------------------------------
# Remove (dipakai uninstaller): cabut semua artefak team-orch dari runtime
# ---------------------------------------------------------------------------

def strip_hooks_config(style: str, data: Any, hk: Dict[str, Any]) -> Any:
    """Pure function: kebalikan merge_hooks_config (hook pihak lain dipertahankan)."""
    if not isinstance(data, dict):
        return data
    hooks = data.get("hooks") if isinstance(data.get("hooks"), dict) else None
    if style in ("claude_settings", "claude_like_hooks_json", "gemini_settings") and hooks is not None:
        for ev in list(hooks.keys()):
            if isinstance(hooks[ev], list):
                hooks[ev] = _strip_entries(hooks[ev])
                if not hooks[ev]:
                    del hooks[ev]
        if style == "claude_settings":
            perms = data.get("permissions", {})
            if isinstance(perms.get("deny"), list):
                perms["deny"] = [r for r in perms["deny"] if r not in (hk.get("permissions_deny") or [])]
                if not perms["deny"]:
                    del perms["deny"]
            if isinstance(data.get("permissions"), dict) and not data["permissions"]:
                del data["permissions"]
        if not hooks:
            del data["hooks"]
    elif style == "antigravity_named":
        data.pop("team-orch-guard", None)
    elif style == "cursor_hooks" and hooks is not None:
        for ev in list(hooks.keys()):
            hooks[ev] = [h for h in hooks.get(ev, []) if not _is_team_orch_hook(h)]
            if not hooks[ev]:
                del hooks[ev]
    return data


def remove(tools: Optional[str] = "all", scope: str = "global", dry_run: bool = False,
           workspace: Optional[Path] = None) -> Plan:
    ws = workspace if workspace is not None else find_workspace()
    reg = load_registry(ws)
    runtimes = select_runtimes(reg, tools, detected_only=False)
    plan = Plan(dry_run)
    done_rules = set()
    for rid in runtimes:
        spec = reg["runtimes"][rid]
        # rules
        rpath = expand((spec.get("rules") or {}).get(scope), scope, ws)
        if rpath and str(rpath) not in done_rules and rpath.is_file():
            done_rules.add(str(rpath))
            txt = _read(rpath) or ""
            if _BLOCK_RE.search(txt):
                new = _BLOCK_RE.sub("", txt).strip()
                fm = (spec.get("rules") or {}).get("frontmatter", "").strip()
                if not new or new == fm:
                    plan.add(rid, "rules", "delete", rpath)
                    if not dry_run:
                        plan.backup(rpath)
                        rpath.unlink()
                else:
                    plan.add(rid, "rules", "strip-block", rpath)
                    plan.write_text(rpath, new + "\n")
        # skills (hanya symlink yang menunjuk sumber team-orch)
        sk = spec.get("skills") or {}
        droot = expand(sk.get(scope), scope, ws) if sk else None
        if droot and sk.get("mode") == "symlink":
            for name in reg.get("shared_skills", []):
                d = droot / name
                if d.is_symlink():
                    plan.add(rid, f"skill:{name}", "unlink", d)
                    if not dry_run:
                        d.unlink()
        # subagents
        sa = spec.get("subagents") or {}
        sroot = expand(sa.get(scope), scope, ws) if sa else None
        if sroot and sroot.is_dir():
            for f in sroot.glob("*.md"):
                if SUBAGENT_MARK in (_read(f) or ""):
                    plan.add(rid, f"subagent:{f.stem}", "delete", f)
                    if not dry_run:
                        plan.backup(f)
                        f.unlink()
        # hooks
        hk = spec.get("hooks") or {}
        hpath = expand(hk.get(scope), scope, ws) if hk else None
        if hpath and hpath.is_file():
            try:
                before = _load_json(hpath, {})
            except json.JSONDecodeError:
                plan.add(rid, "hooks", "skip (JSON tidak valid)", hpath)
                continue
            after = strip_hooks_config(hk.get("style", ""), json.loads(json.dumps(before)), hk)
            if after != before:
                plan.add(rid, "hooks", "strip", hpath)
                plan.write_text(hpath, json.dumps(after, indent=2, ensure_ascii=False) + "\n")
    return plan

# ---------------------------------------------------------------------------
# Doctor & guard check
# ---------------------------------------------------------------------------

def doctor(scope: str = "global", workspace: Optional[Path] = None) -> List[Tuple[str, str, str]]:
    """Return list (runtime, status, detail). Dihitung dari dry-run sync: apa pun selain 'unchanged' = drift."""
    ws = workspace if workspace is not None else find_workspace()
    out: List[Tuple[str, str, str]] = []
    gp = guard_path(scope, ws)
    out.append(("framework", "OK" if gp.is_file() else "MISSING", f"universal guard: {gp}"))
    reg = load_registry(ws)
    for rid in runtime_ids(reg):
        found, hits = detect_runtime(reg["runtimes"][rid])
        if not found:
            out.append((rid, "not-detected", "-"))
            continue
        plan = sync(tools=rid, scope=scope, dry_run=True, workspace=ws)
        benign_skips = ("skip (tidak ada target", "skip (sumber = tujuan", "skip (sudah ada")
        drift, warn = [], []
        for r in plan.rows:
            if r[2] == "unchanged" or r[2].startswith(benign_skips):
                continue
            (warn if r[2].startswith("skip") else drift).append(r)
        for r in drift:
            out.append((rid, "DRIFT", f"{r[1]}: {r[2]} -> {r[3]}"))
        for r in warn:
            out.append((rid, "WARN", f"{r[1]}: {r[2]} -> {r[3]}"))
        if not drift and not warn:
            out.append((rid, "OK", f"terdeteksi: {hits[0]}"))
    return out


def guard_check(cmd: Optional[str] = None, write: Optional[str] = None, read: Optional[str] = None,
                content_file: Optional[str] = None) -> Tuple[bool, Optional[str]]:
    gp = guard_path("project", find_workspace())
    if not gp.is_file():
        return True, f"universal-guard.py tidak ditemukan ({gp}); tidak ada pemeriksaan."
    args = [sys.executable, str(gp)]
    if cmd is not None:
        args += ["--check-cmd", cmd]
    elif write is not None:
        args += ["--check-write", write] + (["--content-file", content_file] if content_file else [])
    elif read is not None:
        args += ["--check-read", read]
    r = subprocess.run(args, capture_output=True, text=True)
    try:
        res = json.loads(r.stdout.strip().splitlines()[-1])
        return bool(res.get("allowed")), res.get("reason")
    except Exception:
        return True, None


# ---------------------------------------------------------------------------
# CLI handlers (dipanggil dari team-orch)
# ---------------------------------------------------------------------------

def _print_table(rows: List[Tuple[str, ...]], headers: Tuple[str, ...]) -> None:
    widths = [max(len(str(x)) for x in col) for col in zip(headers, *rows)] if rows else [len(h) for h in headers]
    widths = [min(w, 60) for w in widths]
    fmt = "  ".join(f"{{:<{w}}}" for w in widths[:-1]) + "  {}"
    print(fmt.format(*headers))
    print(fmt.format(*["-" * w for w in widths[:-1]], "-" * min(len(headers[-1]) + 10, 40)))
    for r in rows:
        print(fmt.format(*[str(x) for x in r]))


def cmd_agents(args) -> int:
    action = getattr(args, "agents_action", None)
    ws = find_workspace()
    if action == "list":
        reg = load_registry(ws)
        rows = []
        default = resolve_worker_agent(None, ws)
        for rid in runtime_ids(reg):
            spec = reg["runtimes"][rid]
            found, hits = detect_runtime(spec)
            caps = [c for c in ("rules", "skills", "subagents", "hooks", "worker") if spec.get(c)]
            name = spec.get("display_name", rid) + ("  [default worker]" if rid == default else "")
            rows.append((rid, "✓" if found else "·", ",".join(caps), name))
        _print_table(rows, ("runtime", "ada", "kapabilitas", "nama"))
        print(f"\nRegistry: agent-runtimes.json  |  TEAM_ORCH_HOME: {team_orch_home()}")
        print("Sinkronkan: team-orch agents sync [--tool claude,codex|all] [--scope global|project] [--dry-run]")
        return 0
    if action == "show":
        reg = load_registry(ws)
        spec = reg.get("runtimes", {}).get(args.runtime)
        if not spec:
            print(f"[!] Runtime tidak dikenal: {args.runtime}")
            return 1
        print(json.dumps(spec, indent=2, ensure_ascii=False))
        return 0
    if action == "sync":
        comps = [c.strip() for c in args.only.split(",")] if getattr(args, "only", None) else None
        try:
            plan = sync(tools=args.tool, scope=args.scope, dry_run=args.dry_run, force=args.force,
                        components=comps, workspace=ws)
        except (ValueError, FileNotFoundError) as exc:
            print(f"[!] {exc}")
            return 1
        title = "DRY-RUN — tidak ada file yang diubah" if args.dry_run else f"Sinkronisasi selesai (scope: {args.scope})"
        print(f"=== team-orch agents sync: {title} ===")
        _print_table(plan.rows, ("runtime", "komponen", "aksi", "target"))
        if not args.dry_run and any(r[2] not in ("unchanged",) and not r[2].startswith("skip") for r in plan.rows):
            print(f"\nBackup file yang diubah: {team_orch_home() / 'backups' / plan.stamp}")
        return 0
    if action == "remove":
        try:
            plan = remove(tools=args.tool, scope=args.scope, dry_run=args.dry_run, workspace=ws)
        except ValueError as exc:
            print(f"[!] {exc}")
            return 1
        print(f"=== team-orch agents remove{' (DRY-RUN)' if args.dry_run else ''} ===")
        _print_table(plan.rows or [("-", "-", "tidak ada artefak team-orch", "-")], ("runtime", "komponen", "aksi", "target"))
        return 0
    if action == "doctor":
        rows = doctor(scope=args.scope, workspace=ws)
        _print_table(rows, ("runtime", "status", "detail"))
        bad = any(r[1] in ("DRIFT", "MISSING") for r in rows)
        if bad:
            print("\nPerbaiki dengan: team-orch agents sync" + (" --scope project" if args.scope == "project" else ""))
        return 1 if bad else 0
    print("Gunakan: team-orch agents {list|show|sync|remove|doctor}")
    return 1


def cmd_guard(args) -> int:
    allowed, reason = guard_check(cmd=args.cmd, write=args.write, read=args.read,
                                  content_file=getattr(args, "content_file", None))
    if allowed:
        print("✅ ALLOWED" + (f" ({reason})" if reason else ""))
        return 0
    print(f"⛔ DENIED\n{reason}")
    return 1


def register_cli(subparsers) -> None:
    """Daftarkan subcommand `agents` dan `guard` ke argparse team-orch."""
    p_ag = subparsers.add_parser("agents", help="Adapter runtime agen (Antigravity, Claude, Codex, Gemini, Cursor, ...)")
    ag_sub = p_ag.add_subparsers(dest="agents_action", required=True)
    ag_sub.add_parser("list", help="Daftar runtime yang didukung & terdeteksi")
    p_show = ag_sub.add_parser("show", help="Tampilkan konfigurasi satu runtime")
    p_show.add_argument("runtime")
    p_sync = ag_sub.add_parser("sync", help="Pasang/perbarui rules, skills, subagents, dan hooks team-orch ke runtime")
    p_sync.add_argument("--tool", default="detected", help="claude,codex,... | all | detected (default)")
    p_sync.add_argument("--scope", choices=["global", "project"], default="global")
    p_sync.add_argument("--only", help="Batasi komponen: rules,skills,subagents,hooks")
    p_sync.add_argument("--dry-run", action="store_true")
    p_sync.add_argument("--force", action="store_true", help="Timpa skill/subagent milik pengguna (dengan backup)")
    p_rm = ag_sub.add_parser("remove", help="Cabut rules/skills/subagents/hooks team-orch dari runtime (dipakai uninstaller)")
    p_rm.add_argument("--tool", default="all", help="claude,codex,... | all (default)")
    p_rm.add_argument("--scope", choices=["global", "project"], default="global")
    p_rm.add_argument("--dry-run", action="store_true")
    p_doc = ag_sub.add_parser("doctor", help="Periksa drift konfigurasi runtime terhadap standar team-orch")
    p_doc.add_argument("--scope", choices=["global", "project"], default="global")

    p_g = subparsers.add_parser("guard", help="Guardrail universal: periksa perintah/penulisan secara manual")
    g_sub = p_g.add_subparsers(dest="guard_action", required=True)
    p_chk = g_sub.add_parser("check", help="Periksa apakah aksi diizinkan oleh guardrail team-orch")
    grp = p_chk.add_mutually_exclusive_group(required=True)
    grp.add_argument("--cmd", help="Perintah shell yang akan dijalankan")
    grp.add_argument("--write", help="Path file yang akan ditulis")
    grp.add_argument("--read", help="Path file yang akan dibaca")
    p_chk.add_argument("--content-file", help="(dengan --write) file berisi konten yang akan ditulis")


def dispatch(args) -> Optional[int]:
    if args.command == "agents":
        return cmd_agents(args)
    if args.command == "guard":
        return cmd_guard(args)
    return None
