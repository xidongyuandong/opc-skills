#!/usr/bin/env bash
# Installs the t3-fanyi T3 Code plugin straight from GitHub.
#
#   curl -fsSL https://raw.githubusercontent.com/xidongyuandong/opc-skills/main/t3-plugins/t3-fanyi/scripts/install-from-github.sh \
#     | bash -s -- --state-dir "$HOME/.t3/userdata" --allow-live-install
#
# Steps: sparse-clone t3-plugins/t3-fanyi from the repo, build it, copy it into
# <state-dir>/plugins/local.fanyi, then verify the installed copy against the build.
# Needs git 2.25+ and Node 18.3+. No npm packages, no credentials.
set -euo pipefail

REPO_URL="https://github.com/xidongyuandong/opc-skills.git"
REF="main"
SUBDIR="t3-plugins/t3-fanyi"
STATE_DIR="${T3CODE_HOME:-$HOME/.t3}/userdata"
SRC_DIR="${XDG_CACHE_HOME:-$HOME/.cache}/t3-fanyi/opc-skills"
PASS=()
MODE=install

usage() {
  cat <<'EOF'
Usage: install-from-github.sh [options]
  --state-dir DIR        T3 userdata directory (default: ${T3CODE_HOME:-~/.t3}/userdata)
  --ref REF              branch, tag or commit to install (default: main)
  --repo URL             repository (default: https://github.com/xidongyuandong/opc-skills.git)
  --src-dir DIR          where the sparse checkout is kept (default: ~/.cache/t3-fanyi/opc-skills)
  --allow-live-install   allow writing into ~/.t3/userdata (the T3 install in daily use)
  --language TAG         seed the translation language, e.g. zh-Hans, ja, es
  --enable-translation   seed translation as on (it still needs an API key)
  --dry-run              show what would change, change nothing in the state dir
  --check                only verify an existing install against this ref's build
  --uninstall            remove the plugin (add --purge-data to drop its settings and key)
  --purge-data           with --uninstall
EOF
}

while [[ $# -gt 0 ]]; do
  case "$1" in
    --state-dir) STATE_DIR="${2:?--state-dir needs a value}"; shift 2 ;;
    --ref) REF="${2:?--ref needs a value}"; shift 2 ;;
    --repo) REPO_URL="${2:?--repo needs a value}"; shift 2 ;;
    --src-dir) SRC_DIR="${2:?--src-dir needs a value}"; shift 2 ;;
    --language) PASS+=(--language "${2:?--language needs a value}"); shift 2 ;;
    --allow-live-install | --enable-translation | --dry-run | --purge-data) PASS+=("$1"); shift ;;
    --check) MODE=check; shift ;;
    --uninstall) MODE=uninstall; shift ;;
    -h | --help) usage; exit 0 ;;
    *) echo "t3-fanyi: unknown option $1" >&2; usage >&2; exit 2 ;;
  esac
done

die() { echo "t3-fanyi: $*" >&2; exit 1; }

command -v git >/dev/null || die "git is required."
command -v node >/dev/null || die "Node.js 18.3+ is required (node not found)."
node -e 'const [a,b]=process.versions.node.split(".").map(Number); process.exit(a>18||(a===18&&b>=3)?0:1)' \
  || die "Node.js 18.3+ is required (found $(node -v))."

if [[ ! -d "$SRC_DIR/.git" ]]; then
  mkdir -p "$(dirname "$SRC_DIR")"
  git clone --quiet --filter=blob:none --no-checkout --depth 1 --no-single-branch "$REPO_URL" "$SRC_DIR"
  git -C "$SRC_DIR" sparse-checkout set --no-cone "/$SUBDIR/"
fi
git -C "$SRC_DIR" remote set-url origin "$REPO_URL"
git -C "$SRC_DIR" fetch --quiet --depth 1 origin "$REF"
git -C "$SRC_DIR" checkout --quiet --force FETCH_HEAD
COMMIT="$(git -C "$SRC_DIR" rev-parse HEAD)"
PLUGIN_SRC="$SRC_DIR/$SUBDIR"
[[ -f "$PLUGIN_SRC/plugin/plugin.json" ]] || die "$SUBDIR not found at $REF ($COMMIT)."
echo "t3-fanyi: source $REPO_URL @ $REF ($COMMIT)"

node "$PLUGIN_SRC/scripts/build.mjs" >/dev/null
INSTALL=(node "$PLUGIN_SRC/scripts/install.mjs" --state-dir "$STATE_DIR")

case "$MODE" in
  check) "${INSTALL[@]}" --check ;;
  uninstall) "${INSTALL[@]}" --uninstall "${PASS[@]+"${PASS[@]}"}" ;;
  install)
    "${INSTALL[@]}" "${PASS[@]+"${PASS[@]}"}"
    if [[ " ${PASS[*]-} " != *" --dry-run "* ]]; then
      "${INSTALL[@]}" --check
      DATA_DIR="$STATE_DIR/plugin-data/local.fanyi"
      mkdir -p "$DATA_DIR"
      printf '{\n  "repo": "%s",\n  "ref": "%s",\n  "commit": "%s",\n  "installedAt": "%s"\n}\n' \
        "$REPO_URL" "$REF" "$COMMIT" "$(date -u +%Y-%m-%dT%H:%M:%SZ)" > "$DATA_DIR/install.json"
    fi
    ;;
esac
