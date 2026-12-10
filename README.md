# 🤖 Extensible Autonomous Multi-Agent Orchestration Framework

Sebuah *universal engine* untuk merancang, mengorkestrasi, dan menjalankan **tim agen AI otonom** di berbagai domain rekayasa (Software Engineering, Game Studio, Cyber Security, QA Automation, Data Pipelines, dsb.) berbasis **Antigravity** dan **Herdr** multi-pane orchestration.

Framework ini dirancang agar siapapun dapat **membuat peran agen baru**, **menentukan basis pengetahuan (SOP/RBAC)**, dan **merangkai alur kerja (workflow)** khusus sesuai kebutuhan bisnis dengan disiplin tinggi, efisiensi kuota token cerdas (*adaptive model auto-switching*), dan perlindungan kendali manusia (*Human-in-the-Loop & UAT Sign-off*).

---

## 📋 Daftar Isi
1. [Konsep Inti: 3 Pilar Modular Framework](#-konsep-inti-3-pilar-modular-framework)
2. [Runtime-Agnostic: Satu Standar untuk Semua Agen AI](#-runtime-agnostic-satu-standar-untuk-semua-agen-ai)
3. [Dual Execution Topology (Fleet vs Silent Mode)](#-dual-execution-topology-fleet-vs-silent-mode)
4. [Katalog Preset Bawaan (Starter Kits)](#-katalog-preset-bawaan-starter-kits)
5. [Dua Cara Penggunaan (User Experience)](#-dua-cara-penggunaan-user-experience)
   - [Metode A: Delegasi Percakapan ke Asisten AI (Rekomendasi)](#metode-a-delegasi-percakapan-ke-asisten-ai-rekomendasi)
   - [Metode B: Kontrol Mandiri via CLI `team-orch`](#metode-b-kontrol-mandiri-via-cli-team-orch)
6. [Instalasi Cepat (1-Klik Multi-Device)](#-instalasi-cepat-1-klik-multi-device)
7. [Struktur Direktori Framework](#-struktur-direktori-framework)
8. [Aturan Rekayasa & Standar Keamanan](#-aturan-rekayasa--standar-keamanan)
9. [Referensi Perintah Lengkap CLI](#-referensi-perintah-lengkap-cli)

---

## 🌟 Konsep Inti: 3 Pilar Modular Framework

Framework ini dibangun di atas 3 pilar modular yang dapat dikombinasikan secara bebas:

```
                  ┌──────────────────────────────────────────────┐
                  │          1. MODULAR AGENT ROLES              │
                  │   Definisi Persona, Model AI Tier & Tugas    │
                  │       (Game Designer, Security, Coder)       │
                  └──────────────────────┬───────────────────────┘
                                         │
                  ┌──────────────────────▼───────────────────────┐
                  │       2. SCOPED KNOWLEDGE BASE & RBAC        │
                  │   Pedoman, SOP & Hak Akses Berbasis Peran    │
                  │    (Clean Code, GDD Standard, API Rules)     │
                  └──────────────────────┬───────────────────────┘
                                         │
                  ┌──────────────────────▼───────────────────────┐
                  │        3. WORKFLOW STATE MACHINE             │
                  │  Rangkaian Tahapan Kerja & Gerbang Evaluasi  │
                  │    (Artifact Gates -> Final UAT Sign-off)    │
                  └──────────────────────────────────────────────┘
```

### 1. Modular Agent Roles (`team-orch role`)
Bebas mendefinisikan peran agen spesialis apa pun dengan model AI tier yang tepat:
* **Tier Low (`gemini-3.8-flash-low`)**: Dokumenter, syntax checker, formatter, status tracker (hemat kuota 90%).
* **Tier Medium (`gemini-3.8-flash-high`)**: Developer, bug fixer, QA tester, logic builder.
* **Tier High (`gemini-3.1-pro-high`)**: Tech Lead/Analis, Game Designer, Security Auditor, System Architect.

Role bawaan: `project-manager`, `analyst`, `coder`, `qa-engineer`, `devops`, `documenter`, dan `ui-ux-designer` (*Principal UI/UX & Product Experience Architect* untuk Web & Mobile: riset referensi produk nyata, sesi Grill-Me bersama Pengguna, spesifikasi UI/UX, dan audit pengalaman visual hasil implementasi).

### 2. Scoped Knowledge Base & RBAC (`team-orch knowledge`)
* **Anti-Prompt Stuffing**: Agen tidak dijejali semua panduan di prompt awal. Materi teknis disimpan terstruktur dan diakses sesuai kebutuhan (*pull-on-demand*).
* **Role-Based Access Control (RBAC)**: Dokumen knowledge hanya dapat dibaca oleh agen yang berwenang (misal: aturan database hanya untuk `coder` dan `analyst`).
* **Human-Governed Knowledge**: Agen hanya dapat mengusulkan draf (`draft`). Draf baru resmi terbit setelah disetujui manusia (`approve`).

### 3. Arsitektur 2 Domain & Multi-Domain Isolation (`team-orch domain`)
Framework memisahkan secara tegas antara **Base Domain** (publik, *Day-1 Employee / Zero Institutional Knowledge*) dan **Specific Domain Packs** (aset privat organisasi seperti nama aplikasi, domain internal, template berlogo, pejabat, dan boilerplate khusus — disimpan di `.agents/domains/` yang otomatis di-`gitignore` serta `~/.gemini/team-orch/domains/` untuk penggunaan lintas-proyek):
* **`base` Domain Default**: Siap pakai di proyek mana pun tanpa bias institusional.
* **Domain Switching & Project Binding Guard**: Setiap proyek mengunci `domain_id`-nya di `project.yaml`. `team-orch next` akan memblokir eksekusi apabila domain aktif berbeda dengan domain proyek guna mencegah konteks bercampur (*anti-hallucination guardrail*).
* **Meta-Studio Discovery & Upgrade (`.agents/meta-studio/`)**: Mekanisme bawaan untuk meriset, merancang, dan meng-upgrade role, skill, maupun domain pack baru di instalasi mana pun.

### 3. Workflow State Machine & Artifact Gates (`team-orch workflow`)
* Menghubungkan agen-agen ke dalam tahapan sekuensial dengan kontrak berkas yang jelas (*input & output artifacts*).
* **Artifact Barrier**: Agen di tahap selanjutnya tidak akan dijalankan sebelum artefak dari tahap sebelumnya benar-benar valid di disk (mencegah halusinasi atau lompat tahapan).
* **Framework Final User Sign-off Gate (UAT)**: Agen pekerja DILARANG mengarsipkan proyek secara sepihak. Setelah seluruh tahapan agen selesai, proyek otomatis menunggu peninjauan dan persetujuan akhir Pengguna di Control Room via `team-orch complete`.

---

## 🔌 Runtime-Agnostic: Satu Standar untuk Semua Agen AI

Sejak **v1.3.0**, team-orch tidak lagi terikat pada Antigravity. Aturan, role, skill, guardrail, dan worker pane yang sama dapat dipakai oleh **Antigravity (agy), Claude Code, OpenAI Codex CLI, Gemini CLI, Cursor**, serta agen lain yang membaca `AGENTS.md` (opencode, Windsurf, Copilot, Amp, Kilo, dll.). Agen yang berbeda boleh bergantian mengerjakan proyek yang sama, karena sumber kebenaran selalu ada di file `.agents/tasks/active/<project_id>/`.

| Komponen | Satu Sumber | Dipasang ke runtime sebagai |
| :--- | :--- | :--- |
| Aturan | `.agents/rules/core.md` + `rules/adapters/<runtime>.md` | `~/.gemini/GEMINI.md`, `~/.claude/CLAUDE.md`, `~/.codex/AGENTS.md`, `.cursor/rules/team-orch.mdc`, `AGENTS.md` (blok bertanda `team-orch:begin/end`; isi milik pengguna di luar blok tidak disentuh) |
| Skill | `.agents/skills/<name>/SKILL.md` | Symlink di `~/.claude/skills`, `~/.codex/skills`, `~/.gemini/skills`, dan salinan di `~/.gemini/config/skills` |
| Role | `roles/<role>.md` + `.yaml` | Subagent native (Claude: `~/.claude/agents/<role>.md`, model sesuai tier) atau skill `team-orch-roles` |
| Guardrail | `.agents/hooks/universal-guard.py` | Hook pre-tool: Claude `PreToolUse`, Codex `PreToolUse`, Gemini `BeforeTool`, Cursor `beforeShellExecution`/`beforeReadFile`, Antigravity `PreToolUse` |
| Worker | `.agents/config/agent-runtimes.json` | `herdr agent start --kind <runtime>` + slash lifecycle per runtime (`/new` vs `/clear`, `/model`) |

```bash
team-orch agents list                         # Runtime yang didukung & terdeteksi
team-orch agents sync                         # Pasang standar ke semua runtime terdeteksi (global, dengan backup)
team-orch agents sync --tool claude,codex     # Hanya runtime tertentu
team-orch agents sync --scope project         # Tulis AGENTS.md / CLAUDE.md / .cursor/rules ke repo proyek
team-orch agents doctor                       # Deteksi drift konfigurasi terhadap standar
team-orch agents remove --tool all            # Cabut semua integrasi (dipakai uninstaller)
team-orch guard check --cmd "git push"        # Pemeriksaan manual untuk runtime tanpa hook

team-orch init my-app --agent claude          # Worker pane proyek ini menjalankan Claude Code
team-orch next my-app --agent codex           # Ganti runtime worker untuk stage berikutnya
herdr-orch ensure-worker --agent gemini       # Buka worker pane Gemini CLI
```

**Prioritas runtime worker:** `--agent` → `worker_agent` di `project.yaml` → env `TEAM_ORCH_WORKER_AGENT` → `default_worker_agent` di `agent-runtimes.json` (default `agy`). Pemetaan tier → model per runtime diatur di `tier_models` (Antigravity tetap memakai `models.yaml`). Override per workspace: `.agents/config/agent-runtimes.json`.

**Mode Meta-Architect:** area framework (`cmd/`, `.agents/hooks/`, `.agents/skills/`, `.agents/roles/`) terkunci untuk agen. Untuk pengembangan framework, Pengguna sendiri membuat marker sesi di `<repo>/.agents/` (lihat `universal-guard.py`). Marker ini hanya berlaku di repo framework, kedaluwarsa setelah 8 jam, dan tidak bisa dibuat atau dihapus oleh agen. Guard git, secret, knowledge, dan gerbang manusia tetap aktif.

---

## 🔀 Dual Execution Topology (Fleet vs Silent Mode)

Framework mendukung 2 mode eksekusi terminal di Herdr:

| Mode Eksekusi | Opsi Perintah | Karakteristik | Cocok Untuk |
|---|---|---|---|
| **🌐 FLEET MODE (Default)** | *(tanpa flag)* | **1 Agen = 1 Dedicated Terminal Pane**.<br>Menghadirkan dinamika visual transparan di mana agen saling berdialog dan berkolaborasi secara real-time di layar. | Demo tim, pemantauan visual langsung, audit kerja transparan. |
| **🔕 SILENT MODE** | `--silent` | **Single Shared Worker Pane**.<br>Seluruh agen pekerja dieksekusi bergantian secara sekuensial di 1 jendela terminal latar belakang tanpa membelah layar. | Menghemat jendela terminal, pengerjaan senyap di background, perangkat dengan layar terbatas. |

---

## 📦 Katalog Preset Bawaan (Starter Kits)

Framework menyediakan preset bawaan yang langsung siap digunakan atau dijadikan rujukan:

1. **`standard-software-house` (5-Tier SDLC)**:
   * Alur: PM (Scope) $\rightarrow$ Analis (Tech Spec) $\rightarrow$ Coder (TDD Build) $\rightarrow$ Analis (Quality Review) $\rightarrow$ Dokumenter (Docs) $\rightarrow$ UAT Pengguna.
2. **`rapid-prototype` (Fast MVP)**:
   * Alur: PM (Scope) $\rightarrow$ Coder (Direct Build) $\rightarrow$ Dokumenter (Quick Notes) $\rightarrow$ UAT Pengguna.
3. **`bug-fix-squad` (Hotfix / Incident)**:
   * Alur: Analis (Root Cause Analysis) $\rightarrow$ Coder (Patch & Regression Test) $\rightarrow$ Analis (Verification) $\rightarrow$ UAT Pengguna.
4. **`monorepo-split-service` (Split BE/FE + UI/UX, Siklikal)**:
   * Alur: PM (Scope) $\rightarrow$ UI/UX Designer (Riset & Grill-Me) $\rightarrow$ Analis (Contract-First `spec/`) $\rightarrow$ Coder BE $\rightarrow$ Analis (BE Gate) $\rightarrow$ Coder FE $\rightarrow$ UI/UX (UX Audit) $\rightarrow$ Analis (FE & Split Gate) $\rightarrow$ QA $\rightarrow$ Dokumenter, dengan loop balik ke stage desain/implementasi bila ada temuan.
   * Boilerplate tiap service dirujuk lewat `boilerplate_ref` dan diambil dari domain aktif; bila tidak ada, PM menanyakan Pengguna lalu menawarkan penyimpanan ke domain Pengguna.
5. **Custom Domain Workflows**:
   * Pengguna bebas membuat alur baru seperti `game-studio-pipeline`, `devsecops-audit`, atau `data-pipeline` via `team-orch workflow create`.

---

## 👥 Dua Cara Penggunaan (User Experience)

### Metode A: Delegasi Percakapan ke Asisten AI (Rekomendasi)
Jika Anda menggunakan Antigravity IDE atau `agy` CLI, Anda tidak perlu menghafal dan mengetik perintah CLI satu per satu. **Cukup beri instruksi manusia ke agen AI Anda**:

> *"Tolong buatkan agen Game Designer ber-tier high, buatkan draf knowledge standar GDD, dan rangkai workflow game-studio-pipeline untuk membuat game indie."*

Asisten AI Anda akan langsung mengeksekusi perintah pembuatan berkas, menyusun draf knowledge, dan merangkai alur kerja untuk Anda secara instan di workspace!

---

### Metode B: Kontrol Mandiri via CLI `team-orch`

Jika Anda lebih menyukai kendali penuh lewat terminal, gunakan perintah CLI berikut:

#### 1. Membuat Role Agen Baru:
```bash
team-orch role create game-designer \
  --title "Game Designer & Mechanics Architect" \
  --tier high \
  --desc "Merancang gameplay loop, sistem mekanika, balancing ekonomi, dan menyusun GDD"
```

#### 2. Membuat & Mengesahkan Knowledge Baru:
```bash
# 1. Siapkan draf materi
team-orch knowledge draft gdd-standard --title "Standar Game Design Document"

# 2. (Edit isi draf di .agents/knowledge/.drafts/gdd-standard.md)

# 3. Sahkan draf dan tetapkan izin akses (RBAC)
team-orch knowledge approve gdd-standard --access game-designer,coder --category gamedev
```

#### 3. Membuat Cetak Biru Workflow Baru:
```bash
team-orch workflow create game-studio-pipeline \
  --name "Indie Game Studio Pipeline" \
  --desc "Alur: Game Designer (GDD) -> Coder (Prototype) -> Game Designer (Audit) -> Dokumenter"
```

#### 4. Menjalankan Proyek:
```bash
# Inisialisasi proyek baru dengan workflow kustom
team-orch init retro-platformer --workflow game-studio-pipeline [--silent]

# Jalankan tahapan kerja
team-orch next retro-platformer

# Pantau status proyek
team-orch status retro-platformer

# Tinjau hasil kerja (UAT) dan arsipkan setelah tuntas
team-orch complete retro-platformer
```

---

## ⚡ Instalasi Cepat (1-Klik Multi-Device)

### 1-Prompt Setup via Agen AI (Laptop/Komputer Baru)
Kirim prompt berikut ke agen AI di komputer baru Anda:

> *"Tolong terapkan dan pasang autonomous multi-agent framework dari repositori ini: https://github.com/praharawidian-twp/team-orch"*

Agen AI akan secara otomatis meng-clone repositori, menjalankan instalasi wizard, mengonfigurasi binary ke PATH, dan memverifikasi kesiapan lingkungan.

### Setup Manual via Terminal:
```bash
git clone https://github.com/praharawidian-twp/team-orch.git team-orch
cd team-orch
./cmd/team-orch setup
source cmd/env.sh
```

### Upgrade dari Versi Sebelumnya (mis. v1.2.0 → v1.3.0):
```bash
cd team-orch && git pull                          # ambil rilis terbaru
TEAM_ORCH_ASSETS_DRY_RUN=1 ./installer/install.sh # (opsional) pratinjau: apa yang akan berubah
./installer/install.sh                            # pasang/upgrade
./installer/verify.sh                             # verifikasi
```
Installer bersifat **upgrade-safe** terhadap kustomisasi Pengguna:

| Lokasi | Saat upgrade |
| :--- | :--- |
| Aset global (`~/.gemini/team-orch/{config,roles,workflows,templates,knowledge,skills,rules}`) dan skill framework di `~/.gemini/config/skills/` | File yang **belum diubah** diperbarui (versi lama dibackup ke `backups/upgrade-<ts>/`). File yang **dikustomisasi** dipertahankan; versi upstream baru ditaruh di `upgrade-pending/<ts>/` untuk ditinjau (`diff -u`). File buatan Pengguna (role/workflow/skill baru) tidak disentuh. |
| `knowledge/registry.yaml` yang dikustomisasi | Entri upstream baru ditambahkan; entri milik Pengguna tetap. |
| Domain pack (`~/.gemini/team-orch/domains/`, `.agents/domains/`) & domain aktif | Tidak pernah disentuh. |
| Aturan di `GEMINI.md`/`CLAUDE.md`/`AGENTS.md` | Hanya blok `team-orch:begin … end` yang diperbarui; tulisan Pengguna di luar blok tetap. |
| Hook config runtime (`settings.json`, `hooks.json`) | Entri team-orch diperbarui; hook milik Pengguna/pihak lain tetap. |
| CLI (`team-orch`, `herdr-orch`, …) & guardrail (`hooks/*.py`) | Selalu diperbarui (milik framework). |

Deteksi "belum diubah" memakai manifest instalasi (`~/.gemini/team-orch/.install-manifest.json`); untuk instalasi lama tanpa manifest dipakai riwayat git repo. Paksa timpa file kustom (tetap dibackup): `TEAM_ORCH_ASSETS_FORCE=1 ./installer/install.sh`.

**Rekomendasi kustomisasi agar upgrade mulus:** override per-proyek di `.agents/roles/`, `.agents/workflows/` (meng-override versi global dengan id sama); hal spesifik organisasi di **domain pack**; dan teks tambahan di luar blok `team-orch:begin … end`. Untuk proyek yang punya salinan aturan lama, jalankan `team-orch agents sync --scope project` di root proyek.

### Bundled Skills Bawaan (Saat Instalasi Pertama):
Framework ini membawa paket skill siap pakai di `.agents/skills/` (disalin ke `~/.gemini/team-orch/skills/` saat instalasi):
- **Governance & Orchestration**: `agent-governance`, `devsecops-guardian`, `domain-onboarding`, `herdr-orchestrator`, `team-orchestrator`
- **Engineering & QA**: `tech-lead-analyst`, `qa-test-specialist`, `ui-evidence-capture`, `office-document-suite`
- **Everything Claude Code (ECC) Bundle**: `ecc`, `ecc-guide`, `ecc-recipes` (verification loops, TDD, context budget, strategic compact) — materi pihak ketiga dari [Everything Claude Code](https://github.com/affaan-m/everything-claude-code) (MIT, © 2026 Affaan Mustafa); lihat [`THIRD_PARTY_NOTICES.md`](./THIRD_PARTY_NOTICES.md)
- **Meta & Discovery**: `.agents/meta-studio/` (`agent-builder`, blueprint role/skill upgrade)

---

## 📂 Struktur Direktori Framework

```text
agent-framework/
├── .agents/
│   ├── knowledge/                # 📚 Scoped Knowledge Base & Access Control (RBAC)
│   │   ├── registry.yaml         # Master Access Control List (ACL)
│   │   ├── topics/               # Dokumen panduan aktif berbasis topik
│   │   └── drafts/               # Tempat draf knowledge menunggu persetujuan
│   ├── roles/                    # 🎭 Definisi persona dan sistem prompt agen
│   │   ├── project-manager.yaml
│   │   ├── analyst.yaml
│   │   ├── coder.yaml
│   │   ├── documenter.yaml
│   │   ├── qa-engineer.yaml
│   │   ├── devops.yaml
│   │   ├── ui-ux-designer.yaml
│   │   └── <custom-role>.yaml    # Peran agen baru buatan pengguna
│   ├── workflows/                # 🔄 Cetak biru alur kerja (State Machine DAG)
│   │   ├── standard-software-house.yaml
│   │   ├── rapid-prototype.yaml
│   │   ├── bug-fix-squad.yaml
│   │   ├── enterprise-sdlc-devops.yaml
│   │   ├── monorepo-split-service.yaml
│   │   └── <custom-workflow>.yaml
│   ├── tasks/                    # 📁 Task Scratchpad & Isolasi Proyek
│   │   ├── active/               # Proyek yang sedang berjalan
│   │   └── completed/            # Arsip proyek yang telah disetujui Pengguna (UAT)
│   ├── bus/                      # 📨 Inter-Agent Message Bus & Event Queue
│   └── templates/                # Template dokumen baku & starter blueprints
├── cmd/                          # 🛠️ Tools & Utilitas Mandiri (Self-Contained Executables)
│   ├── team-orch                 # Core Orchestrator CLI
│   ├── herdr-orch                # Herdr Multi-Pane Engine & Adaptive Model Switcher
│   ├── agy-auto                  # Wrapper Autonomous Antigravity Runner
│   └── env.sh                    # Shell helper untuk menambahkan ./cmd ke $PATH
├── installer/                    # Skrip install, verify, dan clean uninstall
├── CONTRIBUTING.md               # Standar resmi Git Branching, Tagging & Conventional Commits
├── AGENTS.md                     # Aturan baku orkestrasi & batasan agen
├── GEMINI.md                     # Aturan global workspace Antigravity
└── README.md                     # Dokumentasi utama framework
```

---

## 🛡️ Aturan Rekayasa & Standar Keamanan

1. **Strict Git Read-Only Policy**: Seluruh agen AI secara mutlak **DILARANG** menjalankan perintah pemutasi Git (`git add`, `git commit`, `git push`, dll). Hanya Pengguna/Human yang berwenang melakukan mutasi Git.
2. **Deterministic 0-Token Preflight (`team-orch preflight <id>`)**: Memvalidasi sintaks kode (Python AST, JSON, Node syntax) secara deterministik lokal sebelum diajukan ke tahap review untuk mencegah pemborosan token model.
3. **Circuit Breaker Guardrail**: Menghentikan perdebatan atau revisi berulang tanpa akhir secara otomatis (maksimal 2 putaran tanya-jawab dan 3 penolakan revisi) demi mencegah token burn.
4. **Context Budgeting (`team-orch contract <id> --role <role>`)**: Memangkas penggunaan context window 60-75% dengan hanya mengekstrak artefak yang relevan bagi peran yang sedang bertugas.

---

## 🛠️ Referensi Perintah Lengkap CLI

```bash
# === MANAJEMEN ROLE AGEN ===
team-orch role list                                  # Daftar seluruh peran agen terdaftar
team-orch role create <id> --title <t> --tier <low|medium|high>  # Buat peran agen baru

# === MANAJEMEN KNOWLEDGE BASE (RBAC) ===
team-orch knowledge list [--role <role>]             # Katalog materi sesuai izin akses
team-orch knowledge read <topic_id> [--role <role>]  # Baca dokumen panduan resmi
team-orch knowledge draft <topic_id> --title <t>     # Buat draf panduan baru
team-orch knowledge approve <draft_id> --access <a>  # Sahkan draf menjadi dokumen aktif

# === MANAJEMEN WORKFLOW ===
team-orch workflow list                              # Katalog cetak biru alur kerja
team-orch workflow show <workflow_id>                # Tampilkan diagram tahapan workflow
team-orch workflow create <id> --name <n>            # Buat alur kerja kustom baru

# === MANAJEMEN DOMAIN (2-DOMAIN ISOLATION & SWITCHING) ===
team-orch domain list                                # Daftar domain (base + specific domain packs)
team-orch domain current                             # Cek active domain & context binding saat ini
team-orch domain init <id> --org <org> [-i]          # Buat Specific Domain Pack (opsi -i wizard interaktif)
team-orch domain use <id|base>                       # Switch active domain pack global
team-orch domain bind <project_id> <id|base>         # Ikat proyek ke domain spesifik
team-orch domain validate [<id>]                     # Audit kelengkapan domain pack
team-orch domain sync <id>                           # Sinkronkan domain pack lokal <-> ~/.gemini/team-orch/domains/

# === MANAJEMEN MODEL TERPUSAT (CENTRALIZED MODEL CONFIG & AUTO-SYNC) ===
team-orch model show                                 # Tampilkan pemetaan tier (low/medium/high) -> model aktif
team-orch model sync [--global]                      # Sinkronisasi otomatis model terbaru dari 'agy models'
team-orch model set-tier <low|medium|high> <model>   # Ubah model satu tier (otomatis berlaku ke seluruh role)
team-orch model add-api <id> --tier <t> --provider <p> --api-key-env <ENV> [--set-primary]
team-orch model remove-api <id>                      # Hapus model API Key (BYOK) kustom

# === RUNTIME AGEN (RUNTIME-AGNOSTIC v1.3.0) ===
team-orch agents list | show <runtime>                    # Katalog runtime (agy, claude, codex, gemini, cursor, generic)
team-orch agents sync [--tool <ids>|all] [--scope global|project] [--only rules,skills,subagents,hooks] [--dry-run] [--force]
team-orch agents doctor [--scope project]                 # Cek drift konfigurasi runtime
team-orch agents remove [--tool <ids>|all]                # Cabut integrasi team-orch dari runtime
team-orch guard check --cmd "<perintah>" | --write <path> | --read <path>

# === EKSEKUSI PROYEK & TAHAPAN ===
team-orch init <project_id> [--workflow <id>] [--domain <id>] [--silent] [--agent <runtime>]  # Mulai proyek
team-orch next <project_id> [--silent] [--force] [--agent <runtime>]  # Jalankan tahapan berikutnya
team-orch approve <project_id>                            # Setujui dokumen kebutuhan awal
team-orch status [project_id]                             # Pantau dasbor Mission Control
team-orch complete <project_id>                           # Verifikasi UAT & arsipkan proyek

# === AUDIT & TELEMETRI ===
team-orch audit <project_id> [-n 10]                      # Riwayat transparansi audit trail
team-orch log <id> -r <role> -e <event> -d "<deskripsi>"  # Catat aktivitas ke audit trail
team-orch resolve <project_id>                            # Buka kunci Circuit Breaker
```

---

## 📄 Lisensi
Framework ini dirilis di bawah [Lisensi MIT](LICENSE). Bebas diadaptasi, diperluas, dan digunakan untuk kebutuhan tim engineering atau studio AI Anda.

Materi pihak ketiga yang dibundel (skill `ecc`, `ecc-guide`, `ecc-recipes` dari Everything Claude Code) tetap berada di bawah lisensi aslinya (MIT). Rincian dan teks lisensinya ada di [`THIRD_PARTY_NOTICES.md`](THIRD_PARTY_NOTICES.md).
