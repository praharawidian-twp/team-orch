## Khusus Claude Code
- Role team-orch tersedia sebagai subagent Claude (`project-manager`, `analyst`, `coder`, `qa-engineer`, `devops`, `ui-ux-designer`, `documenter`). Untuk pemanggilan ad-hoc (§8), gunakan Agent tool dengan `subagent_type` = nama role.
- Untuk pilihan workflow dan mode (§6), tampilkan opsi lewat AskUserQuestion.
- Padanan tier: `low` → haiku, `medium` → sonnet, `high` → opus.
- Pengguna bisa menjalankan gerbang manusia sendiri di sesi Claude dengan prefix `!`, misalnya `! team-orch approve <project_id>`.
- Hook PreToolUse `universal-guard.py --format claude` dan daftar `permissions.deny` di `~/.claude/settings.json` menegakkan §4, §5, dan §10.
