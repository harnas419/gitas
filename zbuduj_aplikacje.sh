#!/bin/zsh
# Buduje Gitas.app i instaluje ją w ~/Applications (widać ją w Spotlight i Launchpadzie)
# oraz kładzie skrót na pulpicie.
#
# Uruchom ponownie, jeśli przeniesiesz folder projektu albo zaktualizujesz Pythona.
#   ./zbuduj_aplikacje.sh
set -euo pipefail

PROJECT_DIR="$(cd "$(dirname "$0")" && pwd)"
cd "$PROJECT_DIR"
export PATH="$HOME/.local/bin:$PATH"

echo "• Przygotowuję środowisko Pythona…"
uv sync -q

VENV_PY_LINK="$PROJECT_DIR/.venv/bin/python"
PY_REAL="$(readlink -f "$VENV_PY_LINK")"
PY_HOME="$(cd "$(dirname "$PY_REAL")/.." && pwd)"
PY_VER="$("$VENV_PY_LINK" -c 'import sys; print(f"{sys.version_info[0]}.{sys.version_info[1]}")')"
VENV_SITE="$PROJECT_DIR/.venv/lib/python$PY_VER/site-packages"

BUILD="$PROJECT_DIR/build"
APP="$BUILD/Gitas.app"
rm -rf "$APP"
mkdir -p "$APP/Contents/MacOS" "$APP/Contents/Resources"

echo "• Kompiluję program startowy…"
clang -O2 -o "$APP/Contents/MacOS/Gitas" macos/launcher.c \
  -I"$PY_HOME/include/python$PY_VER" \
  -L"$PY_HOME/lib" -lpython$PY_VER \
  -Wl,-rpath,"$PY_HOME/lib" \
  -DPROJECT_DIR="\"$PROJECT_DIR\"" \
  -DPY_HOME="\"$PY_HOME\"" \
  -DVENV_SITE="\"$VENV_SITE\"" \
  -DVENV_PY="\"$VENV_PY_LINK\"" \
  -mmacosx-version-min=13.0

cp macos/Info.plist "$APP/Contents/Info.plist"

echo "• Rysuję ikonę…"
ICONSET="$BUILD/Gitas.iconset"
rm -rf "$ICONSET"; mkdir -p "$ICONSET"
uv run python macos/make_icon.py "$BUILD/icon_1024.png"
for s in 16 32 128 256 512; do
  sips -z $s $s "$BUILD/icon_1024.png" --out "$ICONSET/icon_${s}x${s}.png" >/dev/null
  d=$((s * 2))
  sips -z $d $d "$BUILD/icon_1024.png" --out "$ICONSET/icon_${s}x${s}@2x.png" >/dev/null
done
iconutil -c icns "$ICONSET" -o "$APP/Contents/Resources/Gitas.icns"

echo "• Podpisuję lokalnie (bez tego macOS nie zapamięta zgody na mikrofon)…"
codesign --force --deep --sign - "$APP" >/dev/null 2>&1

echo "• Instaluję w ~/Applications…"
mkdir -p "$HOME/Applications"
# stara nazwa (Gitara.app) – usuwamy, żeby nie było dwóch aplikacji
rm -rf "$HOME/Applications/Gitara.app" "$BUILD/Gitara.app" "$BUILD/Gitara.iconset"
[ -L "$HOME/Desktop/Gitara" ] && rm "$HOME/Desktop/Gitara"
rm -rf "$HOME/Applications/Gitas.app"
cp -R "$APP" "$HOME/Applications/Gitas.app"
# odśwież rejestr aplikacji, żeby Spotlight i Launchpad od razu ją widziały
/System/Library/Frameworks/CoreServices.framework/Frameworks/LaunchServices.framework/Support/lsregister \
  -f "$HOME/Applications/Gitas.app" >/dev/null 2>&1 || true
mdimport "$HOME/Applications/Gitas.app" >/dev/null 2>&1 || true

echo "• Skrót na pulpicie…"
if [ -e "$HOME/Desktop/Gitas" ] && [ ! -L "$HOME/Desktop/Gitas" ]; then
  echo "  (na pulpicie jest już coś o nazwie „Gitas” – pomijam skrót)"
else
  ln -sfn "$HOME/Applications/Gitas.app" "$HOME/Desktop/Gitas"
fi

echo
echo "Gotowe! Gitas.app jest w ~/Applications."
echo "Uruchom: ⌘ + spacja → wpisz „Gitas”, albo kliknij skrót „Gitas” na pulpicie."
echo "Za pierwszym razem macOS zapyta o dostęp do folderu Biurko i do mikrofonu –"
echo "za każdym razem kliknij „Pozwól”. (Po przebudowaniu aplikacji zapyta ponownie.)"
