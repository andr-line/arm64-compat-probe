#!/usr/bin/env bash
# Original game-free runtime diagnostic; runs on a GitHub-hosted macOS runner.
set -euo pipefail
PIN=4a7da07447e59f02491484c17e4b35543f50f3dd
SRC="$(cd "$(dirname "$0")" && pwd -P)"
OUT="$(cd "$1" && pwd -P)"
xcrun --sdk iphoneos --show-sdk-path
WORK="$(mktemp -d "${TMPDIR:-/tmp}/recomp-pe-probe.XXXXXXXX")"
git init -q "$WORK/kit"
cd "$WORK/kit"
git remote add origin https://github.com/veritr1x/recomp-kit.git
git fetch --depth 1 origin "$PIN"
git checkout --detach "$PIN"
[[ "$(git rev-parse HEAD)" = "$PIN" ]]
python3 -m venv .venv
export PATH="$PWD/.venv/bin:$PATH"
python -m pip install --require-hashes --only-binary=:all: -r tools/requirements-build.lock
# Pefile is a dependency of full image translation, not the first stub probe.
awk '/^pefile==/{f=1} f{print} f&&/^    # via/{exit}' requirements.lock > "$WORK/pefile.lock"
python -m pip install --require-hashes --only-binary=:all: -r "$WORK/pefile.lock"
python "$SRC/generate_fixture.py"
python "$SRC/prepare.py" "$SRC"
mkdir -p build/recomp
python tools/recomp/translate.py --game games/peprobe --out build/recomp/gen --report "$OUT/translation-report.json"
python - <<'PY'
import json
from pathlib import Path
from tools import build
# Use kit's supported platform build helpers, no provisioning credentials.
root = Path.cwd()
output = root / "build"
binary = build.build_dir_for(output, "ios")
build.configure("ios", build.game_defines(root / "games/peprobe", output) +
                ["-DRECOMP_VIDEO=OFF", "-DPE_PROBE_UNSIGNED=ON", "-DRECOMP_IOS_TEAM=",
                 "-DCMAKE_XCODE_ATTRIBUTE_CODE_SIGNING_ALLOWED=NO"],
                build_dir=binary)
build.build("ios", ["recomp_app"], 3, ["--", "CODE_SIGNING_ALLOWED=NO"], build_dir=binary)
PY
APP="$(find build/ios -type d -name ARM64Probe.app -print -quit)"
[[ -n "$APP" && -f "$APP/Info.plist" && -f "$APP/ARM64Probe" && -f "$APP/game/PEPROBE.EXE" ]]
cmp "$APP/game/PEPROBE.EXE" games/peprobe/original/PEPROBE.EXE
ARCHS="$(xcrun lipo -archs "$APP/ARM64Probe")"
[[ " $ARCHS " == *" arm64 "* ]]
xcrun vtool -show-build "$APP/ARM64Probe" | tee "$OUT/ARM64Probe2-build-info.txt"
grep -Eq 'platform[[:space:]]+(IOS|2)[[:space:]]*$' "$OUT/ARM64Probe2-build-info.txt"
cp LICENSE "$APP/recomp-kit-LICENSE.txt"
cp NOTICE "$APP/recomp-kit-NOTICE.txt"
mkdir -p "$WORK/package/Payload"
ditto "$APP" "$WORK/package/Payload/ARM64Probe.app"
IPA="$OUT/ARM64Probe2.ipa"
(cd "$WORK/package" && zip -qry "$IPA" Payload)
unzip -tq "$IPA"
echo "Unsigned IPA: $IPA"
