#!/bin/zsh
# Buduje SAMODZIELNĄ Gitas.app do wysłania komuś (z Pythonem i bibliotekami w środku)
# i pakuje ją do dist/Gitas-macOS.zip razem z instrukcją.
#
# Odbiorca nie potrzebuje Terminala, Pythona ani internetu. Wymagania: Mac z procesorem
# Apple (M1/M2/M3/M4…), macOS 13 lub nowszy.
# W paczce NIE MA Twoich danych (postępów, wpisanych tekstów) – odbiorca zaczyna od zera.
#   ./zbuduj_paczke.sh
set -euo pipefail

PROJECT_DIR="$(cd "$(dirname "$0")" && pwd)"
cd "$PROJECT_DIR"
export PATH="$HOME/.local/bin:$PATH"

echo "• Przygotowuję środowisko Pythona…"
uv sync -q

VENV_PY="$PROJECT_DIR/.venv/bin/python"
PY_REAL="$(readlink -f "$VENV_PY")"
PY_HOME="$(cd "$(dirname "$PY_REAL")/.." && pwd)"
PY_VER="$("$VENV_PY" -c 'import sys; print(f"{sys.version_info[0]}.{sys.version_info[1]}")')"
VENV_SITE="$PROJECT_DIR/.venv/lib/python$PY_VER/site-packages"

OUT="$PROJECT_DIR/build/paczka"
APP="$OUT/Gitas.app"
RES="$APP/Contents/Resources"
rm -rf "$OUT"
mkdir -p "$APP/Contents/MacOS" "$RES"

echo "• Kopiuję Pythona…"
rsync -a \
  --exclude 'BUILD' --exclude 'share' --exclude 'include' --exclude 'lib/pkgconfig' \
  --exclude 'lib/tcl*' --exclude 'lib/tk*' --exclude 'lib/itcl*' --exclude 'lib/thread*' \
  --exclude 'lib/libtcl*' \
  --exclude "lib/python$PY_VER/test" --exclude "lib/python$PY_VER/idlelib" \
  --exclude "lib/python$PY_VER/tkinter" --exclude "lib/python$PY_VER/turtledemo" \
  --exclude "lib/python$PY_VER/ensurepip" --exclude "lib/python$PY_VER/lib2to3" \
  --exclude "lib/python$PY_VER/config-*" --exclude '__pycache__' \
  "$PY_HOME/" "$RES/python/"
# biblioteka Pythona ma w sobie ścieżkę z tego komputera – zamieniamy na względną
chmod u+w "$RES/python/lib/libpython$PY_VER.dylib"
install_name_tool -id "@rpath/libpython$PY_VER.dylib" "$RES/python/lib/libpython$PY_VER.dylib"

echo "• Kopiuję biblioteki (bez MediaPipe i matplotlib – potrzebne tylko wersji z kamerą)…"
rsync -a \
  --exclude 'mediapipe*' --exclude 'matplotlib*' --exclude 'mpl_toolkits' \
  --exclude 'gitara.pth' --exclude 'gitara-*.dist-info' --exclude '_gitara*' \
  --exclude '__pycache__' --exclude '*.pyc' \
  "$VENV_SITE/" "$RES/site-packages/"

echo "• Kopiuję Gitas…"
mkdir -p "$RES/app/src"
rsync -a --exclude '__pycache__' --exclude '*.pyc' \
  --exclude 'app.py' --exclude 'camera.py' --exclude 'hands.py' --exclude 'ui/overlay.py' \
  "$PROJECT_DIR/src/gitara/" "$RES/app/src/gitara/"

echo "• Kompiluję program startowy…"
clang -O2 -o "$APP/Contents/MacOS/Gitas" macos/launcher_portable.c \
  -I"$PY_HOME/include/python$PY_VER" \
  -L"$RES/python/lib" -lpython$PY_VER \
  -Wl,-rpath,@executable_path/../Resources/python/lib \
  -mmacosx-version-min=13.0

cp macos/Info.plist "$APP/Contents/Info.plist"

echo "• Rysuję ikonę…"
ICONSET="$OUT/Gitas.iconset"
mkdir -p "$ICONSET"
"$VENV_PY" macos/make_icon.py "$OUT/icon_1024.png"
for s in 16 32 128 256 512; do
  sips -z $s $s "$OUT/icon_1024.png" --out "$ICONSET/icon_${s}x${s}.png" >/dev/null
  d=$((s * 2))
  sips -z $d $d "$OUT/icon_1024.png" --out "$ICONSET/icon_${s}x${s}@2x.png" >/dev/null
done
iconutil -c icns "$ICONSET" -o "$RES/Gitas.icns"
rm -rf "$ICONSET" "$OUT/icon_1024.png"

echo "• Kompiluję Pythona z wyprzedzeniem (szybszy start, nic nie zapisuje się w aplikacji)…"
# ścieżka instalacji Pythona z tego komputera (z nazwą użytkownika) → neutralna
SYSCFG="$RES/python/lib/python$PY_VER/_sysconfigdata__darwin_darwin.py"
chmod u+w "$SYSCFG"
/usr/bin/sed -i '' "s|$PY_HOME|/Applications/Gitas.app/Contents/Resources/python|g" "$SYSCFG"
# -s/-p: w skompilowanych plikach zostaje „Gitas/…” zamiast pełnej ścieżki z tego komputera
PYTHONHOME="$RES/python" "$RES/python/bin/python$PY_VER" -m compileall -q -j 0 \
  -s "$RES" -p "Gitas" \
  "$RES/python/lib/python$PY_VER" "$RES/site-packages" "$RES/app/src" >/dev/null 2>&1 || true
if grep -rlaq "$HOME" "$APP"; then
  echo "BŁĄD: w paczce została ścieżka z tego komputera:"; grep -rla "$HOME" "$APP" | head
  exit 1
fi

echo "• Podpisuję lokalnie…"
codesign --force --deep --sign - "$APP" >/dev/null 2>&1

echo "• Pakuję…"
STAGE="$OUT/Gitas"
mkdir -p "$STAGE" "$PROJECT_DIR/dist"
cp -R "$APP" "$STAGE/Gitas.app"
cp macos/JAK_ZAINSTALOWAC.txt "$STAGE/Jak zainstalować.txt"
rm -f "$PROJECT_DIR/dist/Gitas-macOS.zip"
ditto -c -k --norsrc --noextattr --noqtn --keepParent "$STAGE" "$PROJECT_DIR/dist/Gitas-macOS.zip"

echo
echo "Gotowe: dist/Gitas-macOS.zip ($(du -h "$PROJECT_DIR/dist/Gitas-macOS.zip" | cut -f1))"
