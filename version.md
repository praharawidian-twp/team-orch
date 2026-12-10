# Document Version & Release History

**Version Saat Ini** : `v1.3.0`
**Tanggal Rilis**    : `2026-12-10`
**Deskripsi Singkat** : team-orch menjadi standar **runtime-agnostic**: satu sumber aturan (`.agents/rules/core.md`), skill, role, guardrail (`universal-guard.py`), dan registry runtime (`agent-runtimes.json`) yang dipasang otomatis ke Antigravity, Claude Code, OpenAI Codex CLI, Gemini CLI, Cursor, dan agen lain yang membaca `AGENTS.md`. Worker pane Herdr kini dapat menjalankan runtime mana pun (`--agent`).

### List Fitur yang Berjalan di Versi Ini:
1. **Vendor-Neutral Core Rules (`.agents/rules/core.md` + `rules/adapters/*.md`)**: Satu sumber aturan untuk semua runtime. Aturan dirender ke file rules masing-masing runtime sebagai blok bertanda `team-orch:begin/end`, sehingga isi milik pengguna di luar blok tidak tersentuh.
2. **Agent Runtime Adapter (`team-orch agents list|show|sync|doctor|remove`)**: Sinkronisasi rules, skills (symlink/copy), subagent role native (Claude), dan hook pre-tool ke setiap runtime yang terdeteksi, baik global maupun per proyek. Sinkronisasi idempoten, membuat backup otomatis, dan mendukung dry-run.
3. **Universal Guard (`.agents/hooks/universal-guard.py`)**: Satu guardrail untuk 5 format hook (Claude, Codex, Gemini, Cursor, Antigravity). Mencakup git read-only yang sadar posisi perintah (heredoc, `bash -c`, `$(...)`), tiga gerbang manusia, serta orkestrasi guardrail yang sudah ada (knowledge, anti-assumption, secret, self-improvement). Pemeriksaan manual tersedia lewat `team-orch guard check`.
4. **Multi-Runtime Herdr Workers (`herdr-orch` v0.6.0)**: `--agent claude|codex|gemini|cursor|agy` untuk `ensure-worker`, `delegate`, `reset`, `compact`, dan `switch-model`. Worker diluncurkan via `herdr agent start --kind <runtime>`, tier dipetakan ke model per runtime (`tier_models`), dan slash lifecycle per runtime (`/clear` vs `/new`, `/model`). Runtime pane disimpan di state.
5. **Per-Project Worker Runtime**: `team-orch init/next/auto --agent <runtime>` disimpan ke `worker_agent` di `project.yaml`.
6. **Mode Meta-Architect**: Marker sesi yang dibuat manusia di repo framework (TTL 8 jam) membuka proteksi path framework khusus untuk pengembangan framework. Agen tidak dapat membuat atau menghapus marker tersebut.
7. **Seluruh kapabilitas versi sebelumnya** (`v1.2.0` dan sebelumnya) tetap berjalan. 95 unit test lulus (76 lama + 19 baru).

---

## History Versi

### # version 1.3.0
- **Tanggal Edit**: `2026-12-10`
- **Deskripsi Singkat**: Rilis Runtime-Agnostic: team-orch dapat dipakai oleh Antigravity, Claude Code, Codex, Gemini CLI, Cursor, dan agen lain berbasis `AGENTS.md` dengan satu standar aturan, role, skill, guardrail, dan worker.
- **Tabel Rincian Perubahan**:

| Berkas / Direktori | Jenis Perubahan | Alasan / Informasi Konteks | Impact ke Versi Sebelumnya | Kategori / Keamanan |
| :--- | :--- | :--- | :--- | :--- |
| `.agents/rules/core.md`, `.agents/rules/adapters/*.md` | Berkas Baru | Aturan inti vendor-neutral (gabungan `AGENTS.md` + `GEMINI.md`) beserta addendum per runtime. | `AGENTS.md`, `GEMINI.md`, dan `CLAUDE.md` di repo kini digenerate dari sumber ini. | Governance / Docs |
| `.agents/config/agent-runtimes.json` | Berkas Baru | Registry runtime: target rules, skills, subagents, hooks, dan worker (kind, launch args, tier_models, slash). JSON dipilih agar zero-dependency. | Dapat dioverride per workspace. | Architecture / Config |
| `cmd/agent_adapters.py` | Berkas Baru | Engine sync/remove/doctor dan helper worker; subcommand `agents` & `guard` untuk `team-orch`. | Tidak mengubah perilaku subcommand lama. | Core Engine |
| `.agents/hooks/universal-guard.py` | Berkas Baru | Guardrail lintas runtime + perbaikan false positive (teks heredoc, kata `complete` di perintah biasa, folder `cmd/` milik proyek lain seperti Go). | Guardrail lama tetap dipakai sebagai engine pemeriksa. | Security / DevSecOps |
| `cmd/herdr-orch` | Upgrade (`v0.6.0`) | Worker multi-runtime (`--agent`) dengan launch via `herdr agent start --kind`, slash lifecycle, dan resolusi model per runtime. | Default tetap `agy` dengan perilaku identik (76 test lama lulus). | Orchestrator CLI |
| `cmd/team-orch` | Upgrade (`v1.3.0`) | `agents`/`guard` subcommand; `--agent` di `init/next/auto` → `worker_agent` manifest; `ensure_agy_auto_installed` hanya untuk runtime agy. | Kompatibel mundur. | Team Orchestrator CLI |
| `.agents/skills/team-orchestrator/`, `.agents/skills/team-orch-roles/` | Berkas Baru | Skill orchestrator dipindah dari heredoc installer menjadi sumber tunggal; skill adopsi role untuk runtime tanpa subagent. | Installer menyalin dari repo. | Skills |
| `installer/install.sh`, `installer/uninstall.sh` | Modifikasi | Memasang `rules/`, `hooks/`, `agent_adapters.py`, lalu `team-orch agents sync` untuk runtime terdeteksi (`TEAM_ORCH_SKIP_AGENT_SYNC=1` untuk melewati). Uninstaller mencabut integrasi runtime sebelum menghapus file, agar hook yatim tidak memblokir tool (python exit 2). | Fallback legacy `GEMINI.md` tetap ada. | Installer |
| `tests/test_agent_adapters.py` | Berkas Baru | 19 unit test: managed block, sync global/project, idempotensi, preservasi konfigurasi pihak lain, remove, guard 5 format, marker Meta-Architect, worker herdr multi-runtime. | 95/95 lulus. | Automated Testing |
| `.gitignore` | Modifikasi | Marker sesi Meta-Architect tidak boleh ter-commit. | - | Security |
| `.agents/roles/ui-ux-designer.md`, `.agents/roles/ui-ux-designer.yaml` | Role Baru | *Principal UI/UX & Product Experience Architect* (Web & Mobile, tier `high`): wajib riset referensi produk nyata (anti-asumsi), sesi Grill-Me bersama Pengguna, menyusun `01b-ui-ux-spec.md`, dan mengaudit pengalaman visual hasil implementasi. Generik, tanpa aset institusi. | Role lama tidak berubah. | Roles / UX |
| `.agents/workflows/monorepo-split-service.yaml` | Workflow Baru | SDLC siklikal Monorepo Split-Deployment: PM → UI/UX → Analis (contract-first `spec/`) → Coder BE → BE Gate → Coder FE → UX Audit → FE & Split Gate → QA → Dokumenter, dengan rute loop balik (redesign/fix) dan circuit breaker. Boilerplate per service via `boilerplate_ref` dari domain aktif. | Workflow lama tidak berubah. | Workflows |
| `cmd/team-orch` (`load_workflow`, `list_all_workflows`), `tests/test_workflow_resolution.py` | Modifikasi | Workflow global `~/.gemini/team-orch/workflows/` kini dibaca: urutan lokal `.agents/workflows/` → global → default `standard-software-house`; daftar workflow menggabungkan keduanya (id lokal meng-override global, tanpa duplikasi). ID workflow divalidasi (anti path traversal). 4 unit test. | Proyek di luar repo framework kini melihat semua workflow resmi, bukan hanya default. | Team Orchestrator CLI |
| `.agents/skills/team-orchestrator/SKILL.md`, `.agents/docs/PANDUAN-BUAT-AGEN-KUSTOM.md`, `.agents/hooks/universal-guard.py` | Modifikasi | Contoh perintah usang `team-orch prompt`/`dispatch` diganti `team-orch next` / `auto` (`--silent`, `--agent`, `--stage`); gerbang manusia ditandai eksplisit. `universal-guard.py` diberi bit executable. | - | Skills / Docs |
| `THIRD_PARTY_NOTICES.md`, `README.md` | Berkas Baru / Modifikasi | Atribusi dan teks lisensi MIT untuk skill pihak ketiga yang dibundel sejak v1.0.0 (`ecc`, `ecc-guide`, `ecc-recipes` dari Everything Claude Code, © 2026 Affaan Mustafa), memenuhi syarat pemberitahuan lisensi MIT. | Rilis v1.0.0–v1.2.0 membundel materi ini tanpa pemberitahuan lisensi. | Legal / Compliance |
| `installer/sync_assets.py`, `tests/test_sync_assets.py` | Berkas Baru | Upgrade-safe asset sync: file yang belum diubah Pengguna diperbarui (dengan backup), file kustom dipertahankan dan versi upstream ditaruh di `upgrade-pending/<ts>/`, registry knowledge kustom digabung, file buatan Pengguna tidak disentuh. Deteksi lewat `.install-manifest.json` atau riwayat git. `TEAM_ORCH_ASSETS_DRY_RUN=1` / `TEAM_ORCH_ASSETS_FORCE=1`. 7 unit test. | Sebelumnya installer menimpa `models.yaml`, role, template, dan skill kustom tanpa peringatan. | Installer / Upgrade |
| `installer/install.sh`, `installer/verify.sh` | Modifikasi | Installer kini memasang `.agents/workflows/` ke `~/.gemini/team-orch/workflows/`. Verifikasi aturan global menerima managed block v1.3.0 (`team-orch:begin` + "Kebijakan Git Read-Only") dan tetap menerima format lama "Strict Git Policy". | `verify.sh` lulus lagi pada instalasi v1.3.0. | Installer |
| `.agents/rules/core.md` (§0), `.agents/workflows/monorepo-split-service.yaml`, role/skill/template QA | Modifikasi | Prinsip **Framework Generik, Domain Spesifik**: boilerplate, stack, dan tool QA tidak di-hardcode. Workflow memakai `boilerplate_ref` + `boilerplate_resolution` (domain aktif → tanya Pengguna → simpan ke domain Pengguna). Konteks domain kini menampilkan `id` boilerplate. | Workflow lama yang menulis nama boilerplate langsung perlu diganti ke `boilerplate_ref`. | Architecture / Governance |
| `cmd/team-orch` (`knowledge approve/reject`) | Bug Fix | Sebelumnya registry base ditulis ulang dari katalog gabungan base + domain aktif, sehingga entri knowledge domain dan field internal `_source`/`_knowledge_dir` (path absolut lokal) bocor ke registry framework. Kini hanya registry base mentah yang dibaca/ditulis, dan field berawalan `_` dibuang. | Perilaku approve/reject lain tidak berubah. | Security / Data Isolation |
| `tests/test_agent_adapters.py`, `tests/test_domain_isolation.py` | Test Baru | Test genericity (workflow tanpa boilerplate hardcode, tanpa path absolut mesin, §0 di core) dan regresi kebocoran registry saat domain aktif. | 99 test lulus (3 skip). | Automated Testing |

---

### # version 1.2.0
- **Tanggal Edit**: `2026-11-19`
- **Deskripsi Singkat**: Rilis Konfigurasi Model Terpusat (`.agents/config/models.yaml`), sinkronisasi otomatis runtime `agy models` (`gemini-4-neon-*`), dan dukungan model API Key (BYOK).
- **Tabel Rincian Perubahan**:

| Berkas / Direktori | Jenis Perubahan | Alasan / Informasi Konteks | Impact ke Versi Sebelumnya | Kategori / Keamanan |
| :--- | :--- | :--- | :--- | :--- |
| `.agents/config/models.yaml` | Upgrade (`v2.0.0`) | Menjadi satu konfigurasi terpusat pemetaan tier (`low`, `medium`, `high`), katalog 23 `available_models` runtime, dan `api_key_models`. | Perubahan model cukup di 1 file tanpa mengedit ratusan file role `.yaml` / `.md`. | Architecture / Config |
| `cmd/comm_io.py` | Tambah Engine Model | Menambahkan parser/dumper YAML-JSON terpusat, `resolve_role_tier_and_model`, `sync_model_config_from_runtime`, `score_and_classify_model`, `set_tier_model_in_config`, dan `add/remove_api_key_model`. | Menyatukan logika resolusi & pemeringkatan generasi model di seluruh CLI (`team-orch` & `herdr-orch`). | Core Engine / DevSecOps |
| `cmd/herdr-orch` | Upgrade (`v0.5.0`) | Membaca tier dinamis dari `models.yaml`, deteksi TUI dinamis (`detect_model_from_snippet`), dukungan `--tier` & transisi role otomatis di `delegate_task`, serta subcommand `model-config`. | Pekerja berikutnya otomatis menerapkan `/model` sesuai tier role dari konfigurasi terpusat. | Orchestrator CLI |
| `cmd/team-orch` | Upgrade (`v1.2.0`) | Menghapus `ROLE_MODELS` hardcode, memakai `resolve_role_model()`, dan menambahkan subcommand `team-orch model <show\|sync\|set-tier\|add-api\|remove-api>`. | Seluruh katalog role, audit log, dan stage dispatch selalu selaras dengan `models.yaml`. | Team Orchestrator CLI |
| `.agents/roles/*.md` & `templates/agent-role-template.yaml` | Modifikasi | Menghapus hardcode nama model spesifik dan merujuk penuh ke `model_tier` (`low`/`medium`/`high`) via `.agents/config/models.yaml`. | Menghilangkan beban perawatan manual pada definisi role saat ada rilis model baru. | Role Configuration |
| `.agents/skills/herdr-orchestrator/SKILL.md` & `installer/install.sh` | Modifikasi | Memperbarui dokumentasi CLI `model-config` / `team-orch model` dan menyalin `.agents/config/` serta `cmd/comm_io.py` saat instalasi global. | Memastikan instalasi bersih otomatis menyertakan engine & konfigurasi model terpusat. | Installer / Docs |
| `tests/test_centralized_model_config.py` | Berkas Baru | Menambahkan 6 unit test (resolusi tier, `set-tier`, ranking generasi baru, registrasi BYOK API key, transisi pekerja beruntun, dan validasi update `gemini-4-neon`). | Verifikasi deterministik 76/76 unit test lulus tanpa regresi. | Automated Testing |

---

### # version 0.4.0
- **Tanggal Edit**: `2026-10-09`
- **Deskripsi Singkat**: Implementasi sistem keamanan berlapis, protokol tata kelola agen, upgrade standar Analis/Tech Lead, dan hook penjaga kedaulatan manusia.
- **Tabel Rincian Perubahan**:

| Berkas / Direktori | Jenis Perubahan | Alasan / Informasi Konteks | Impact ke Versi Sebelumnya | Kategori / Keamanan |
| :--- | :--- | :--- | :--- | :--- |
| `.agents/hooks/knowledge-guardrail.py` | Tambah & Perbaiki | Menjaga folder `topics/` & `registry.yaml` agar hanya dapat diubah oleh manusia, serta mendukung pengecekan diff utuh pada `replace_file_content`. | Mencegah modifikasi sepihak knowledge base oleh agen AI. | Security / Strict Hook |
| `.agents/hooks/anti-assumption-guardrail.py` | Berkas Baru | PreToolUse Hook yang mencegat penulisan `01-requirements.md` jika tidak memuat Discovery Log dan Boilerplate Reference. | Menghilangkan halusinasi spesifikasi sejak fase awal project inception. | Governance / Anti-Hallucination |
| `.agents/hooks/secret-sanitizer.py` | Berkas Baru | PreToolUse Hook untuk memblokir pembacaan file kredensial dan dump environment variables. | Menjamin 100% keamanan credential server dan confidential token host. | Security / Zero-Leak |
| `.agents/hooks.json` | Modifikasi | Perbaikan path skrip hook menjadi format relatif `hooks/*.py`. | Memperbaiki pemanggilan hook agar kompatibel dengan working dir runner `.agents/`. | Framework Core |
| `.agents/skills/agent-governance/` | Skill Baru | Modul tata kelola enterprise: stirring matrix, komunikasi file-driven via `task-handoff.md`, dan human parity. | Menjadi fondasi aturan perilaku seluruh peran agen di workspace. | Skill / Governance |
| `.agents/skills/devsecops-guardian/` | Skill Baru | Modul DevSecOps: safe actions (plan-first), non-root container benchmark, dan skrip `scan-secrets.py`. | Melindungi integritas infrastruktur dan supply-chain security. | Skill / DevSecOps |
| `.agents/skills/tech-lead-analyst/` | Skill Baru | Modul Tech Lead: rubrik review 5 dimensi, checklist kepatuhan boilerplate, template ADR, dan validator `verify-spec.py`. | Meningkatkan standar review Analis dari sekadar tes hijau ke rekayasa arsitektur handal. | Skill / Quality Assurance |
| `.agents/roles/analyst.yaml` & `.md` | Modifikasi | Mendaftarkan skill `tech-lead-analyst` dan `agent-governance`, serta mengunci tier model ke `gemini-3.1-pro-high`. | Memastikan Analis memiliki kapasitas penalaran tertinggi saat merancang arsitektur. | Role Configuration |
| `.agents/roles/devops.yaml` & `.md` | Berkas Baru | Definisi peran resmi untuk DevOps & Infrastructure Engineer. | Memungkinkan spesialisasi otomatisasi environment, container, dan CI/CD. | Role Configuration |
| `.agents/workflows/enterprise-sdlc-devops.yaml` | Berkas Baru | Blueprint alur kerja 6 tahap lengkap dengan gatekeeper Analis dan deployment DevOps. | Menambah opsi alur kerja berskala enterprise. | Workflow Blueprint |
| `cmd/team-orch` | Modifikasi | Penambahan perintah `team-orch auto`, `team-orch knowledge reject/revoke`, dan opsi `--stage` untuk navigasi/rollback tahap revisi. | Eksekusi pipa tim lebih otonom, kontrol penolakan draf lebih presisi, dan penugasan ulang revisi instan. | CLI Enhancement |
| `AGENTS.md` & `GEMINI.md` | Modifikasi | Penegasan aturan kernel Rule 10 (3-Step Inception), Rule 11 (Ad-Hoc Invocation), dan Rule 12 (Governance). | Sinkronisasi aturan sistem global dengan sesi Herdr orchestrator. | Kernel Rules |

---

### # version 0.3.0
- **Tanggal Edit**: `2026-09-23`
- **Deskripsi Singkat**: Rilis topologi Silent Mode, gerbang persetujuan akhir Pengguna (UAT Sign-off Gate), dan arsitektur agen terbuka.
- **Tabel Rincian Perubahan**:

| Berkas / Direktori | Jenis Perubahan | Alasan / Informasi Konteks | Impact ke Versi Sebelumnya | Kategori / Keamanan |
| :--- | :--- | :--- | :--- | :--- |
| `cmd/team-orch` | Fitur Baru | Penambahan opsi `--mode silent` / `--silent` untuk menjalankan seluruh pekerja di 1 single worker pane. | Pengguna dapat memilih antara visual multi-pane (Fleet) atau latar belakang senyap (Silent). | Architecture / Usability |
| `.agents/workflows/*.yaml` | Modifikasi | Pemberlakuan aturan framework invariant: seluruh alur kerja diakhiri Final UAT Gate oleh Pengguna. | Agen pekerja dilarang menyelesaikan proyek secara sepihak (`team-orch complete` dibatasi ke manusia). | Governance / Control |
| `cmd/team-orch` | Peningkatan | Pemisahan status stage index dan lock guardrail untuk mencegah multi-process race conditions. | Menjaga stabilitas manifest state saat agen worker beroperasi bersamaan. | Core Stability |

---

### # version 0.2.1
- **Tanggal Edit**: `2026-09-14`
- **Deskripsi Singkat**: Pengenalan sistem Scoped Knowledge Base (RBAC), deterministic preflight checks, dan context budgeting.
- **Tabel Rincian Perubahan**:

| Berkas / Direktori | Jenis Perubahan | Alasan / Informasi Konteks | Impact ke Versi Sebelumnya | Kategori / Keamanan |
| :--- | :--- | :--- | :--- | :--- |
| `.agents/knowledge/` | Fitur Baru | Pembagian topik knowledge berbasis role (`--role`) dan kategori. | Agen hanya memuat materi yang relevan dengan tugasnya, menghemat token konteks secara masif. | Optimization / Tokens |
| `cmd/team-orch` | Fitur Baru | Penambahan sub-perintah `team-orch preflight` dan validasi dependency lingkungan sebelum mulai. | Kegagalan sistem terdeteksi di awal sebelum memicu pembakaran kuota API agen. | Reliability |
| `cmd/team-orch` | Fitur Baru | Pemadatan event bus (`bus compaction`) dan rotasi event bus log otomatis. | Mencegah file bus log membengkak pada proyek jangka panjang. | Maintenance |

---

### # version 0.2.0
- **Tanggal Edit**: `2026-09-11`
- **Deskripsi Singkat**: Integrasi orkestrasi terminal multi-pane Herdr (`HERDR_ENV=1`) dan mekanisme Adaptive Model Auto-Switching.
- **Tabel Rincian Perubahan**:

| Berkas / Direktori | Jenis Perubahan | Alasan / Informasi Konteks | Impact ke Versi Sebelumnya | Kategori / Keamanan |
| :--- | :--- | :--- | :--- | :--- |
| `cmd/herdr-orch` | Berkas Baru | CLI utilitas untuk discovery status pane, delegasi prompt lintas terminal, dan rate-limit check. | Memungkinkan Control Room membagi tugas ke sibling terminal panes di Herdr. | Multi-Pane Fleet |
| `cmd/agy-auto` | Berkas Baru | Wrapper otomatisasi peluncuran Antigravity CLI dengan parameter headless `--dangerously-skip-permissions`. | Mengurangi intervensi manual klik konfirmasi untuk agen pekerja di background. | Automation |
| `AGENTS.md` | Aturan Baru | Penambahan protokol Adaptive Model Auto-Switching berdasarkan kompleksitas tugas (Low, Medium, High). | Menghemat hingga 90% kuota token pada tugas-tugas operasional ringan. | Quota Economy |

---

## Rekomendasi Penyesuaian Lanjutan (Enhancement Suggestions)

Berikut beberapa bagian tambahan yang direkomendasikan untuk melengkapi dokumentasi versi proyek di masa mendatang:

1. **Panduan Migrasi Antar-Versi (Migration & Upgrade Guide)**:
   - Menyediakan langkah-langkah praktis bagi pengguna saat beralih versi (contoh: verifikasi `hooks.json`, penyiapan environment `HERDR_ENV`, dan registrasi global skill ke `~/.gemini/config/skills/`).
2. **Matriks Kepatuhan Keamanan (DevSecOps & Compliance Posture)**:
   - Mencantumkan status proteksi terhadap OWASP Agentic Top 10 (AST10), zero hardcoded secrets, dan sanitasi input database/shell.
3. **Pemberitahuan Deprekasi (Deprecation Notices)**:
   - Memberikan peringatan dini jika terdapat perintah CLI atau format manifest yang akan dihentikan pada rilis berikutnya.