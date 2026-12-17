#!/usr/bin/env bash
set -euo pipefail
case "$(uname -s)-$(uname -m)" in
  Linux-aarch64)
    target=linux-aarch64
    triple=aarch64-unknown-linux-musl
    pixi_sha=0595613aedd95f84f90a55ba4b51fc1e4b86afb4eaa3e34ca3f3454d8f22c2e6
    grep -q '^VERSION_ID="24.04"$' /etc/os-release
    ;;
  Darwin-arm64)
    target=osx-arm64
    triple=aarch64-apple-darwin
    pixi_sha=3b351fe52f3d12147457b6e55e3ab617cf43a5011f92230a4c506f9676caff8f
    test "$(sysctl -n hw.optional.arm64)" = 1
    sw_vers
    export DEVELOPER_DIR=/Applications/Xcode_16.4.app/Contents/Developer
    xcodebuild -version
    xcodebuild -showsdks
    CONDA_BUILD_SYSROOT=$(xcrun --sdk macosx --show-sdk-path)
    export CONDA_BUILD_SYSROOT MACOSX_DEPLOYMENT_TARGET=11.0
    test "$(xcrun --sdk macosx --show-sdk-version)" = 15.5
    ;;
  *) exit 1 ;;
esac
fetch() {
  curl --proto '=https' --proto-redir '=https' -fsSL --retry 2 --max-time 120 "$1" -o "$2"
}
fetch "https://github.com/prefix-dev/pixi/releases/download/v0.84.1/pixi-$triple.tar.gz" pixi.tar.gz
echo "$pixi_sha  pixi.tar.gz" | shasum -a 256 -c -
tar -xf pixi.tar.gz pixi
export PATH="$PWD:$PATH"
(cd tools && pixi lock --check && pixi install --locked)
(cd "$target" && pixi lock --check)
export PATH="$PWD/tools/.pixi/envs/default/bin:$PATH"
conda-build --version 2>&1 | grep -F '26.7.1'
echo "cbd1b3c98b2cb942adf11de102a9fc9b6cced9914181b877bb416a94584955fb  inputs/mit-release-key.asc" | shasum -a 256 -c -
if ! fetch https://kerberos.org/dist/krb5/1.22/krb5-1.22.4.tar.gz release.tar.gz; then
  fetch https://github.com/pivotal-cf/telemetry-release/releases/download/2.4.19/telemetry-2.4.19.tgz telemetry-2.4.19.tgz
  python ci/extract.py
else
  mv release.tar.gz inputs/krb5-1.22.4.tar.gz
fi
fetch https://github.com/krb5/krb5/archive/krb5-1.22.4-final.tar.gz inputs/krb5-1.22.4-final.tar.gz
python ci/verify.py inputs
python ci/stage.py "$target"
variant=".ci_support/${target//-/_}_openssl3.5.yaml"
if [[ $target == osx-arm64 ]]; then
  # Use the official Xcode SDK on this image. Keep the deployment target at 11.
  python - "$variant" recipe/conda_build_config.yaml <<'PY'
import sys
from pathlib import Path
for name in sys.argv[1:]:
    path = Path(name)
    text = path.read_text()
    if text.count("14.5") != 1:
        raise RuntimeError(name)
    path.write_text(text.replace("14.5", "15.5"))
PY
fi

mkdir -p build/src_cache home pkgs envs
cp inputs/krb5-1.22.4.tar.gz build/src_cache/krb5-1.22.4_f5e132ab96.tar.gz
export HOME="$PWD/home" CONDA_PKGS_DIRS="$PWD/pkgs" CONDA_ENVS_PATH="$PWD/envs"
export CONDARC="$HOME/.condarc" CONDA_ANACONDA_UPLOAD=false CONDA_OFFLINE=true CPU_COUNT=2
printf 'solver: rattler\noffline: true\nanaconda_upload: false\n' > "$CONDARC"
conda config --show solver offline
conda-build --no-anaconda-upload --override-channels -c "file://$PWD/snapshot" \
    --croot "$PWD/build" -m "$variant" recipe
python ci/smoke.py "$target"
