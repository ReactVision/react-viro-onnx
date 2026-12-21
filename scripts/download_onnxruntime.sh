#!/usr/bin/env bash
#
# Fetches onnxruntime.xcframework (static, iOS) into ios/dist/Frameworks.
#
# This is the single source of truth for that download. The podspec calls it from
# `prepare_command`, and it is safe to run by hand.
#
# It comes from Microsoft's NuGet package `Microsoft.ML.OnnxRuntime`, which carries the
# iOS build as `runtimes/ios/native/onnxruntime.xcframework.zip` (device arm64, simulator
# arm64 + x86_64, Mac Catalyst). ONNX Runtime's own pod archive at
# `download.onnxruntime.ai/pod-archive-onnxruntime-c-<version>.zip`, which this script used
# until 1.1.0 and which CocoaPods trunk's `onnxruntime-c` spec still points at, has been
# unreachable since 2026-11-21: the host serves a `*.azureedge.net` certificate, and with
# the certificate check skipped it answers 404 for every version tried (1.20.0 to 1.30.0).
# ONNX Runtime publishes no iOS xcframework as a GitHub release asset.
#
# The download is checked against the SHA-512 NuGet publishes for the package, so a
# changed or truncated file fails here and not later at compile time.
#
# The xcframework is vendored rather than the `onnxruntime-c` pod used, because that pod
# is `static_framework = true`, which conflicts with `use_frameworks! :linkage => :dynamic`.
#
# Idempotent: does nothing when the framework is already in place.
#
# ONNX_VERSION picks another release; it needs ONNX_SHA512, the package hash from
# nuget.org, with it. Keep 1.20.0 unless ViroONNXCore.xcframework is rebuilt against the
# new version's headers.

set -euo pipefail

PINNED_VERSION="1.20.0"
PINNED_SHA512="8SIWl2s3Yt20nJjBjtdEdVNoRGWmzvngLRFXB9yqDapsImx2kgceREZqKSEclATkOImW9EHLNX0mBkzGyzBDIQ=="

ONNX_VERSION="${ONNX_VERSION:-$PINNED_VERSION}"
if [ "$ONNX_VERSION" = "$PINNED_VERSION" ]; then
  ONNX_SHA512="${ONNX_SHA512:-$PINNED_SHA512}"
elif [ -z "${ONNX_SHA512:-}" ]; then
  echo "react-viro-onnx: ONNX_VERSION=$ONNX_VERSION needs ONNX_SHA512, the package hash nuget.org lists for Microsoft.ML.OnnxRuntime $ONNX_VERSION." >&2
  exit 1
fi

DEST="$(cd "$(dirname "$0")/.." && pwd)/ios/dist/Frameworks"
XCFWK="$DEST/onnxruntime.xcframework"

if [ -d "$XCFWK" ]; then
  echo "react-viro-onnx: onnxruntime.xcframework already present, skipping."
  exit 0
fi

NUPKG_URL="https://api.nuget.org/v3-flatcontainer/microsoft.ml.onnxruntime/${ONNX_VERSION}/microsoft.ml.onnxruntime.${ONNX_VERSION}.nupkg"
TMP="$(mktemp -d -t ort-ios-XXXXXX)"
STAGE=""
trap 'rm -rf "$TMP" ${STAGE:+"$STAGE"}' EXIT

echo "react-viro-onnx: downloading onnxruntime.xcframework v${ONNX_VERSION} from nuget.org (109 MB)..."
# --fail so an HTTP error is an error here, at the download, and not later as a
# confusing unzip failure or a missing header at compile time.
curl -fL --retry 3 "$NUPKG_URL" -o "$TMP/ort.nupkg"

actual="$(openssl dgst -sha512 -binary "$TMP/ort.nupkg" | base64 | tr -d '\n')"
if [ "$actual" != "$ONNX_SHA512" ]; then
  echo "react-viro-onnx: Microsoft.ML.OnnxRuntime $ONNX_VERSION does not match its SHA-512." >&2
  echo "  expected $ONNX_SHA512" >&2
  echo "  got      $actual" >&2
  exit 1
fi

unzip -q "$TMP/ort.nupkg" "runtimes/ios/native/onnxruntime.xcframework.zip" -d "$TMP"
# Unpack beside DEST and move into place, so an interrupted run leaves no half framework
# for the "already present" check above to accept.
mkdir -p "$DEST"
STAGE="$(mktemp -d "$DEST/.onnxruntime-XXXXXX")"
unzip -q "$TMP/runtimes/ios/native/onnxruntime.xcframework.zip" "onnxruntime.xcframework/*" -d "$STAGE"

if [ ! -f "$STAGE/onnxruntime.xcframework/ios-arm64/onnxruntime.framework/Headers/onnxruntime_cxx_api.h" ]; then
  echo "react-viro-onnx: the archive unpacked but the expected header is missing." >&2
  exit 1
fi

mv "$STAGE/onnxruntime.xcframework" "$XCFWK"

echo "react-viro-onnx: onnxruntime.xcframework ready at $XCFWK"
