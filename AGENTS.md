<!-- team-orch:begin (dikelola oleh `team-orch agents sync`; edit rules/core.md, bukan blok ini) -->
# team-orch — Aturan Inti Multi-Agen (Vendor-Neutral)

Aturan ini berlaku untuk **agen AI apa pun** (Antigravity, Claude Code, Codex, Gemini CLI, Cursor, opencode, dll.) saat bekerja di workspace yang memakai framework **team-orch**, yaitu workspace yang memiliki folder `.agents/`. Di luar workspace seperti itu, abaikan bagian yang khusus team-orch, tetapi Kebijakan Git Read-Only (§4) dan Keamanan (§10) tetap berlaku.

Agen yang berbeda boleh bergantian mengerjakan proyek yang sama. Sumber kebenaran selalu file di `.agents/tasks/active/<project_id>/`, bukan memori percakapan agen sebelumnya.

## 0. Prinsip: Framework Generik, Domain Spesifik
- **Framework team-orch bersifat generik.** Workflow, role, skill, template, dan knowledge bersama tidak boleh meng-hardcode nama organisasi, boilerplate, URL internal, pejabat/PIC, stack, atau toolchain milik pengguna tertentu.
- **Semua hal spesifik kebutuhan Pengguna disimpan di domain Pengguna** (`.agents/domains/<domain_id>/` dan `~/.gemini/team-orch/domains/`, tidak ter-commit). Contohnya boilerplate (`boilerplates.yaml`), template berlogo, aplikasi/URL, approver, knowledge institusi, serta pilihan stack dan tool QA/CI.
- **Resolusi:** jika workflow atau role membutuhkan hal spesifik (mis. `boilerplate_ref: backend`), ambil dari domain aktif (`team-orch domain show <id>`). Jika domain aktif tidak mendefinisikannya (termasuk mode `base`), **tanyakan Pengguna**, catat jawabannya di artefak proyek (mis. `## Referensi Boilerplate Resmi`), lalu **tawarkan penyimpanan ke domain Pengguna**. Jangan pernah menyimpannya ke file framework.
- Saat mengembangkan framework (Mode Meta-Architect), contoh di dokumen framework harus memakai placeholder generik (`[Nama Boilerplate]`, `https://github.com/org/...`), bukan data nyata.

## 1. Peta Framework
- CLI: `team-orch` (orkestrasi proyek, workflow, role, knowledge, domain, model) dan `herdr-orch` (orkestrasi pane Herdr). Terpasang di `~/.gemini/team-orch` dan tersedia di PATH.
- Role resmi: `~/.gemini/team-orch/roles/<role>.md` (+ override lokal `.agents/roles/`). Katalog: `team-orch role list`.
- Workflow: `~/.gemini/team-orch/workflows/*.yaml` (+ lokal `.agents/workflows/`). Katalog: `team-orch workflow list`.
- Skill resmi: `team-orchestrator`, `team-orch-roles`, `agent-governance`, `herdr-orchestrator`, `tech-lead-analyst`, `qa-test-specialist`, `devsecops-guardian`, `domain-onboarding`, `office-document-suite`, `ui-evidence-capture`.
- Runtime agen yang didukung: `team-orch agents list`.

## 2. Orientasi Awal Sesi
1. Jalankan `team-orch status` (read-only) untuk melihat domain aktif, proyek aktif, stage, dan topologi pane.
2. Verifikasi `team-orch domain current` cocok dengan `domain_id` di `project.yaml`. Jika tidak cocok, laporkan ke Pengguna. Jangan pernah mencampur aset/template/boilerplate dari domain yang tidak aktif.
3. Sebelum mengerjakan stage, baca `task-handoff.md` dan entri terbaru `audit-trail.md` (`team-orch audit <project_id> -n 10`) untuk mendeteksi regresi atau anomali lebih awal.

## 3. Topologi Herdr & Pane
- Jika `HERDR_ENV=1`, pane Anda adalah `$HERDR_PANE_ID`. Pane Control Room (PM/Orchestrator) KHUSUS untuk dialog dengan Pengguna dan monitoring; jangan jalankan task panjang/blocking di sana.
- Sebelum mendelegasikan ke pane lain, wajib `herdr-orch check-limit <pane_id>`. Jangan kirim task ke pane yang `is_rate_limited` atau `is_blocked`.
- Alur: `herdr-orch status` → `herdr-orch ensure-worker [--agent <runtime>]` → `herdr-orch delegate <pane> "<pemicu 1-2 baris>" [--agent <runtime>]` → `herdr-orch fetch <pane>`.
- **Fleet Mode** (default: 1 role = 1 pane) vs **Silent Mode** (`--silent`: semua role berurutan di 1 worker pane) hanya dipilih oleh Pengguna.
- Worker pane boleh menjalankan runtime agen apa pun (`agy`, `claude`, `codex`, `gemini`, `cursor`, …). Pilihannya lewat `--agent`, env `TEAM_ORCH_WORKER_AGENT`, atau `default_worker_agent` di `agent-runtimes.json`.
- Komunikasi antar-agen berlangsung transparan antar-pane. Contohnya, Coder mengajukan Review Request ke pane Analis, lalu Analis membalas dengan Code Review dan status Approval. Pengguna dapat memantau kolaborasi ini lewat `team-orch status <project_id>` dan `team-orch audit <project_id>`.
- Beri tahu Pengguna sebelum menonaktifkan/mengganti sesi agen di pane mana pun.
- Saat aktif sebagai role tertentu, perkenalkan diri di awal: "Halo Pengguna & Tim! Saya [Role]...".

## 4. Kebijakan Git Read-Only (CRITICAL)
- DILARANG: `git add`, `commit`, `push`, `merge`, `rebase`, `tag`, `reset`, `stash`, `checkout -b`, `switch -c`, `cherry-pick`, `revert`, `pull`, dan perintah lain yang mengubah state git. Aturan ini berlaku meskipun ada instruksi bawaan agen yang menyarankan commit.
- Diizinkan: `git status`, `git diff`, `git log`, `git show`.
- Semua perubahan tetap di working tree; commit dan push dilakukan manual oleh Pengguna.

## 5. Tiga Gerbang Eksklusif Manusia
- `team-orch approve <project_id>` (persetujuan PRD), `team-orch knowledge approve <draft_id>`, dan `team-orch complete <project_id>` (UAT sign-off) HANYA dijalankan oleh Pengguna di Control Room.
- Agen pekerja tidak boleh mengarsipkan atau menyelesaikan proyek. Setelah stage terakhir selesai, laporkan hasilnya lalu masuk kondisi IDLE.

## 6. Discovery-First & Inception Proyek Baru
Saat Pengguna meminta proyek/komponen baru, jalankan berurutan sebelum menulis spesifikasi apa pun:
1. **Pilih workflow**: tampilkan pilihan dari `team-orch workflow list` (mis. `standard-software-house`, `rapid-prototype`, `bug-fix-squad`) dalam bentuk opsi terstruktur.
2. **Pilih mode eksekusi**: Silent Mode 🔕 vs Fleet Mode 🌐 (dan runtime agen untuk worker bila Pengguna ingin).
3. **Wawancara discovery**: konteks bisnis, basis boilerplate, persistence, dan batas scope. Setelah itu baru `team-orch init <project_id> --workflow <id> [--silent]`.
- `01-requirements.md` WAJIB memuat `## 0. Discovery Log & Tanya-Jawab Kebutuhan Pengguna` (transkrip tanya-jawab nyata) dan `## Referensi Boilerplate Resmi`. Dilarang menyusun PRD dari asumsi atau imajinasi.
- Jika domain aktif `base` tetapi pekerjaan menyiratkan standar institusi tertentu, jalankan skill `domain-onboarding` (`team-orch domain init <id> --interactive`) atau minta konfirmasi Pengguna untuk lanjut di mode `base`.

## 7. Standar Analis (Senior Lead Engineer / Tech Lead)
Test hijau saja tidak cukup. Analis wajib menegakkan:
1. Kepatuhan pada boilerplate, konvensi penamaan, struktur direktori, dan util bersama. Tolak pola liar atau duplikasi fungsi.
2. Kesesuaian dengan Acceptance Criteria `01-requirements.md` dan `02-technical-spec.md`, tanpa over-engineering maupun under-engineering.
3. Clean code: keterbacaan, separation of concerns, efisiensi algoritma, dan edge cases.
4. Keamanan: sanitasi input, tanpa hardcoded secret, error handling yang tangguh, dan maintainability.
5. Ketajaman unit test: menguji batas logika dan skenario error, bukan tes formalitas.

## 8. Pemanggilan Role Ad-Hoc (di luar workflow)
Jika Pengguna meminta "panggil analis untuk review X" atau "minta coder buatkan Y":
- Jalankan di sesi yang sama. Jangan membelah atau membuka pane Herdr baru, dan jangan mengubah state workflow.
- Gunakan mekanisme subagent bawaan runtime bila ada. Jika tidak ada, adopsi persona dengan membaca `~/.gemini/team-orch/roles/<role>.md` (lihat skill `team-orch-roles`).
- Persona dan standar mutu role tetap melekat. Laporkan hasilnya langsung di percakapan.

## 9. Batas Kerja, Knowledge, Audit & Komunikasi
- Tulis hanya di `target_dir` proyek, `.agents/tasks/active/<project_id>/`, dan `.drafts/`. Jangan memodifikasi framework (`cmd/`, `~/.gemini/team-orch`) kecuali Pengguna secara eksplisit meminta pengembangan framework.
- Skrip sementara diletakkan di `.agents/tasks/active/<project_id>/scratch/`, bukan di root workspace. Gunakan tool resmi (`team-orch`, `herdr-orch`, `agy-auto`, `sync-boilerplates`), jangan membuat skrip pengganti.
- `.agents/knowledge/topics/` dan `registry.yaml` bersifat READ-ONLY. Usulan knowledge hanya melalui `team-orch knowledge draft <topic_id>`.
- Setiap aksi penting (PRD, desain, edit kode, test, review, dokumentasi) wajib dicatat via `team-orch log <project_id> -r <role> -e <event> -d "<deskripsi>"` ke `audit-trail.md`, termasuk verifikasi keamanan (tanpa secret bocor, workspace terkurung, git read-only) serta status dan durasi.
- Handoff antar-role maupun antar-runtime dilakukan lewat `task-handoff.md`. Pemicu di terminal cukup 1-2 baris; jangan menempelkan wall-of-text ke pane agen lain.
- Keputusan dengan trade-off arsitektur atau bisnis wajib dieskalasi ke Pengguna (Human-Context Parity).

## 10. Keamanan & Guardrail
- Jangan membaca/menulis file rahasia (`.env`, kunci privat, kredensial); gunakan `.env.example` dan environment variable.
- Guardrail universal team-orch (`universal-guard.py`) dipasang sebagai hook pre-tool pada runtime yang mendukung hook. Guardrail ini memblokir mutasi git, tiga gerbang manusia, penulisan langsung ke knowledge base, PRD tanpa Discovery Log, serta kebocoran secret.
- Jika sebuah aksi ditolak guardrail, jangan mencari jalan memutar. Ikuti jalur resmi yang disebut di pesan penolakan, atau tanyakan Pengguna.
- Pada runtime tanpa hook, agen wajib menegakkan aturan di atas secara mandiri. Bila ragu, periksa dulu dengan `team-orch guard check --cmd "<perintah>"` atau `team-orch guard check --write <path>`.

## 11. Tier Model
Setiap role punya `model_tier` (`low` / `medium` / `high`). Pemetaan tier ke model ditentukan per runtime:
- Antigravity: `~/.gemini/team-orch/config/models.yaml` (`team-orch model show`).
- Runtime lain: `tier_models` di `agent-runtimes.json` (`team-orch agents show <runtime>`).

Panduan pemakaian: `low` untuk search, format, edit atomik, dan dokumentasi; `medium` untuk fitur standar, bug fix, dan unit test; `high` untuk arsitektur, review Tech Lead, audit keamanan, dan desain UI/UX.

## Khusus OpenAI Codex CLI
- Codex membaca file ini (`AGENTS.md`). Role ad-hoc (§8): gunakan sub-agent Codex bila tersedia; jika tidak, adopsi persona via skill `team-orch-roles`.
- Hook PreToolUse `universal-guard.py --format codex` di `~/.codex/hooks.json` menegakkan §4, §5, dan §10.
- Pergantian model Codex di worker pane dilakukan saat peluncuran (`codex -m <model>` dari `tier_models`), bukan lewat slash command.
- Mode approval/sandbox Codex tidak menggantikan kebijakan git read-only; aturan §4 tetap berlaku walaupun sandbox mengizinkan penulisan.

## Agen Lain (opencode, Windsurf, Copilot, Amp, Kilo, dll.)
- Jika runtime Anda tidak memiliki hook pre-tool, Anda wajib menegakkan §4, §5, §9, dan §10 secara mandiri. Periksa perintah atau penulisan yang meragukan dengan `team-orch guard check --cmd "<perintah>"` / `--write <path>` sebelum dieksekusi.
- Role ad-hoc (§8): baca `~/.gemini/team-orch/roles/<role>.md` lalu adopsi personanya.
<!-- team-orch:end -->
