#!/bin/bash
# =============================================================================
# RetroDB - pin the Standalone bundle to the desktop menu (Linux)
# =============================================================================
# packaging/RetroDB.desktop ships with __EXEC__/__ICON__ placeholders because
# the extraction path is only known on the user's machine.  This substitutes
# them against wherever the bundle was actually unpacked and installs the
# result.  The source-install equivalent is scripts/install_launcher.py, which
# needs Python and so cannot run inside the bundle.
# =============================================================================
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
TEMPLATE="$SCRIPT_DIR/packaging/RetroDB.desktop"
BINARY="$SCRIPT_DIR/retrodb"
ICON="$SCRIPT_DIR/packaging/icons/retrodb-256.png"
DEST_DIR="${XDG_DATA_HOME:-$HOME/.local/share}/applications"
DEST="$DEST_DIR/RetroDB.desktop"

for required in "$TEMPLATE" "$BINARY" "$ICON"; do
    if [[ ! -e "$required" ]]; then
        echo "ERROR: $required is missing — run this from inside the extracted bundle." >&2
        exit 1
    fi
done

# One Exec argument, written as scripts/install_launcher.py writes it (Desktop
# Entry spec, "The Exec key"): % doubled; a path holding a space or another
# reserved character is quoted, with \ " ` $ backslash-escaped inside the
# quotes and every backslash then doubled by the key file's own escaping.
EXEC_RESERVED=$' \t\n"\'\\><~|&;$*?#()`'
exec_arg() {
    local s=$1 out='' c i quote=''
    for ((i = 0; i < ${#s}; i++)); do
        c=${s:i:1}
        [[ $EXEC_RESERVED == *"$c"* ]] && quote=1
        # shellcheck disable=SC1003  # '\\' is meant: backslashes, not a quote
        case $c in
            %) out+='%%' ;;
            \\) out+='\\\\' ;;
            '"' | '`' | '$') out+='\\'"$c" ;;
            *) out+=$c ;;
        esac
    done
    if [[ $quote ]]; then printf '"%s"' "$out"; else printf '%s' "$out"; fi
}

mkdir -p "$DEST_DIR"
# awk's index/substr, not sed: a path holding & | or \ is copied as it is.
EXEC_VALUE=$(exec_arg "$BINARY") ICON_VALUE=$ICON awk '
    function put(line, key, val,   i) {
        i = index(line, key)
        return i ? substr(line, 1, i - 1) val substr(line, i + length(key)) : line
    }
    { print put(put($0, "__EXEC__", ENVIRON["EXEC_VALUE"]), "__ICON__", ENVIRON["ICON_VALUE"]) }
' "$TEMPLATE" > "$DEST"
chmod 644 "$DEST"

if command -v update-desktop-database >/dev/null 2>&1; then
    update-desktop-database "$DEST_DIR" >/dev/null 2>&1 || true
fi

echo "Installed $DEST"
echo "  Exec=$BINARY"
echo "  Icon=$ICON"
