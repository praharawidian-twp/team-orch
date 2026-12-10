## Khusus OpenAI Codex CLI
- Codex membaca file ini (`AGENTS.md`). Role ad-hoc (§8): gunakan sub-agent Codex bila tersedia; jika tidak, adopsi persona via skill `team-orch-roles`.
- Hook PreToolUse `universal-guard.py --format codex` di `~/.codex/hooks.json` menegakkan §4, §5, dan §10.
- Pergantian model Codex di worker pane dilakukan saat peluncuran (`codex -m <model>` dari `tier_models`), bukan lewat slash command.
- Mode approval/sandbox Codex tidak menggantikan kebijakan git read-only; aturan §4 tetap berlaku walaupun sandbox mengizinkan penulisan.
