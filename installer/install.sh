#!/usr/bin/env bash
set -e

GREEN='\033[0;32m'
BLUE='\033[0;34m'
YELLOW='\033[1;33m'
CYAN='\033[0;36m'
NC='\033[0m'

echo -e "${BLUE}================================================================${NC}"
echo -e "${BLUE}  🚀 team-orch Runtime-Agnostic Multi-Agent Framework Installer ${NC}"
echo -e "${BLUE}================================================================${NC}"

echo -e "\n[*] Memeriksa prasyarat sistem (Prerequisites)..."

# 1. Cek Python 3
if ! command -v python3 &> /dev/null; then
    echo -e "${YELLOW}[!] Python 3 tidak ditemukan. Silakan pasang Python 3.8+ terlebih dahulu.${NC}"
    exit 1
fi
PY_VER=$(python3 -c "import sys; print(f'{sys.version_info.major}.{sys.version_info.minor}')")
echo -e "${GREEN}[✓] Python 3 terdeteksi: ${PY_VER}${NC}"

# 2. Cek Herdr (Terminal Workspace Manager)
if command -v herdr &> /dev/null; then
    HERDR_VER=$(herdr --version 2>/dev/null || echo "terpasang")
    echo -e "${GREEN}[✓] Herdr terdeteksi: ${HERDR_VER}${NC}"
else
    echo -e "${YELLOW}[!] Herdr belum terpasang di komputer ini.${NC}"
    if [[ "$OSTYPE" == "darwin"* ]] && command -v brew &> /dev/null; then
        echo -e "${CYAN}    → Untuk memasang Herdr di macOS, jalankan: brew install herdr${NC}"
    else
        echo -e "${CYAN}    → Untuk memasang Herdr di Linux/macOS, jalankan: curl -fsSL https://herdr.dev/install.sh | bash${NC}"
    fi
fi

# 3. Konfigurasi Otomatis Herdr (~/.config/herdr/config.toml)
HERDR_CONFIG_DIR="${HOME}/.config/herdr"
HERDR_CONFIG_FILE="${HERDR_CONFIG_DIR}/config.toml"
if [ ! -f "${HERDR_CONFIG_FILE}" ]; then
    echo -e "[*] Menyiapkan konfigurasi default Herdr..."
    mkdir -p "${HERDR_CONFIG_DIR}"
    cat << 'CFG_EOF' > "${HERDR_CONFIG_FILE}"
onboarding = false
CFG_EOF
    echo -e "${GREEN}[✓] Konfigurasi Herdr dibuat: ${HERDR_CONFIG_FILE} (onboarding dinonaktifkan).${NC}"
else
    echo -e "${GREEN}[✓] Konfigurasi Herdr sudah ada: ${HERDR_CONFIG_FILE}${NC}"
fi

INSTALL_DIR="${HOME}/.gemini/team-orch"
LOCAL_BIN="${HOME}/.local/bin"
SKILL_DIR="${HOME}/.gemini/config/skills/team-orchestrator"
GLOBAL_RULES="${HOME}/.gemini/GEMINI.md"

echo -e "\n[*] Menyiapkan direktori framework..."
mkdir -p "${INSTALL_DIR}/config" "${INSTALL_DIR}/roles" "${INSTALL_DIR}/templates" "${INSTALL_DIR}/docs" "${INSTALL_DIR}/scripts" "${INSTALL_DIR}/knowledge" "${INSTALL_DIR}/domains" "${INSTALL_DIR}/skills" "${INSTALL_DIR}/workflows"
mkdir -p "${LOCAL_BIN}"
mkdir -p "${SKILL_DIR}"

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_DIR="$(cd "${SCRIPT_DIR}/.." && pwd)"

echo -e "[*] Menyinkronkan Base Domain (config, roles, workflows, templates, docs, knowledge, skills, rules)..."
# Upgrade-safe: file yang dikustomisasi pengguna TIDAK ditimpa (versi upstream baru ditaruh di
# ${INSTALL_DIR}/upgrade-pending/<ts>/), file yang belum diubah diperbarui dengan backup.
# Pratinjau tanpa mengubah apa pun: TEAM_ORCH_ASSETS_DRY_RUN=1 ./installer/install.sh
# Paksa timpa (tetap dibackup): TEAM_ORCH_ASSETS_FORCE=1 ./installer/install.sh
TEAM_ORCH_VERSION="$(sed -n 's/^VERSION = "\(.*\)"/\1/p' "${REPO_DIR}/cmd/team-orch" 2>/dev/null | head -1)"
ASSET_MAPS=()
for d in config roles workflows templates docs knowledge skills rules; do
    [ -d "${REPO_DIR}/.agents/${d}" ] && ASSET_MAPS+=(--map ".agents/${d}=${INSTALL_DIR}/${d}")
done
# Skill framework yang sudah tersalin ke Antigravity (~/.gemini/config/skills) ikut diperbarui dengan aturan yang sama.
ANTIGRAVITY_SKILLS="$(dirname "${SKILL_DIR}")"
for sk in "${REPO_DIR}/.agents/skills/"*/; do
    name="$(basename "${sk}")"
    if [ "${name}" = "team-orchestrator" ] || [ -d "${ANTIGRAVITY_SKILLS}/${name}" ]; then
        ASSET_MAPS+=(--map ".agents/skills/${name}=${ANTIGRAVITY_SKILLS}/${name}")
    fi
done
ASSET_FLAGS=()
[ "${TEAM_ORCH_ASSETS_DRY_RUN:-0}" = "1" ] && ASSET_FLAGS+=(--dry-run)
python3 "${REPO_DIR}/installer/sync_assets.py" --repo "${REPO_DIR}" --install-dir "${INSTALL_DIR}" \
    --version "v${TEAM_ORCH_VERSION:-unknown}" "${ASSET_FLAGS[@]}" "${ASSET_MAPS[@]}"
if [ "${TEAM_ORCH_ASSETS_DRY_RUN:-0}" = "1" ]; then
    echo -e "${YELLOW}[DRY-RUN] Pratinjau selesai; tidak ada file yang diubah.${NC}"
    exit 0
fi

# Inisialisasi default active domain ke 'base' bila belum ada
if [ ! -f "${INSTALL_DIR}/active-domain.yaml" ]; then
    cat << 'DOM_EOF' > "${INSTALL_DIR}/active-domain.yaml"
active_domain: base
DOM_EOF
fi

echo -e "[*] Memasang CLI tools ke ${LOCAL_BIN}..."
if [ -f "${REPO_DIR}/cmd/comm_io.py" ]; then
    cp "${REPO_DIR}/cmd/comm_io.py" "${INSTALL_DIR}/comm_io.py"
fi

if [ -f "${REPO_DIR}/cmd/team-orch" ]; then
    cp "${REPO_DIR}/cmd/team-orch" "${INSTALL_DIR}/team-orch"
    chmod +x "${INSTALL_DIR}/team-orch"
    ln -sf "${INSTALL_DIR}/team-orch" "${LOCAL_BIN}/team-orch"
fi

if [ -f "${REPO_DIR}/cmd/herdr-orch" ]; then
    cp "${REPO_DIR}/cmd/herdr-orch" "${INSTALL_DIR}/herdr-orch"
    chmod +x "${INSTALL_DIR}/herdr-orch"
    ln -sf "${INSTALL_DIR}/herdr-orch" "${LOCAL_BIN}/herdr-orch"
fi

if [ -f "${REPO_DIR}/cmd/agy-auto" ]; then
    cp "${REPO_DIR}/cmd/agy-auto" "${INSTALL_DIR}/agy-auto"
    chmod +x "${INSTALL_DIR}/agy-auto"
    ln -sf "${INSTALL_DIR}/agy-auto" "${LOCAL_BIN}/agy-auto"
fi

if [ -f "${REPO_DIR}/cmd/sync-boilerplates" ]; then
    cp "${REPO_DIR}/cmd/sync-boilerplates" "${INSTALL_DIR}/sync-boilerplates"
    chmod +x "${INSTALL_DIR}/sync-boilerplates"
    ln -sf "${INSTALL_DIR}/sync-boilerplates" "${LOCAL_BIN}/sync-boilerplates"
fi

if [ -f "${REPO_DIR}/installer/uninstall.sh" ]; then
    cp "${REPO_DIR}/installer/uninstall.sh" "${INSTALL_DIR}/uninstall.sh"
    chmod +x "${INSTALL_DIR}/uninstall.sh"
    ln -sf "${INSTALL_DIR}/uninstall.sh" "${LOCAL_BIN}/team-orch-uninstall"
fi

if [ -f "${REPO_DIR}/.agents/skills/ui-evidence-capture/scripts/ui-capture.py" ]; then
    chmod +x "${REPO_DIR}/.agents/skills/ui-evidence-capture/scripts/ui-capture.py"
    ln -sf "${REPO_DIR}/.agents/skills/ui-evidence-capture/scripts/ui-capture.py" "${LOCAL_BIN}/ui-capture"
fi

# Clean up legacy scripts if present
rm -f "${INSTALL_DIR}/herdr-orchestrator.py"
rm -f "${LOCAL_BIN}/herdr-orchestrator.py"


# ---------------------------------------------------------------------------
# Lapisan Runtime-Agnostic (v1.3.0): rules inti, adapter, universal guard
# ---------------------------------------------------------------------------
echo -e "[*] Memasang aturan inti vendor-neutral, adapter runtime & universal guard..."
mkdir -p "${INSTALL_DIR}/rules/adapters" "${INSTALL_DIR}/hooks"
# rules/ sudah disinkronkan di atas (upgrade-safe). Hooks & CLI adalah milik framework: selalu diperbarui.
if [ -d "${REPO_DIR}/.agents/hooks" ]; then
    cp "${REPO_DIR}/.agents/hooks/"*.py "${INSTALL_DIR}/hooks/"
    chmod +x "${INSTALL_DIR}/hooks/"*.py
fi
if [ -f "${REPO_DIR}/cmd/agent_adapters.py" ]; then
    cp "${REPO_DIR}/cmd/agent_adapters.py" "${INSTALL_DIR}/agent_adapters.py"
fi

# Sinkronkan rules/skills/subagents/hooks ke setiap runtime agen yang terdeteksi
# (Antigravity, Claude Code, Codex, Gemini CLI, Cursor, ...). Lewati dengan TEAM_ORCH_SKIP_AGENT_SYNC=1.
if [ "${TEAM_ORCH_SKIP_AGENT_SYNC:-0}" != "1" ] && [ -x "${INSTALL_DIR}/team-orch" ]; then
    echo -e "[*] Menyinkronkan standar team-orch ke runtime agen yang terdeteksi..."
    "${INSTALL_DIR}/team-orch" agents sync --tool detected --scope global || \
        echo -e "${YELLOW}[!] Sinkronisasi runtime gagal; jalankan manual: team-orch agents sync${NC}"
elif [ -f "${REPO_DIR}/GEMINI.md" ]; then
    # Fallback legacy: hanya aturan Antigravity
    cp "${REPO_DIR}/GEMINI.md" "${GLOBAL_RULES}"
fi

chmod +x "${LOCAL_BIN}/team-orch" "${LOCAL_BIN}/herdr-orch" 2>/dev/null || true

echo -e "\n${GREEN}================================================================${NC}"
echo -e "${GREEN}  🎉 Instalasi Selesai! Framework Multi-Agen 2-Domain Siap.     ${NC}"
echo -e "${GREEN}================================================================${NC}"
echo -e "${BLUE}[*] Arsitektur Domain:${NC}"
echo -e "    • Active Domain Default : ${CYAN}base${NC} (Day-1 Zero Institutional Knowledge)"
echo -e "    • Domain Pack Store     : ${INSTALL_DIR}/domains/ (dan .agents/domains/ per repo)"
echo -e "    • Kelola / Switch Domain: ${YELLOW}team-orch domain list | use <id> | init <id>${NC}"
echo -e "\n${BLUE}[*] Bundled Skills Bawaan (Siap Pakai):${NC}"
echo -e "    • Governance & Ops  : agent-governance, devsecops-guardian, domain-onboarding, herdr-orchestrator"
echo -e "    • Engineering & QA  : tech-lead-analyst, qa-test-specialist, ui-evidence-capture, office-document-suite"
echo -e "    • ECC Suite Bundle  : ecc, ecc-guide, ecc-recipes (verification, TDD, context budget)"
echo -e "    • Meta & Discovery  : .agents/meta-studio/ (upgrade & cetak biru agen/skill baru)"
echo -e "\n${BLUE}[*] Runtime Agen (v1.3.0 Runtime-Agnostic):${NC}"
echo -e "    • Lihat runtime        : ${YELLOW}team-orch agents list${NC}"
echo -e "    • Sinkron/cek drift    : ${YELLOW}team-orch agents sync${NC} | ${YELLOW}team-orch agents doctor${NC}"
echo -e "    • Worker non-agy       : ${YELLOW}team-orch init <id> --agent claude|codex|gemini|cursor${NC}"
echo -e "\nPerintah untuk mencoba: ${YELLOW}team-orch status${NC} atau ${YELLOW}team-orch domain current${NC}"
echo -e "Untuk menghapus kapan saja: ${CYAN}team-orch-uninstall${NC} (atau ./installer/uninstall.sh)"
