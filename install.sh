#!/bin/sh
# Installs azahar-xr into ~/.local/bin (no root, nothing else touched):
#
#   curl -fsSL https://raw.githubusercontent.com/SDNick484/azahar-xr/main/install.sh | sh
#
# Run it again to update. AZAHAR_XR_DEST changes the directory, AZAHAR_XR_URL the source.
set -eu

dest="${AZAHAR_XR_DEST:-$HOME/.local/bin}"
url="${AZAHAR_XR_URL:-https://raw.githubusercontent.com/SDNick484/azahar-xr/main/azahar-xr}"

command -v python3 >/dev/null 2>&1 || { echo "azahar-xr needs python3, which was not found" >&2; exit 1; }
command -v curl >/dev/null 2>&1 || { echo "this installer needs curl, which was not found" >&2; exit 1; }

mkdir -p "$dest"
tmp=$(mktemp "$dest/.azahar-xr.XXXXXX")
trap 'rm -f "$tmp"' EXIT

curl -fsSL "$url" -o "$tmp"
# Refuse a truncated or wrong download before it replaces a working copy.
python3 -c 'import ast, sys; ast.parse(open(sys.argv[1], encoding="utf-8").read())' "$tmp" \
    || { echo "the download is not the azahar-xr script; nothing was installed" >&2; exit 1; }
chmod 755 "$tmp"
mv -f "$tmp" "$dest/azahar-xr"
trap - EXIT

echo "installed $dest/azahar-xr"
case ":$PATH:" in
    *":$dest:"*) ;;
    *) echo "note: $dest is not on your PATH; run it as $dest/azahar-xr" ;;
esac
echo "start a game:            azahar-xr \"mario 3d land\""
echo "add it to Steam instead: azahar-xr --steam-shortcut \"mario 3d land\""
