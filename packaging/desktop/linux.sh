#!/usr/bin/env bash
# Run inside a venv containing linux-requirements.txt, from any directory.
set -euo pipefail
cd "$(dirname "$0")/../.."
target=${1:-"$PWD/dist"}
out="$target/Pointerloom"
export PYTHONPATH="$PWD/src"
portaudio=${PORTAUDIO_SO:-/usr/lib/x86_64-linux-gnu/libportaudio.so.2}
xlib=$(python -c 'import pathlib, Xlib; print(pathlib.Path(Xlib.__file__).parent)')
extras=()
if test -f "$portaudio"; then
    extras+=(--add-binary "$portaudio:.")
fi
python -m PyInstaller -y --clean --noconfirm --name Pointerloom --onedir --noupx \
    --distpath "$target" --workpath "$target/build" --specpath "$target" \
    --paths "$PWD/src" --collect-data pointerloom.desktop --hidden-import PIL._tkinter_finder --hidden-import anyio._backends._asyncio \
    --exclude-module Xlib --add-data "$xlib:Xlib" --hidden-import six \
    --collect-submodules mss --collect-submodules dbus_next \
    --hidden-import pointerloom.providers.openai_compatible --hidden-import pointerloom.providers.openai_responses \
    --hidden-import pointerloom.providers.anthropic --hidden-import pointerloom.providers.openrouter \
    --hidden-import pointerloom.providers.gemini --hidden-import pointerloom.providers.fake \
    --exclude-module numpy --exclude-module PIL.ImageQt --exclude-module pytest --exclude-module gi \
    --hidden-import _cffi_backend --hidden-import _sounddevice "${extras[@]}" \
    packaging/desktop/pointerloom_start.py
# Use the desktop's X11, ALSA and C++ runtimes to avoid importing the
# build distro's glibc requirement into older distributions.
for lib in libX11.so.6 libXau.so.6 libXdmcp.so.6 libXext.so.6 libXfixes.so.3 libXrandr.so.2 libXrender.so.1 \
    libxcb-*.so.0 libjack.so.0 libdb-5.3.so libstdc++.so.6 libasound.so.2 libgcc_s.so.1 libncursesw.so.6 libz.so.1; do
    rm -f "$out/_internal"/$lib
done
find "$out/_internal/Xlib" -name '*.pyc' -delete
cp LICENSE "$out/LICENSE.txt"
cp NOTICE.md "$out/NOTICE.md"
python packaging/desktop/notices.py "$out"
if test -f "${PORTAUDIO_NOTICE:-}"; then cp "$PORTAUDIO_NOTICE" "$out/licenses/libportaudio2.txt"; fi
if test -f packaging/desktop/START.txt; then cp packaging/desktop/START.txt "$out/"; fi
"$out/Pointerloom" --self-test
tar -C "$target" -czf "$target/Pointerloom-Linux-x86_64.tar.gz" Pointerloom
