#!/usr/bin/env python3
"""
universal-guard.py - Guardrail pre-tool lintas runtime agen untuk team-orch.

Satu engine untuk semua runtime (Antigravity, Claude Code, Codex, Gemini CLI,
Cursor, ...). Payload hook masing-masing runtime dinormalisasi menjadi "aksi"
(shell / write / edit / read), lalu diperiksa oleh:

  1. Pemeriksaan bawaan (presisi, sadar posisi perintah):
     - Read-only Git Policy  : blokir git add/commit/push/merge/rebase/...
     - Human Approval Gates  : blokir team-orch approve / complete / knowledge approve
     - Meta-Architect marker : agen tidak boleh membuat/menghapus marker sesi
  2. Guardrail team-orch yang sudah ada (file sibling di direktori ini):
     knowledge-guardrail.py, anti-assumption-guardrail.py, secret-sanitizer.py,
     self-improvement-guardrail.py (khusus path tulis di workspace team-orch).

Pemakaian sebagai hook:
    python3 universal-guard.py --format {auto,claude,codex,gemini,cursor,antigravity}

Pemakaian manual (runtime tanpa hook / `team-orch guard check`):
    python3 universal-guard.py --check-cmd "git commit -m x"
    python3 universal-guard.py --check-write path/to/file [--content-file f]
    python3 universal-guard.py --check-read path/to/file

Mode Meta-Architect (pengembangan framework): Pengguna membuat marker
`<repo-framework>/.agents/.meta-architect-session` sendiri (mis. `! touch ...`).
Selama marker ada (maks 8 jam), proteksi path framework (cmd/, .agents/hooks/,
.agents/skills/, .agents/roles/) dilonggarkan KHUSUS di repo framework. Guard
git, secret, knowledge, dan gerbang manusia tetap aktif.

Fail-open: kesalahan internal / guardrail hilang tidak memblokir tool
(meniru perilaku framework), kecuali pemeriksaan bawaan.
"""

import argparse
import json
import os
import re
import shlex
import subprocess
import sys
import time

GUARD_DIR = os.environ.get("TEAM_ORCH_HOOKS_DIR") or os.path.dirname(os.path.abspath(__file__))

TOOLCALL_GUARDS = ["knowledge-guardrail.py", "anti-assumption-guardrail.py", "secret-sanitizer.py"]
SELF_IMPROVEMENT_GUARD = "self-improvement-guardrail.py"

META_MARKER = ".meta-architect-session"
META_TTL_SEC = 8 * 3600

GIT_MUTATING = {
    "add", "commit", "push", "merge", "rebase", "tag", "reset", "revert", "cherry-pick",
    "am", "apply", "pull", "stash", "rm", "mv", "restore", "clean", "init", "clone",
    "filter-branch", "replace", "update-ref", "notes",
}
GIT_FLAGS_MUTATING = {"checkout": {"-b", "-B", "--orphan"}, "switch": {"-c", "-C", "--orphan"},
                      "branch": {"-d", "-D", "-m", "-M", "-f", "-c", "-C", "--delete", "--move", "--force"}}
SEPARATORS = {";", "&&", "||", "|", "&", "(", ")", "\n", "|&", ";;"}
PREFIX_WORDS = {"sudo", "command", "exec", "time", "nohup", "env", "builtin", "!", "xargs", "then", "do", "else"}

MSG_GIT = ("🛑 [READ-ONLY GIT POLICY]: Perintah git yang memutasi state dilarang untuk agen "
           "(team-orch §4). Hanya git status/diff/log/show yang diizinkan; commit/push dilakukan manual oleh Pengguna.")
MSG_GATE = ("🛑 [HUMAN APPROVAL GATE]: 'team-orch approve', 'team-orch complete', dan 'team-orch knowledge approve' "
            "hanya boleh dijalankan oleh Pengguna di Control Room (team-orch §5).")
MSG_META = ("🛑 [META-ARCHITECT GATE]: Marker '.meta-architect-session' hanya boleh dibuat/dihapus oleh Pengguna "
            "(mis. `! touch <repo-framework>/.agents/.meta-architect-session`). Agen tidak boleh menyentuhnya.")


# ---------------------------------------------------------------------------
# Shell command analysis
# ---------------------------------------------------------------------------

_HEREDOC = re.compile(r"<<-?\s*(['\"]?)([A-Za-z_][A-Za-z0-9_]*)\1")


def strip_heredocs(cmd: str) -> str:
    """Hapus isi heredoc (data, bukan perintah) agar teks di dalamnya tidak dianggap eksekusi."""
    lines = cmd.split("\n")
    out, terminators = [], []
    for line in lines:
        if terminators:
            if line.strip() == terminators[0]:
                terminators.pop(0)
            continue
        out.append(line)
        terminators.extend(m.group(2) for m in _HEREDOC.finditer(line))
    return "\n".join(out)


def _tokenize(cmd: str):
    lex = shlex.shlex(cmd.replace("\n", " ; "), posix=True, punctuation_chars=";&|()")
    lex.whitespace_split = True
    lex.commenters = "#"
    return list(lex)


def command_segments(cmd: str, depth: int = 0):
    """Yield list token untuk setiap perintah sederhana (termasuk isi `bash -c "..."` dan `$(...)`)."""
    cmd = strip_heredocs(cmd)
    if depth < 3:
        for inner in re.findall(r"\$\(([^()]*)\)|`([^`]*)`", cmd):
            sub = inner[0] or inner[1]
            if sub:
                yield from command_segments(sub, depth + 1)
    try:
        tokens = _tokenize(cmd)
    except ValueError:
        # Kutipan tidak seimbang: fallback per-baris/per-separator kasar
        for part in re.split(r"[;&|\n]+", cmd):
            toks = part.split()
            if toks:
                yield toks
        return
    seg = []
    for tok in tokens:
        if tok in SEPARATORS or set(tok) <= set(";&|()"):
            if seg:
                yield seg
            seg = []
        else:
            seg.append(tok)
    if seg:
        yield seg


def _strip_prefix(seg):
    i = 0
    while i < len(seg):
        t = seg[i]
        if re.match(r"^[A-Za-z_][A-Za-z0-9_]*=", t) or t in PREFIX_WORDS:
            i += 1
            continue
        if seg[i - 1:i] == ["sudo"] and t.startswith("-"):
            i += 1
            continue
        break
    return seg[i:]


_TAG_LIST_FLAGS = {"-l", "--list", "--contains", "--no-contains", "--points-at", "--merged", "--no-merged",
                   "-v", "--verify"}
_TAG_WRITE_FLAGS = {"-d", "--delete", "-a", "--annotate", "-s", "--sign", "-u", "--local-user",
                    "-f", "--force", "-m", "--message", "-F", "--file", "-e", "--edit"}


def git_readonly_form(sub: str, rest: list) -> bool:
    """Subcommand yang biasanya memutasi, tetapi punya bentuk read-only (listing/inspeksi)."""
    if sub == "tag":
        flags = {a.split("=", 1)[0] for a in rest if a.startswith("-")}
        if flags & _TAG_WRITE_FLAGS:
            return False
        positionals = [a for a in rest if not a.startswith("-")]
        # `git tag`, `git tag --sort=...` (tanpa nama tag) atau mode listing/verify (-l, -n5, --contains X, -v X)
        return not positionals or bool(flags & _TAG_LIST_FLAGS) or any(f.startswith("-n") for f in flags)
    if sub == "stash":
        return bool(rest) and rest[0] in ("list", "show")
    if sub == "notes":
        return bool(rest) and rest[0] in ("list", "show")
    if sub == "apply":
        return any(a in ("--check", "--stat", "--numstat", "--summary") for a in rest) and "--index" not in rest
    return False


def analyze_shell(cmd: str, depth: int = 0):
    """Return pesan penolakan bila perintah melanggar git policy / human gate, else None."""
    for seg in command_segments(cmd, depth):
        seg = _strip_prefix(seg)
        if not seg:
            continue
        prog = os.path.basename(seg[0])
        # bash -c "..." / sh -lc '...'
        if prog in ("bash", "sh", "zsh", "dash", "ksh") and depth < 3:
            for i, t in enumerate(seg[1:], 1):
                if t.startswith("-") and "c" in t and i + 1 < len(seg):
                    res = analyze_shell(seg[i + 1], depth + 1)
                    if res:
                        return res
                    break
            continue
        if prog == "git":
            args = seg[1:]
            j = 0
            while j < len(args) and args[j].startswith("-"):
                j += 2 if args[j] in ("-C", "-c", "--git-dir", "--work-tree", "--namespace") else 1
            if j < len(args):
                sub = args[j]
                rest = set(args[j + 1:])
                if sub in GIT_MUTATING and not git_readonly_form(sub, args[j + 1:]):
                    return MSG_GIT
                if sub in GIT_FLAGS_MUTATING and rest & GIT_FLAGS_MUTATING[sub]:
                    return MSG_GIT
            continue
        if prog == "team-orch":
            words = [w for w in seg[1:] if not w.startswith("-")]
            if words[:1] in (["approve"], ["complete"]) or words[:2] == ["knowledge", "approve"]:
                return MSG_GATE
    return None


def shell_touches_marker(cmd: str) -> bool:
    if META_MARKER not in cmd:
        return False
    return bool(re.search(r"\b(touch|rm|mv|cp|ln|tee|truncate|unlink|install|dd|python3?|perl|ruby|node|sed|awk)\b|>", cmd))


# ---------------------------------------------------------------------------
# Payload normalization
# ---------------------------------------------------------------------------

def _shell_from(value):
    if isinstance(value, list):
        if len(value) >= 3 and os.path.basename(str(value[0])) in ("bash", "sh", "zsh") and str(value[1]).startswith("-"):
            return str(value[2])
        return " ".join(shlex.quote(str(v)) for v in value)
    return str(value or "")


def _parse_apply_patch(text):
    """Codex apply_patch -> list aksi write."""
    actions, cur = [], None
    for line in str(text).splitlines():
        m = re.match(r"\*\*\* (Add|Update|Delete) File: (.+)", line)
        if m:
            cur = {"kind": "write", "path": m.group(2).strip(), "content": ""}
            actions.append(cur)
        elif cur is not None and line.startswith("+") and not line.startswith("+++"):
            cur["content"] += line[1:] + "\n"
    return actions


def detect_format(payload):
    if "toolCall" in payload:
        return "antigravity"
    ev = str(payload.get("hook_event_name", ""))
    if ev in ("beforeShellExecution", "beforeReadFile", "beforeMCPExecution", "afterFileEdit", "beforeSubmitPrompt"):
        return "cursor"
    if ev == "BeforeTool":
        return "gemini"
    return "claude"


def normalize(payload, fmt):
    """Return (actions, cwd). Aksi: {kind: shell|write|edit|read, command?, path?, content?, old?, new?}."""
    cwd = payload.get("cwd") or (payload.get("workspace_roots") or [None])[0] or os.getcwd()
    acts = []
    if fmt == "antigravity":
        tc = payload.get("toolCall", {})
        name, a = tc.get("name", ""), tc.get("args", {}) or {}
        if name == "run_command":
            acts.append({"kind": "shell", "command": a.get("CommandLine", "")})
        elif name == "write_to_file":
            acts.append({"kind": "write", "path": a.get("TargetFile", ""), "content": a.get("CodeContent", "")})
        elif name == "replace_file_content":
            acts.append({"kind": "edit", "path": a.get("TargetFile", ""),
                         "old": a.get("TargetContent", ""), "new": a.get("ReplacementContent", "")})
        elif name == "view_file":
            acts.append({"kind": "read", "path": a.get("AbsolutePath", "")})
        return acts, cwd

    if fmt == "cursor":
        ev = payload.get("hook_event_name")
        if ev == "beforeShellExecution":
            acts.append({"kind": "shell", "command": payload.get("command", "")})
        elif ev == "beforeReadFile":
            acts.append({"kind": "read", "path": payload.get("file_path", "")})
        return acts, cwd

    # claude / codex / gemini: tool_name + tool_input
    name = str(payload.get("tool_name", ""))
    ti = payload.get("tool_input", {}) or {}
    low = name.lower()
    path = ti.get("file_path") or ti.get("absolute_path") or ti.get("path") or ti.get("notebook_path") or ""
    if low in ("bash", "shell", "run_shell_command", "exec_command", "local_shell", "container.exec", "unified_exec"):
        acts.append({"kind": "shell", "command": _shell_from(ti.get("command", ti.get("cmd", "")))})
    elif low == "apply_patch":
        raw = ti.get("input") or ti.get("patch") or _shell_from(ti.get("command", ""))
        acts.extend(_parse_apply_patch(raw))
    elif low in ("write", "write_file", "create_file"):
        acts.append({"kind": "write", "path": path, "content": ti.get("content", "")})
    elif low in ("notebookedit",):
        acts.append({"kind": "write", "path": path, "content": ti.get("new_source", "")})
    elif low in ("edit", "replace", "edit_file"):
        acts.append({"kind": "edit", "path": path, "old": ti.get("old_string", ""), "new": ti.get("new_string", "")})
    elif low == "multiedit":
        for e in ti.get("edits", []) or []:
            acts.append({"kind": "edit", "path": path, "old": e.get("old_string", ""), "new": e.get("new_string", "")})
    elif low in ("read", "read_file", "view_file"):
        acts.append({"kind": "read", "path": path})
    else:
        # Tool tak dikenal yang membawa patch (mis. varian Codex)
        blob = json.dumps(ti)
        if "*** Begin Patch" in blob:
            for v in ti.values():
                if isinstance(v, str) and "*** Begin Patch" in v:
                    acts.extend(_parse_apply_patch(v))
    return acts, cwd


# ---------------------------------------------------------------------------
# Scope helpers
# ---------------------------------------------------------------------------

def _abs(path, cwd):
    if not path:
        return path
    path = os.path.expanduser(path)
    return path if os.path.isabs(path) else os.path.join(cwd or os.getcwd(), path)


def framework_root(start):
    p = os.path.abspath(start or ".")
    if not os.path.isdir(p):
        p = os.path.dirname(p)
    while True:
        if os.path.isdir(os.path.join(p, ".agents")) and os.path.isfile(os.path.join(p, "cmd", "team-orch")):
            return p
        parent = os.path.dirname(p)
        if parent == p:
            return None
        p = parent


def meta_architect_active(path):
    root = framework_root(path)
    if not root:
        return False
    try:
        return (time.time() - os.path.getmtime(os.path.join(root, ".agents", META_MARKER))) < META_TTL_SEC
    except OSError:
        return False


def in_self_improvement_scope(abs_path):
    return "/.agents/" in abs_path or framework_root(abs_path) is not None


# ---------------------------------------------------------------------------
# Guard execution
# ---------------------------------------------------------------------------

def run_guard(script, payload, cwd):
    path = os.path.join(GUARD_DIR, script)
    if not os.path.isfile(path):
        return None
    try:
        proc = subprocess.run([sys.executable, path], input=json.dumps(payload), capture_output=True,
                              text=True, timeout=8, cwd=cwd if cwd and os.path.isdir(cwd) else None)
    except Exception:
        return None
    for line in reversed((proc.stdout or "").strip().splitlines()):
        try:
            return json.loads(line)
        except Exception:
            continue
    return None


def evaluate(actions, cwd):
    """Return pesan penolakan pertama, atau None bila semua aksi diizinkan."""
    for act in actions:
        kind = act["kind"]
        if kind == "shell":
            cmd = act.get("command", "")
            if shell_touches_marker(cmd):
                return MSG_META
            res = analyze_shell(cmd)
            if res:
                return res
            ag = {"toolCall": {"name": "run_command", "args": {"CommandLine": cmd}}}
        else:
            path = _abs(act.get("path", ""), cwd)
            if kind in ("write", "edit") and META_MARKER in os.path.basename(path or ""):
                return MSG_META
            if kind == "read":
                ag = {"toolCall": {"name": "view_file", "args": {"AbsolutePath": path}}}
            elif kind == "write":
                ag = {"toolCall": {"name": "write_to_file", "args": {"TargetFile": path, "CodeContent": act.get("content", "")}}}
            else:
                ag = {"toolCall": {"name": "replace_file_content", "args": {
                    "TargetFile": path, "TargetContent": act.get("old", ""), "ReplacementContent": act.get("new", "")}}}

        for script in TOOLCALL_GUARDS:
            # knowledge-guardrail ikut memeriksa shell; secret-sanitizer memeriksa semuanya.
            res = run_guard(script, ag, cwd)
            if res and res.get("decision") in ("deny", "block"):
                return res.get("reason") or f"Ditolak oleh {script}"

        if kind in ("write", "edit"):
            path = _abs(act.get("path", ""), cwd)
            if path and in_self_improvement_scope(path) and not meta_architect_active(path):
                res = run_guard(SELF_IMPROVEMENT_GUARD, {"tool_name": "write_to_file", "args": {"file_path": path}}, cwd)
                if res and res.get("allowed") is False:
                    return res.get("reason") or f"Ditolak oleh {SELF_IMPROVEMENT_GUARD}"
    return None


# ---------------------------------------------------------------------------
# Output per runtime
# ---------------------------------------------------------------------------

def emit(fmt, reason):
    """Tulis keputusan dalam format runtime lalu exit."""
    if reason is None:
        if fmt == "antigravity":
            print(json.dumps({"decision": "allow"}))
        elif fmt == "cursor":
            print(json.dumps({"permission": "allow"}))
        sys.exit(0)

    if fmt == "antigravity":
        print(json.dumps({"decision": "deny", "reason": reason}))
        sys.exit(0)
    if fmt == "cursor":
        print(json.dumps({"permission": "deny", "userMessage": reason, "agentMessage": reason}))
        sys.exit(0)
    if fmt == "claude":
        print(json.dumps({"hookSpecificOutput": {"hookEventName": "PreToolUse",
                                                  "permissionDecision": "deny",
                                                  "permissionDecisionReason": reason}}))
        sys.exit(0)
    # codex / gemini: exit 2 + stderr adalah sinyal blokir yang paling universal
    if fmt == "gemini":
        print(json.dumps({"decision": "deny", "reason": reason}))
    else:
        print(json.dumps({"hookSpecificOutput": {"hookEventName": "PreToolUse",
                                                  "permissionDecision": "deny",
                                                  "permissionDecisionReason": reason}}))
    print(reason, file=sys.stderr)
    sys.exit(2)


def main(argv=None):
    ap = argparse.ArgumentParser(description="team-orch universal pre-tool guard")
    ap.add_argument("--format", default="auto",
                    choices=["auto", "claude", "codex", "gemini", "cursor", "antigravity"])
    ap.add_argument("--check-cmd")
    ap.add_argument("--check-write")
    ap.add_argument("--check-read")
    ap.add_argument("--content-file")
    ap.add_argument("--cwd", default=None)
    args = ap.parse_args(argv)

    # Mode manual / CLI
    if args.check_cmd or args.check_write or args.check_read:
        cwd = args.cwd or os.getcwd()
        if args.check_cmd:
            acts = [{"kind": "shell", "command": args.check_cmd}]
        elif args.check_write:
            content = ""
            if args.content_file and os.path.isfile(args.content_file):
                with open(args.content_file, encoding="utf-8", errors="replace") as f:
                    content = f.read()
            acts = [{"kind": "write", "path": args.check_write, "content": content}]
        else:
            acts = [{"kind": "read", "path": args.check_read}]
        reason = evaluate(acts, cwd)
        print(json.dumps({"allowed": reason is None, "reason": reason}, ensure_ascii=False))
        sys.exit(0 if reason is None else 1)

    try:
        raw = sys.stdin.read()
        payload = json.loads(raw) if raw.strip() else {}
    except Exception:
        sys.exit(0)
    fmt = detect_format(payload) if args.format == "auto" else args.format
    try:
        actions, cwd = normalize(payload, fmt)
        reason = evaluate(actions, cwd)
    except Exception:
        reason = None  # fail-open
    emit(fmt, reason)


if __name__ == "__main__":
    main()
