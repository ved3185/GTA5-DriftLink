#!/usr/bin/env bash
set -euo pipefail
here="$(cd -- "$(dirname -- "$0")" && pwd)"
sdk="${ANDROID_SDK_ROOT:-${ANDROID_HOME:-}}"
if [[ -z "$sdk" || $# -ne 2 ]]; then
  echo "Set ANDROID_SDK_ROOT and run: $0 signing.p12 output.apk" >&2
  exit 2
fi
bt="${ANDROID_BUILD_TOOLS:-$sdk/build-tools/35.0.0}"
platform="${ANDROID_PLATFORM_JAR:-$sdk/platforms/android-35/android.jar}"
temp="$(mktemp -d)"
trap 'rm -rf -- "$temp"' EXIT
mkdir -p "$temp/classes" "$temp/dex" "$temp/assets/web"
cp "$here"/../Windows/web/{index.html,app.js,relay.js,style.css,icon.svg,manifest.webmanifest,apple-icon.png} "$temp/assets/web/"
"$bt/aapt2" compile --dir "$here/src/main/res" -o "$temp/resources.zip"
"$bt/aapt2" link --manifest "$here/src/main/AndroidManifest.xml" -I "$platform" \
  -A "$temp/assets" -o "$temp/resources.apk" "$temp/resources.zip"
java -m jdk.compiler/com.sun.tools.javac.Main -source 8 -target 8 -Xlint:-options -classpath "$platform" \
  -d "$temp/classes" "$here/src/main/java/com/driftlink/personal/MainActivity.java"
mapfile -t classes < <(find "$temp/classes" -name '*.class' -type f | sort)
"$bt/d8" --release --min-api 26 --lib "$platform" --output "$temp/dex" "${classes[@]}"
cp "$temp/resources.apk" "$temp/unsigned.apk"
(cd "$temp/dex" && zip -q "$temp/unsigned.apk" classes.dex)
"$bt/zipalign" -P 16 -f 4 "$temp/unsigned.apk" "$temp/aligned.apk"
password=()
if [[ -n "${DRIFTLINK_SIGN_PASS_FILE:-}" ]]; then password=(--ks-pass "file:$DRIFTLINK_SIGN_PASS_FILE"); fi
"$bt/apksigner" sign --ks "$1" --ks-key-alias driftlink "${password[@]}" --out "$2" "$temp/aligned.apk"
"$bt/apksigner" verify --verbose "$2"
