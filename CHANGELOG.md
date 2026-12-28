# Changelog

## Unreleased

### Added

- **Clean models.** The detection core also reads models that output `boxes [1,4,A]` and `scores [1,C,A]`, without the masks and the proposal selection the detector does not need. `scripts/clean_model.py` converts an existing export and checks the result against it; `scripts/export_text_model.py` now exports clean models (`--end2end` keeps the old format). Same detections, shorter inferences. Models with `output0 [1,300,38]` work as before. With the 4,585-class model and a low threshold, a clean model can return more detections, because an end-to-end one spends several of its 300 proposals on the same box.

### Fixed

- **`scripts/export_text_model.py` exports the intended model again.** With current Ultralytics versions, its `nms=True` picked the head that needs NMS and put an NMS node in the graph, instead of the end-to-end head of the stock models. It now asks for `nms=False` and 300 proposals.

### Changed

- **Android runs the model on the CPU, on two threads, instead of asking for NNAPI.** On the phone we measured (MediaTek MT6789, Android 16), creating the NNAPI session failed for the stock YOLOE exports and the detector already ran on the CPU without saying so; with a model NNAPI did take, it was four times slower than the CPU. Median inference on that phone, 1.1.1 → this version → this version with a clean model: 451 → 399 → 270 ms with 40 classes, 948 → 867 → 623 ms with 4,585.

## 1.1.1

### Fixed

- **iOS: `pod install` failed downloading ONNX Runtime.** `scripts/download_onnxruntime.sh` fetched `onnxruntime.xcframework` from ONNX Runtime's pod archive at `download.onnxruntime.ai`. Since 2026-11-21 that host serves a `*.azureedge.net` certificate, so `curl` stopped with `SSL: no alternative certificate subject name matches target host name`, and with the certificate check skipped it answers 404 for every version tried. CocoaPods trunk's `onnxruntime-c` pod points at the same host, so it fails too. The script now takes the 1.20.0 framework from Microsoft's NuGet package `Microsoft.ML.OnnxRuntime`, which carries it as `runtimes/ios/native/onnxruntime.xcframework.zip`, and checks the package against the SHA-512 nuget.org publishes. The download is 109 MB instead of 43 MB, because the package holds every platform. `ONNX_VERSION` now needs `ONNX_SHA512` with it.

## 1.1.0

### Changed

- **One detection core for iOS and Android.** Session caching, the decoding of the 300 YOLOE proposals, NMS and the class names now live in `core/`, written in Eskiu over ONNX Runtime's C API, and both bridges call it: `ViroONNX.mm` through the C API (`ViroONNXCore.xcframework`), the Android module through JNI (`libviro_onnx.so`). The Objective-C++ and Java copies of that logic are gone. Output is unchanged: the core matches a Python reference of the old post-processing byte for byte, and on the iOS simulator and an Android emulator within the rounding of their ONNX Runtime versions. `npm run build:core` builds the libraries before `npm pack`.
- **iOS runs the model on CoreML** (GPU and Neural Engine) as an ML Program, falling back to the CPU; before, iOS ran on the CPU only. On the simulator and on macOS the detections match the CPU's.
- The 32-bit Android ABIs (`armeabi-v7a`, `x86`) have no core library yet; the provider does not register there.

## 1.0.3

### Fixed

- **Android: the detector no longer crashes in a release build with R8.** ONNX Runtime ships no R8 rules, and its JNI library builds `TensorInfo`, `OrtException`, `OnnxModelMetadata` and other classes through constructors no Java code calls, so R8 removed them and a model load or a detection aborted the app natively. Expo SDK 58 turns R8 on for release builds by default (`android.enableMinifyInReleaseBuilds`), so an app upgrading to it hit this without changing anything. The library now ships consumer rules (`android/consumer-rules.pro`) that keep `ai.onnxruntime.**` and its own native methods.

## 1.0.2

### Fixed

- **Android: the Expo plugin injects `onnxruntime-android` 1.22.0, the version the library declares.** It wrote 1.20.0, whose prebuilt `libonnxruntime4j_jni.so` is not 16 KB-page aligned, which Android 15+ and Google Play reject. Gradle usually resolved the conflict up to 1.22.0, but an app with `resolutionStrategy.force`, a BOM or a lock file got 1.20.0 and had its upload refused. The version is now one exported constant, `ONNX_RUNTIME_VERSION`.
- **iOS: `getVersion()` returns the ONNX Runtime version.** No React Native module was registered on iOS, so `NativeModules.ViroONNX` was undefined and the call returned `'unavailable'` on every device. A small bridge module, `ViroONNXModule`, forwards to the provider's existing `+ortVersion`; the pod now depends on `React-Core`.

## 1.0.1

### Fixed

- **iOS could not build from a clean install: `'onnxruntime/onnxruntime_cxx_api.h' file not found`.** The xcframework is downloaded rather than committed, and the script that fetched it pointed at a GitHub release asset that does not exist — ONNX Runtime publishes the iOS build through CocoaPods and has never shipped an `onnxruntime-ios-xcframework-*.zip` release. `curl` saved the 9-byte "Not Found" body, `unzip` then failed with *"cannot find zipfile directory"*, and the real cause read as a corrupt download rather than a wrong URL. It now fetches from `download.onnxruntime.ai`, which is where the podspec was already looking.

  There were two downloaders disagreeing about the source: the podspec's inline `prepare_command` used the correct URL, `scripts/download_onnxruntime.sh` used the invented one. The podspec now calls the script, so there is one place that knows where the framework comes from.

  The script also resolves its destination absolutely instead of relative to the working directory, and passes `curl -fL`, so an HTTP error fails at the download rather than three steps later at compile time.

## 1.0.0

First published release. The ONNX Runtime inference provider behind `ViroObjectDetector`: an Objective-C++ provider over `onnxruntime.xcframework` on iOS, a Java module using the NNAPI execution provider on Android, and an Expo config plugin that wires both.
