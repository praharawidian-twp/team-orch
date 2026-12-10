## Khusus Cursor
- Cursor membaca rules proyek `.cursor/rules/team-orch.mdc` dan `AGENTS.md`. Untuk berlaku global, Pengguna dapat menyalin ringkasan aturan ini ke Cursor Settings → Rules.
- Hook `~/.cursor/hooks.json` (`beforeShellExecution`, `beforeReadFile`) menjalankan `universal-guard.py --format cursor`. Edit file belum bisa dicegat sebelum terjadi, jadi patuhi §9 dan §10 secara mandiri. Bila ragu, jalankan `team-orch guard check --write <path>`.
- Role ad-hoc (§8): adopsi persona dengan membaca `{TEAM_ORCH_HOME}/roles/<role>.md`.
