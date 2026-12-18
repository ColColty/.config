#!/bin/bash
# Link this Thunderbird theme into the default Thunderbird profile.
#   ./install.sh          link chrome/*.css and copy user.js (then restart Thunderbird)
#   ./install.sh remove   undo
# Profile override: TB_PROFILE=/path/to/profile ./install.sh
set -euo pipefail

DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
if [[ "$(uname)" == "Darwin" ]]; then TB="$HOME/Library/Thunderbird"; else TB="$HOME/.thunderbird"; fi

if [[ -n "${TB_PROFILE:-}" ]]; then
  PROFILE="$TB_PROFILE"
else
  # Default profile of this install: the [Install...] section of profiles.ini
  REL=$(awk -F= '/^\[Install/{f=1;next} /^\[/{f=0} f&&$1=="Default"{print $2; exit}' "$TB/profiles.ini")
  PROFILE="$TB/$REL"
fi
[[ -d "$PROFILE" ]] || { echo "Thunderbird profile not found: $PROFILE"; exit 1; }

if pgrep -x thunderbird >/dev/null; then
  echo "Note: Thunderbird is running; restart it to apply."
fi

if [[ "${1:-}" == "remove" ]]; then
  for f in userChrome.css userContent.css; do
    [[ -L "$PROFILE/chrome/$f" ]] && rm "$PROFILE/chrome/$f"
  done
  rm -f "$PROFILE/user.js"
  echo "Removed from $PROFILE (prefs already applied stay; change them in Settings > Config Editor)."
  exit 0
fi

mkdir -p "$PROFILE/chrome"
BACKUP="$PROFILE/chrome/backup-$(date +%Y%m%d-%H%M%S)"
for f in userChrome.css userContent.css; do
  target="$PROFILE/chrome/$f"
  if [[ -e "$target" && ! -L "$target" ]]; then
    mkdir -p "$BACKUP" && mv "$target" "$BACKUP/"
    echo "  [BACKUP] $f -> $BACKUP/"
  fi
  ln -sfn "$DIR/chrome/$f" "$target"
  echo "  [LINKED] $f"
done
cp "$DIR/user.js" "$PROFILE/user.js"
echo "  [COPIED] user.js"
echo "Installed into $PROFILE. Restart Thunderbird."
