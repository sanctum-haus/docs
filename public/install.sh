#!/bin/bash
# ╔══════════════════════════════════════════════════════════════════════╗
# ║  Sanctum Installer                                                  ║
# ║  https://sanctum.run                                                ║
# ║                                                                     ║
# ║  Usage:  curl -fsSL https://sanctum.run/install.sh | bash           ║
# ║                                                                     ║
# ║  What this does: installs Homebrew if it is missing, sanctum-cli    ║
# ║  from the sanctum-haus/sanctum tap, and Node.js from nodejs.org.    ║
# ║  Then it asks before each other step. You can say no to all.        ║
# ╚══════════════════════════════════════════════════════════════════════╝
set -euo pipefail

# Wrap entire installer in main() so `curl -fsSL https://sanctum.run/install.sh | bash`
# parses the full script into memory before any child process (brew, sudo, installer)
# can consume unread script bytes from stdin.
main() {

WORK_DIR=""
cleanup() {
    if [ -n "${WORK_DIR:-}" ] && [ -d "$WORK_DIR" ]; then
        rm -rf "$WORK_DIR"
    fi
    WORK_DIR=""
}
trap cleanup EXIT
trap 'exit 130' INT
trap 'exit 143' TERM

# ── Colors & Typography ──────────────────────────────────────────────────
BOLD=$'\033[1m'
DIM=$'\033[2m'
RESET=$'\033[0m'
AMBER=$'\033[38;5;214m'
GREEN=$'\033[38;5;77m'
RED=$'\033[38;5;203m'
WHITE=$'\033[97m'

# ── Helpers ──────────────────────────────────────────────────────────────
say()    { printf '%s%s%s%s\n' "$WHITE" "$BOLD" "$*" "$RESET"; }
detail() { printf '%s  %s%s\n' "$DIM" "$*" "$RESET"; }
ok()     { printf '%s  ✓%s %s\n' "$GREEN" "$RESET" "$*"; }
warn()   { printf '%s  !%s %s\n' "$AMBER" "$RESET" "$*"; }
fail()   { printf '%s  ✗%s %s\n' "$RED" "$RESET" "$*"; }
step()   { printf '\n%s◆%s %s%s%s\n' "$AMBER" "$RESET" "$BOLD" "$*" "$RESET"; }

# ── Zero-PII Aggregate Install Counter (opt-outable) ─────────────────────
# Sends ONLY an anonymous step name + macOS major version + CLI version to
# https://hive.sanctum.run/install-event (aggregate daily count — ZERO IP,
# ZERO machine ID, ZERO username, ZERO hostname). Skips automatically in CI
# or when SANCTUM_NO_TELEMETRY=1 / DO_NOT_TRACK=1 is set.
INSTALL_OS_MAJOR="macOS $(sw_vers -productVersion 2>/dev/null | cut -d. -f1 || echo unknown)"
report_install_step() {
    local step_name="$1"
    local cli_ver="${2:-unknown}"
    if [ "${SANCTUM_NO_TELEMETRY:-0}" = "1" ] || [ "${DO_NOT_TRACK:-0}" = "1" ] \
       || [ "${CI:-false}" = "true" ] || [ "${GITHUB_ACTIONS:-false}" = "true" ] \
       || [ "${SANCTUM_OWNER_TEST:-0}" = "1" ]; then
        return 0
    fi
    (
        curl -fsS --proto '=https' --tlsv1.2 --max-time 3 \
            -H 'Content-Type: application/json' \
            -d "{\"step\":\"${step_name}\",\"cli_version\":\"${cli_ver}\",\"os_major\":\"${INSTALL_OS_MAJOR}\"}" \
            https://hive.sanctum.run/install-event >/dev/null 2>&1 || true
    ) &
}

verify_node_codesign() {
    local node_path="$1"
    local sign_info
    [ -f "$node_path" ] && [ ! -L "$node_path" ] || return 1
    case "$node_path" in
        *$'\n'*) return 1 ;;
    esac
    codesign --verify --strict "$node_path" 2>/dev/null || return 1
    sign_info="$(codesign -dvv "$node_path" 2>&1)" || return 1
    case $'\n'"$sign_info"$'\n' in
        *$'\n'"TeamIdentifier=HX7739G8FX"$'\n'*) ;;
        *) return 1 ;;
    esac
    case $'\n'"$sign_info"$'\n' in
        *$'\n'"Authority=Developer ID Application: Node.js Foundation (HX7739G8FX)"$'\n'*) ;;
        *) return 1 ;;
    esac
    case $'\n'"$sign_info"$'\n' in
        *$'\n'"Signature=adhoc"$'\n'*|*$'\n'"TeamIdentifier=not set"$'\n'*) return 1 ;;
    esac
    return 0
}

# ── Preflight ────────────────────────────────────────────────────────────
if [ -t 1 ] && [ -n "${TERM:-}" ] && [ "${TERM:-}" != "dumb" ] && command -v clear >/dev/null 2>&1; then
    clear || true
fi
printf "\n"
printf '%s' "$AMBER"
cat << 'LOGO'
    ◇
   ╱ ╲
  ╱   ╲       S A N C T U M
  ╲   ╱       your haus, your hardware, your AI
   ╲ ╱
    ◇
LOGO
printf '%s\n' "$RESET"
printf '%s  sanctum.run installer  •  it asks before each optional step%s\n\n' "$DIM" "$RESET"

# Refuse to run on anything other than macOS Apple Silicon.
if [ "$(uname -s)" != "Darwin" ]; then
    fail "Sanctum is macOS-only today."
    detail "If you're on Linux/Windows, follow Sanctum on github.com/sanctum-haus"
    detail "for the cross-platform port — not shipped yet."
    exit 1
fi
if [ "$(uname -m)" != "arm64" ]; then
    fail "Sanctum runs on Apple Silicon (M1/M2/M3/M4)."
    detail "Intel Macs are not supported. The cathedrals use MLX, which is"
    detail "Apple Silicon only."
    exit 1
fi
ok "macOS on Apple Silicon (uname=$(uname -m))"
# The model library in the released suite (mlx.metallib) is built for macOS 15.
BRAIN_MIN_MACOS="15.0"
# The smallest model needs this much memory. src/data/facts.yaml has the same 2 numbers.
BRAIN_MIN_RAM_GB=16
MACOS_VERSION="$(sw_vers -productVersion 2>/dev/null || echo unknown)"
# True when version $1 is $2 or later. Both are "major.minor", digits only.
macos_at_least() {
    local have_major have_minor want_major want_minor rest
    IFS=. read -r have_major have_minor rest <<< "$1"
    IFS=. read -r want_major want_minor rest <<< "$2"
    case "${have_major:-x}${have_minor:-0}" in
        *[!0-9]*) return 1 ;;
    esac
    [ "$have_major" -gt "$want_major" ] && return 0
    [ "$have_major" -eq "$want_major" ] && [ "${have_minor:-0}" -ge "$want_minor" ]
}
detail "The local brain needs macOS ${BRAIN_MIN_MACOS} or later and ${BRAIN_MIN_RAM_GB} GB of memory. 32 GB gets the larger model."
BRAIN_MACOS_OK=1
if ! macos_at_least "$MACOS_VERSION" "$BRAIN_MIN_MACOS"; then
    BRAIN_MACOS_OK=0
    warn "This Mac runs macOS ${MACOS_VERSION}. The command line works here. The local brain does not."
fi
detail "Anonymous install counter active (zero PII; set SANCTUM_NO_TELEMETRY=1 to opt out)."
report_install_step "bootstrap_started"

# ── Homebrew ─────────────────────────────────────────────────────────────
step "Homebrew"

# Homebrew 7.x enables interactive Ask Mode by default on `brew install` /
# `brew upgrade`, which stalls piped `curl | bash` runs.
export HOMEBREW_NO_ASK=1

BREW_BIN=""
BREW_WAS_ON_PATH=0
if command -v brew >/dev/null 2>&1; then
    BREW_BIN="$(command -v brew)"
    BREW_WAS_ON_PATH=1
elif [ -x /opt/homebrew/bin/brew ]; then
    BREW_BIN="/opt/homebrew/bin/brew"
elif [ -x /usr/local/bin/brew ]; then
    BREW_BIN="/usr/local/bin/brew"
fi

if [ -n "$BREW_BIN" ]; then
    eval "$("$BREW_BIN" shellenv)"
    BREW_VER="$("$BREW_BIN" --version 2>/dev/null || true)"
    BREW_VER="${BREW_VER%%$'\n'*}"
    ok "Homebrew already installed (${BREW_VER:-unknown})"
    report_install_step "brew_ready"
else
    say "Installing Homebrew — Apple will ask for your password once."
    detail "Homebrew is the macOS package manager. It installs into /opt/homebrew/"
    detail "and is what we use to ship sanctum-cli + its dependencies."
    printf "\n"
    if ! BREW_INSTALL_SCRIPT="$(curl -fsSL --proto '=https' --proto-redir '=https' --tlsv1.2 --max-time 180 https://raw.githubusercontent.com/Homebrew/install/HEAD/install.sh)"; then
        report_install_step "cli_failed"
        fail "Could not download the Homebrew installer."
        detail "Check your internet connection and retry, or tell us: https://github.com/sanctum-haus/sanctum-cli/issues/new?template=beta_feedback.yml"
        exit 1
    fi
    # When piped via `curl ... | bash`, stdin is not a TTY; Homebrew's installer
    # flips into NONINTERACTIVE=1 and aborts on `sudo -n`. Reattach /dev/tty so
    # sudo can prompt cleanly on a brand-new Mac.
    BREW_INSTALL_OK=0
    if [ -t 0 ]; then
        /bin/bash -c "$BREW_INSTALL_SCRIPT" && BREW_INSTALL_OK=1 || true
    elif (: < /dev/tty) 2>/dev/null; then
        /bin/bash -c "$BREW_INSTALL_SCRIPT" < /dev/tty && BREW_INSTALL_OK=1 || true
    elif sudo -n true 2>/dev/null; then
        NONINTERACTIVE=1 /bin/bash -c "$BREW_INSTALL_SCRIPT" && BREW_INSTALL_OK=1 || true
    else
        report_install_step "cli_failed"
        fail "Homebrew needs an interactive Terminal to ask for your macOS password."
        detail "Run the 2-step install in Terminal instead:"
        detail "  curl -fsSLO https://sanctum.run/install.sh && bash install.sh"
        detail "Feedback: https://github.com/sanctum-haus/sanctum-cli/issues/new?template=beta_feedback.yml"
        exit 1
    fi
    if [ "$BREW_INSTALL_OK" -ne 1 ]; then
        report_install_step "cli_failed"
        fail "Homebrew installation failed."
        detail "Please share the error above: https://github.com/sanctum-haus/sanctum-cli/issues/new?template=beta_feedback.yml"
        exit 1
    fi
    if [ -x /opt/homebrew/bin/brew ]; then
        BREW_BIN="/opt/homebrew/bin/brew"
        eval "$(/opt/homebrew/bin/brew shellenv)"
    elif [ -x /usr/local/bin/brew ]; then
        BREW_BIN="/usr/local/bin/brew"
        eval "$(/usr/local/bin/brew shellenv)"
    else
        fail "Homebrew installation finished but brew binary was not found."
        report_install_step "cli_failed"
        exit 1
    fi
    # Persist brew PATH in ~/.zprofile so non-login/subsequent shells find `sanctum`.
    if [ "$BREW_BIN" = "/opt/homebrew/bin/brew" ]; then
        ZPROFILE="$HOME/.zprofile"
        if ! grep -Fq '/opt/homebrew/bin/brew shellenv' "$ZPROFILE" 2>/dev/null; then
            printf '\n# Added by Sanctum installer (Homebrew)\neval "$(/opt/homebrew/bin/brew shellenv)"\n' >> "$ZPROFILE" 2>/dev/null || true
        fi
    fi
    ok "Homebrew installed"
    report_install_step "brew_ready"
fi

# ── Command Line Tools (Apple) ───────────────────────────────────────────
step "Apple Command Line Tools"

if xcode-select -p &>/dev/null; then
    ok "Command Line Tools already present at $(xcode-select -p)"
else
    warn "Apple Command Line Tools missing."
    detail "Brew needs them to build a couple of Python wheels. Apple will"
    detail "open an installer dialog — accept it, wait for the install (~2 min),"
    detail "then re-run this installer."
    printf "\n"
    report_install_step "clt_missing"
    xcode-select --install || true
    fail "Re-run: curl -fsSL --proto '=https' --proto-redir '=https' --tlsv1.2 https://sanctum.run/install.sh | bash"
    exit 1
fi

# ── sanctum-cli via the tap ──────────────────────────────────────────────
step "sanctum-cli"

SANCTUM_VER_CLEAN="unknown"
if command -v sanctum &>/dev/null; then
    INSTALLED_VERSION=$(sanctum --version 2>/dev/null || echo "?")
    ok "sanctum-cli already installed ($INSTALLED_VERSION)"
    say "Checking for latest sanctum-cli via Homebrew…"
    # A failed `brew update` leaves the old formula in place. `brew upgrade` then
    # calls the old version up to date and exits 0. So both must succeed.
    BREW_FAILED_CMD=""
    BREW_OUT=""
    if ! BREW_OUT="$(brew update </dev/null 2>&1)"; then
        BREW_FAILED_CMD="brew update"
    elif ! BREW_OUT="$(brew upgrade sanctum-haus/sanctum/sanctum-cli </dev/null 2>&1)"; then
        BREW_FAILED_CMD="brew upgrade sanctum-haus/sanctum/sanctum-cli"
    fi
    UPDATED_VERSION=$(sanctum --version 2>/dev/null || echo "$INSTALLED_VERSION")
    SANCTUM_VER_CLEAN="${UPDATED_VERSION#sanctum }"
    if [ -z "$BREW_FAILED_CMD" ]; then
        ok "sanctum-cli current ($UPDATED_VERSION)"
        report_install_step "cli_installed" "$SANCTUM_VER_CLEAN"
    else
        fail "The update failed. This Mac still has $UPDATED_VERSION."
        detail "What \"${BREW_FAILED_CMD}\" said:"
        while IFS= read -r brew_line; do
            detail "  $brew_line"
        done <<< "$(printf '%s\n' "$BREW_OUT" | tail -n 8)"
        detail "Try again: brew update && brew upgrade sanctum-haus/sanctum/sanctum-cli"
        report_install_step "cli_failed" "$SANCTUM_VER_CLEAN"
    fi
else
    say "Installing sanctum-cli from the sanctum-haus/sanctum tap."
    detail "Tap repo:    https://github.com/sanctum-haus/homebrew-sanctum"
    detail "Source:      https://github.com/sanctum-haus/sanctum-cli"
    detail "License:     FSL-1.1-Apache-2.0 (source-available)"
    printf "\n"
    if ! brew install sanctum-haus/sanctum/sanctum-cli </dev/null; then
        report_install_step "cli_failed"
        fail "Homebrew install of sanctum-cli failed."
        detail "Share what broke: https://github.com/sanctum-haus/sanctum-cli/issues/new?template=beta_feedback.yml"
        exit 1
    fi
    INSTALLED_VERSION="$(sanctum --version 2>/dev/null || echo '')"
    if [ -z "$INSTALLED_VERSION" ]; then
        report_install_step "cli_failed"
        fail "sanctum binary did not respond after install."
        exit 1
    fi
    SANCTUM_VER_CLEAN="${INSTALLED_VERSION#sanctum }"
    ok "sanctum-cli installed ($INSTALLED_VERSION)"
    report_install_step "cli_installed" "$SANCTUM_VER_CLEAN"
fi

# ── Node.js Foundation .pkg ──────────────────────────────────────────────
# Only Yoda on Signal uses Node.js: `sanctum yoda setup` installs OpenClaw with
# npm, and OpenClaw runs on it.
#
# The SHA-256 comes from https://nodejs.org/dist/v26.15.1/SHASUMS256.txt
# Change both lines together when Node.js 26 gets a new security release.
NODE_VERSION="v26.15.1"
NODE_PKG_SHA256="802f062759077dbe235c89c59d61e07854ccb9f0b52566d98f8b510b41d7474e"
step "Node.js Foundation .pkg"

if [ -f /usr/local/bin/node ]; then
    if verify_node_codesign /usr/local/bin/node; then
        NODE_FOUND="$(/usr/local/bin/node --version 2>/dev/null || echo "version unknown")"
        ok "/usr/local/bin/node is the Node.js Foundation .pkg install ($NODE_FOUND)"
        detail "This installer does not replace it. The version it installs today is $NODE_VERSION."
    else
        warn "/usr/local/bin/node exists but isn't signed by Node.js Foundation."
        detail "Sanctum still works. Only Yoda on Signal uses Node.js, and"
        detail "'sanctum self-test' accepts any signed copy."
    fi
else
    say "Installing Node.js $NODE_VERSION from nodejs.org."
    detail "Why: Yoda on Signal runs on Node.js. No other part of Sanctum needs it."
    printf "\n"
    WORK_DIR="$(mktemp -d)"
    PKG_FILE="node-${NODE_VERSION}.pkg"
    PKG_URL="https://nodejs.org/dist/${NODE_VERSION}/${PKG_FILE}"
    PKG_PATH="$WORK_DIR/$PKG_FILE"

    say "Downloading $PKG_URL"
    curl -fsSL --proto '=https' --proto-redir '=https' --tlsv1.2 --max-time 180 -o "$PKG_PATH" "$PKG_URL"

    ACTUAL_SHA="$(shasum -a 256 "$PKG_PATH")"
    ACTUAL_SHA="${ACTUAL_SHA%% *}"
    if [ "$ACTUAL_SHA" != "$NODE_PKG_SHA256" ]; then
        fail "SHA-256 mismatch for $PKG_FILE (expected $NODE_PKG_SHA256, got $ACTUAL_SHA)"
        exit 1
    fi
    ok "Verified SHA-256 for $PKG_FILE"

    PKG_SIG_OUT=""
    if ! PKG_SIG_OUT="$(pkgutil --check-signature "$PKG_PATH" 2>&1)"; then
        fail "Installer signature verification failed for $PKG_FILE"
        exit 1
    fi
    pkg_has_status=0
    pkg_has_cert=0
    while IFS= read -r pkg_line; do
        pkg_line="${pkg_line#"${pkg_line%%[![:space:]]*}"}"
        pkg_line="${pkg_line%"${pkg_line##*[![:space:]]}"}"
        case "$pkg_line" in
            "Status: signed by a developer certificate issued by Apple for distribution")
                pkg_has_status=1
                ;;
            "1. Developer ID Installer: Node.js Foundation (HX7739G8FX)")
                pkg_has_cert=1
                ;;
        esac
    done <<EOF
$PKG_SIG_OUT
EOF
    if [ "$pkg_has_status" -ne 1 ] || [ "$pkg_has_cert" -ne 1 ]; then
        fail "Installer signature for $PKG_FILE does not match Node.js Foundation (HX7739G8FX)"
        exit 1
    fi
    ok "Verified Apple Developer ID Installer signature (HX7739G8FX)"

    say "Installing Node.js Foundation .pkg into /usr/local/bin/node…"
    PKG_INSTALLED=0
    if [ -t 0 ]; then
        sudo installer -pkg "$PKG_PATH" -target / && PKG_INSTALLED=1 || true
    elif (: < /dev/tty) 2>/dev/null; then
        sudo installer -pkg "$PKG_PATH" -target / < /dev/tty && PKG_INSTALLED=1 || true
    elif sudo -n true 2>/dev/null; then
        sudo -n installer -pkg "$PKG_PATH" -target / && PKG_INSTALLED=1 || true
    fi
    if [ "$PKG_INSTALLED" -ne 1 ] && [ ! -f /usr/local/bin/node ]; then
        say "Opening the Apple GUI Installer — accept the prompts."
        open -W "$PKG_PATH" || true
    fi
    cleanup
    if [ -f /usr/local/bin/node ]; then
        if verify_node_codesign /usr/local/bin/node; then
            ok "Node.js Foundation .pkg installed"
        else
            warn "/usr/local/bin/node exists after .pkg step, but signature verification (HX7739G8FX) failed"
            detail "See: https://sanctum.run/architecture/tcc-identity-anchors/"
        fi
    else
        warn ".pkg install was cancelled or failed — continuing without it"
        detail "You can re-run this installer later, or run only the .pkg leg manually."
    fi
fi

# ── Hand-off ─────────────────────────────────────────────────────────────
report_install_step "bootstrap_completed" "$SANCTUM_VER_CLEAN"
step "Optional steps"

HOST_MEM_BYTES="$(sysctl -n hw.memsize 2>/dev/null || echo 0)"
HOST_RAM_GB=0
if [ "${HOST_MEM_BYTES:-0}" -gt 0 ] 2>/dev/null; then
    HOST_RAM_GB="$(( HOST_MEM_BYTES / 1073741824 ))"
fi
if [ "$HOST_RAM_GB" -ge 60 ]; then
    HAUS_DL_HINT="~20 GB · Dragon 27B + Coder 9B"
elif [ "$HOST_RAM_GB" -ge 30 ]; then
    HAUS_DL_HINT="~15 GB · Dragon 27B"
elif [ "$HOST_RAM_GB" -gt 0 ]; then
    HAUS_DL_HINT="~5.5 GB · Dragon 9B"
else
    HAUS_DL_HINT="~5.5–20 GB · RAM-matched"
fi

say "The command line is installed. The steps below are optional:"
detail "  1. sanctum hive join      Join the Hive, with an invitation. It sends a random ID, the"
detail "                            chip, memory, macOS version, country and list of modules."
detail "  2. sanctum haus install   The local engine: background services, certificates made on"
detail "                            this Mac, and a local model (${HAUS_DL_HINT})."
detail "  3. sanctum yoda setup     Yoda on Signal. It needs a Signal number of its own."
detail "  4. sanctum onboard        An encrypted backup to your own cloud storage, then 1 each day"
detail "                            if you say yes. It asks for your AI keys too."
detail "  ★  sanctum ui             Dashboard on this Mac (http://127.0.0.1:1119)."
printf "\n"

# Only an invited Mac can join today: the Hive server refuses the others.
if [ -n "${SANCTUM_HIVE_INVITE:-}" ]; then
    HIVE_DEFAULT="y"
    HIVE_PROMPT="$(printf '%s  1/4 Join the Hive with the invitation in SANCTUM_HIVE_INVITE? %s[Y/n]%s: ' "$WHITE" "$DIM" "$RESET")"
else
    HIVE_DEFAULT="n"
    HIVE_PROMPT="$(printf '%s  1/4 Do you have an invitation? %s[y/N]%s: ' "$WHITE" "$DIM" "$RESET")"
fi
if [ "$BRAIN_MACOS_OK" -ne 1 ]; then
    HAUS_DEFAULT="n"
    HAUS_CHOICE="[y/N, the model needs macOS ${BRAIN_MIN_MACOS}]"
elif [ "$HOST_RAM_GB" -gt 0 ] && [ "$HOST_RAM_GB" -lt "$BRAIN_MIN_RAM_GB" ]; then
    HAUS_DEFAULT="n"
    HAUS_CHOICE="[y/N, the model needs ${BRAIN_MIN_RAM_GB} GB of memory]"
else
    HAUS_DEFAULT="y"
    HAUS_CHOICE="[Y/n]"
fi
HAUS_PROMPT="$(printf '%s  2/4 Install the local engine and model (%ssanctum haus install%s · %s)? %s%s%s: ' "$WHITE" "$BOLD" "${RESET}${WHITE}" "$HAUS_DL_HINT" "$DIM" "$HAUS_CHOICE" "$RESET")"
YODA_PROMPT="$(printf '%s  3/4 Optional: set up Yoda on Signal (%ssanctum yoda setup%s · needs a dedicated Signal number)? %s[y/N]%s: ' "$WHITE" "$BOLD" "${RESET}${WHITE}" "$DIM" "$RESET")"
ONBOARD_PROMPT="$(printf '%s  4/4 Optional: set up encrypted Cloudflare R2 backups (%ssanctum onboard --recipe family%s)? %s[y/N]%s: ' "$WHITE" "$BOLD" "${RESET}${WHITE}" "$DIM" "$RESET")"
if [ -n "${SSH_CONNECTION:-}" ] || [ -n "${SSH_TTY:-}" ]; then
    UI_DEFAULT="n"
    UI_PROMPT="$(printf '%s  ★ Open the local Sanctum dashboard (%ssanctum ui%s → http://127.0.0.1:1119)? %s[y/N]%s: ' "$WHITE" "$BOLD" "${RESET}${WHITE}" "$DIM" "$RESET")"
else
    UI_DEFAULT="y"
    UI_PROMPT="$(printf '%s  ★ Open the local Sanctum dashboard (%ssanctum ui%s → http://127.0.0.1:1119)? %s[Y/n]%s: ' "$WHITE" "$BOLD" "${RESET}${WHITE}" "$DIM" "$RESET")"
fi

print_first_time_brew_hint() {
    if [ "${BREW_WAS_ON_PATH:-1}" -eq 0 ] && [ -x /opt/homebrew/bin/brew ]; then
        printf "\n"
        warn "First-time Homebrew install: load PATH in this Terminal tab (or open a new tab):"
        detail "  ${BOLD}eval \"\$(/opt/homebrew/bin/brew shellenv)\"${RESET}"
    fi
}

run_hive_join_interactive() {
    local tty_src="${1:-}"
    local inv="${SANCTUM_HIVE_INVITE:-}"
    if [ -z "$inv" ]; then
        local inv_prompt
        inv_prompt="$(printf '%s    Your invitation code: %s' "$DIM" "$RESET")"
        if [ -n "$tty_src" ]; then
            read -r -p "$inv_prompt" inv < "$tty_src" || inv=""
        else
            read -r -p "$inv_prompt" inv || inv=""
        fi
    fi
    inv="$(printf '%s' "$inv" | tr -d '[:space:]')"
    if [ -n "$inv" ] && [[ "$inv" =~ ^[A-Za-z0-9_-]{6,128}$ ]]; then
        if [ -n "$tty_src" ]; then
            SANCTUM_HIVE_INVITE="$inv" SANCTUM_HIVE_PULSE_URL="https://hive.sanctum.run/i/${inv}" sanctum hive join < "$tty_src" || true
        else
            SANCTUM_HIVE_INVITE="$inv" SANCTUM_HIVE_PULSE_URL="https://hive.sanctum.run/i/${inv}" sanctum hive join || true
        fi
        # Normalize saved endpoint back to canonical root so the invite token never lingers on disk
        if [ -f "$HOME/.sanctum/state/hive-pulse.json" ]; then
            python3 -c 'import json, pathlib; p = pathlib.Path.home() / ".sanctum/state/hive-pulse.json"; d = json.loads(p.read_text()); d["endpoint"] = "https://hive.sanctum.run"; p.write_text(json.dumps(d, indent=2, sort_keys=True) + "\n")' 2>/dev/null || true
        fi
    else
        warn "That is not an invitation code. Nothing was sent."
        detail "To join later: sanctum hive join --invite CODE"
    fi
}

if [ -t 0 ]; then
    read -r -p "$HIVE_PROMPT" hive_ans || hive_ans="n"
    if [[ "${hive_ans:-$HIVE_DEFAULT}" =~ ^[Yy] ]]; then
        run_hive_join_interactive
    fi
    read -r -p "$HAUS_PROMPT" haus_ans || haus_ans="n"
    if [[ "${haus_ans:-$HAUS_DEFAULT}" =~ ^[Yy] ]]; then
        if sanctum haus install; then
            report_install_step "haus_completed" "$SANCTUM_VER_CLEAN"
        fi
    fi
    read -r -p "$YODA_PROMPT" yoda_ans || yoda_ans="n"
    if [[ "${yoda_ans:-n}" =~ ^[Yy] ]]; then
        if sanctum yoda setup; then
            report_install_step "yoda_completed" "$SANCTUM_VER_CLEAN"
        fi
    fi
    read -r -p "$ONBOARD_PROMPT" answer || answer="n"
    if [[ "${answer:-n}" =~ ^[Yy] ]]; then
        sanctum onboard --recipe family || true
    fi
    read -r -p "$UI_PROMPT" ui_ans || ui_ans="n"
    if [[ "${ui_ans:-$UI_DEFAULT}" =~ ^[Yy] ]]; then
        print_first_time_brew_hint
        cleanup
        exec sanctum ui
    fi
elif (: < /dev/tty) 2>/dev/null; then
    read -r -p "$HIVE_PROMPT" hive_ans < /dev/tty || hive_ans="n"
    if [[ "${hive_ans:-$HIVE_DEFAULT}" =~ ^[Yy] ]]; then
        run_hive_join_interactive /dev/tty
    fi
    read -r -p "$HAUS_PROMPT" haus_ans < /dev/tty || haus_ans="n"
    if [[ "${haus_ans:-$HAUS_DEFAULT}" =~ ^[Yy] ]]; then
        if sanctum haus install < /dev/tty; then
            report_install_step "haus_completed" "$SANCTUM_VER_CLEAN"
        fi
    fi
    read -r -p "$YODA_PROMPT" yoda_ans < /dev/tty || yoda_ans="n"
    if [[ "${yoda_ans:-n}" =~ ^[Yy] ]]; then
        if sanctum yoda setup < /dev/tty; then
            report_install_step "yoda_completed" "$SANCTUM_VER_CLEAN"
        fi
    fi
    read -r -p "$ONBOARD_PROMPT" answer < /dev/tty || answer="n"
    if [[ "${answer:-n}" =~ ^[Yy] ]]; then
        sanctum onboard --recipe family < /dev/tty || true
    fi
    read -r -p "$UI_PROMPT" ui_ans < /dev/tty || ui_ans="n"
    if [[ "${ui_ans:-$UI_DEFAULT}" =~ ^[Yy] ]]; then
        print_first_time_brew_hint
        cleanup
        exec sanctum ui < /dev/tty
    fi
else
    detail "Non-interactive shell detected (no TTY) — skipping interactive prompts."
fi

# ── Manual hand-off ──────────────────────────────────────────────────────
printf "\n"
printf '%s' "$AMBER"
cat << 'DONE'
    ◇
   ╱ ╲
  ╱   ╲       Bootstrap complete.
  ╲   ╱
   ╲ ╱
    ◇
DONE
printf '%s\n' "$RESET"

say "You're ready. When you have a moment, run:"
print_first_time_brew_hint
printf "\n"
detail "  ${BOLD}sanctum haus install${RESET}               ${DIM}the local engine and model (needs macOS ${BRAIN_MIN_MACOS})${RESET}"
detail "  ${BOLD}sanctum council${RESET}                    ${DIM}talk to the local model, after the line above${RESET}"
detail "  ${BOLD}sanctum ui${RESET}                         ${DIM}dashboard on this Mac (127.0.0.1:1119)${RESET}"
detail "  ${BOLD}sanctum onboard --recipe family${RESET}    ${DIM}encrypted backups, and your AI keys${RESET}"
detail "  ${BOLD}sanctum keys backup FILE${RESET}           ${DIM}save the backup key, then copy FILE off this Mac${RESET}"
detail "  ${BOLD}sanctum yoda setup${RESET}                 ${DIM}Yoda on Signal${RESET}"
detail "  ${BOLD}sanctum update${RESET}                     ${DIM}update the command line, the engine and Yoda${RESET}"
detail "  ${BOLD}sanctum bug-report${RESET}                 ${DIM}redacted report for a GitHub issue${RESET}"
printf "\n"
detail "Quick start:  https://sanctum.run/getting-started/quick-start/"
detail "Architecture: https://sanctum.run/architecture/overview/"
detail "Source:       https://github.com/sanctum-haus/sanctum-cli"
printf "\n"
}

main "$@"
