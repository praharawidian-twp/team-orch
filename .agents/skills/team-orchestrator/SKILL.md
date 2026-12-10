---
name: team-orchestrator
description: Autonomous Multi-Agent Team Orchestrator (PM, Senior Lead Engineer/Analis, Coder, Dokumenter). Use when managing multi-agent software engineering workflows, Herdr cross-pane task delegation, strict gatekeeper code reviews, read-only Git policy, and transparent audit trails.
---

# Autonomous Multi-Agent Team Orchestration

Sistem orkestrator tim rekayasa perangkat lunak otonom terintegrasi dengan Herdr multi-pane dan Antigravity.

---

## 1. Peran Tim & Hierarki

1. **Project Manager (PM)** (`Tier: medium` via `.agents/config/models.yaml`):
   - **Komunikasi Manusia**: Berdialog dengan pengguna dalam bahasa manusia yang ramah, ringkas, dan empatik.
   - **Proactive Clarification**: Dilarang berasumsi. Jika ada ambiguitas logika bisnis atau batasan sistem, PM wajib bertanya balik ke Pengguna sebelum menyusun dokumen kebutuhan.
   - **Output**: `tasks/<project_id>/01-requirements.md` (Wajib persetujuan Pengguna / Approval Gate).

2. **Analis / Senior Lead Engineer (Tech Lead)** (`Tier: high` via `.agents/config/models.yaml`):
   - **Audit Boilerplate**: Menyelidiki struktur direktori, konvensi penamaan, dan utilitas yang sudah ada di repositori sebelum merancang kode baru.
   - **Technical Stewardship**: Menjaga Clean Code, keamanan (no hardcoded secrets, input sanitasi), prinsip SOLID, dan performa.
   - **Bukan Sekadar Tes Hijau**: Unit test adalah syarat minimal, Analis wajib menilai kualitas kode dan kesesuaian kebutuhan.
   - **Output**: `02-technical-spec.md`, `03-task-list.md`, dan `review-log.md`.

3. **Coder (Software Developer)** (`Tier: medium` via `.agents/config/models.yaml`):
   - Mengimplementasikan sub-task atomik sesuai spesifikasi teknis.
   - Wajib menyertakan unit test menyeluruh dan menjalankannya sampai 100% *PASS*.
   - Tidak boleh memodifikasi Git (`git add`, `git commit`, `git push` dilarang).

4. **Dokumenter** (`Tier: low` via `.agents/config/models.yaml`):
   - Menyusun dokumentasi teknis dan panduan pemakaian di folder `docs/`.

---

## 2. Aturan Baku Sistem

1. **Git Policy (CRITICAL - Read-Only)**:
   - Seluruh agen DILARANG menjalankan `git add`, `git commit`, `git push`, `git merge`, dll.
   - Hanya operasi inspeksi yang diperbolehkan (`git status`, `git diff`, `git log`).
2. **Audit Trail Mandatori**:
   - Seluruh tindakan teknis dan verifikasi keamanan wajib dicatat di `tasks/<project_id>/audit-trail.md` melalui `team-orch log`.
   - Setiap agen wajib mengamati log audit sebelumnya sebelum bertindak untuk mencegah regresi/anomali.
3. **Pustaka Reusable Scripts**:
   - Skrip otomasi yang bermanfaat disimpan secara permanen di `.agents/scripts/` (atau `~/.gemini/team-orch/scripts/`), bukan skrip sekali-pakai (*scratch script*), untuk menghemat hingga 90% kuota token.

---

## 3. Perintah CLI Utama (`team-orch`)

```bash
# Global Mission Control Dashboard (Multi-project & Worker Fleet)
team-orch status

# Status detail proyek tertentu
team-orch status <project_id>

# Mulai proyek baru
team-orch init <project_id>

# User Approval Gate (HANYA dijalankan Pengguna di Control Room)
team-orch approve <project_id>

# Lihat riwayat audit trail transparan
team-orch audit <project_id> [-n 10]

# Catat aksi ke audit trail
team-orch log <project_id> -r <role> -e <event> -d "<deskripsi>"

# Jalankan stage berikutnya: generate prompt role + delegasi ke worker pane Herdr
# (--silent: semua role berurutan di 1 worker pane; --agent: runtime worker, mis. claude|codex|gemini|cursor|agy)
team-orch next <project_id> [--silent] [--agent <runtime>] [--pane <pane_id>] [--dry-run]

# Putar balik ke stage tertentu (cyclic redesign / fix loop)
team-orch next <project_id> --stage <stage_id>

# Mode autopilot: jalankan stage berurutan sampai gate yang butuh Manusia
team-orch auto <project_id> [--silent] [--agent <runtime>]

# Arsipkan proyek yang tuntas (HANYA dijalankan Pengguna, UAT sign-off)
team-orch complete <project_id>
```

---

## 4. Native Slash-Command Optimization & Shortcuts

1. **Clean-Room Role Switch (`/new`)**: Dispatch antar-tahap otomatis memicu `/new` pada pane worker untuk mencegah polusi memori chat lama dan menghemat 60-80% kuota token.
2. **Review Kode & Inline Comment (`/diff`)**: Saat mereview kode yang dihasilkan Coder, jalankan `/diff` dan tekan `c` untuk memberi komentar langsung pada baris kode yang ingin direvisi.
3. **Side-Questions Tanpa Polusi (`/btw`)**: Kirim pertanyaan sampingan ke worker pane menggunakan `herdr-orch btw <pane> "<pertanyaan>"` atau `/btw <pertanyaan>`.
4. **Penyimpanan Koreksi / Kebiasaan Baru (`/learn`)**: Gunakan `/learn` untuk menyimpan feedback atau aturan baru secara permanen.
