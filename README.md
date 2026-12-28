<p align="center" style="background-colour: #CCCCCC;">
  <a href="https://www.reactvision.xyz/">
    <img src="https://avatars.githubusercontent.com/u/74572641?s=200&v=4" alt="ReactVision logo" width="120px" height="120px">
  </a>
</p>

<p align="center">
  <a href="https://www.npmjs.com/package/@reactvision/react-viro-onnx">
    <img src="https://img.shields.io/npm/v/@reactvision/react-viro-onnx" alt="npm version">
  </a>
  <a href="https://www.npmjs.com/package/@reactvision/react-viro-onnx">
    <img src="https://img.shields.io/npm/dm/@reactvision/react-viro-onnx?colour=purple" alt="downloads">
  </a>
  <a href="https://discord.gg/A6TaFNqwVc">
    <img src="https://img.shields.io/discord/774471080713781259?label=Discord" alt="Discord">
  </a>
</p>

# ViroReact ONNX, By ReactVision

On-device YOLOE object-detection inference for [ViroReact](https://github.com/ReactVision/viro), powered by ONNX Runtime. This package is the inference engine behind `ViroObjectDetector`: it runs the model (inference, NMS, class-name decoding) fully on-device. `ViroObjectDetector` handles the camera and plumbing — without this provider, detection returns empty.

MIT licensed and free forever.

> **Requires [`@reactvision/react-viro`](https://www.npmjs.com/package/@reactvision/react-viro) ≥ 2.57.0** (the release that ships `ViroObjectDetector`). Works with both **React Native CLI** and **Expo** projects.

## How it works

- **iOS:** a vendored, statically-linked `onnxruntime.xcframework`. The `ViroONNX` Objective-C++ class registers an inference block into `VRTObjectDetectorView` automatically via `+load` when the framework is loaded — no manual call needed.
- **Android:** the `onnxruntime-android` AAR. `ViroONNXModule` registers the provider through React Native module init, and runs the model on the CPU.

Both sides call the same detection core ([`core/`](core/README.md), written in [Eskiu](https://github.com/eskiu-lang/eskiu)): it runs the model, applies the confidence threshold + greedy NMS (IoU 0.45), sorts by confidence, decodes class indices to names from the model's `names` metadata, and returns up to 50 detections (the view trims further to its `maxDetections` prop). It ships prebuilt as `ViroONNXCore.xcframework` (iOS) and `libviro_onnx.so` (Android `arm64-v8a`, `x86_64`).

## Installation

```bash
npm install @reactvision/react-viro @reactvision/react-viro-onnx
```

Add **both** plugins to your `app.json` (this one *after* `@reactvision/react-viro`):

```json
{
  "expo": {
    "plugins": [
      "@reactvision/react-viro",
      "@reactvision/react-viro-onnx"
    ]
  }
}
```

The config plugin:
- **iOS:** inserts `pod 'ViroReactONNX'` into the app target's Podfile (after the React Native pods, so it doesn't disturb `use_react_native!`). On first `pod install` it downloads `onnxruntime.xcframework` from Microsoft's `Microsoft.ML.OnnxRuntime` NuGet package (a 109 MB download, checked against its SHA-512; 174 MB unpacked, cached, not committed).
- **Android:** adds `implementation 'com.microsoft.onnxruntime:onnxruntime-android:1.22.0'` to the app `build.gradle`, the same version the library module declares.

Then rebuild the native app (`npx expo run:ios` / `run:android`). On iOS, confirm in the logs that no `[ViroONNX] … not found` error appears — the provider registers silently on success.

> **Bundle your model too** — a bare model name is read from the **native** bundle, not Metro. See [Bundle a model](#bundle-a-model). A missing model gives empty detections and only a native log line (`[ViroONNX] failed to load model` on iOS, `Failed to load model` on Android), not an `onError` call.

### Local development (consuming this package from source)

If the app installs this package from a **packed tarball** (e.g. `"@reactvision/react-viro-onnx": "file:../path/reactvision-react-viro-onnx-<version>.tgz"`), then `node_modules` holds a *snapshot* — editing the source here does **not** reach the app until you re-pack and reinstall:

```bash
# in this package (after editing native/JS or the config plugin):
npm run build        # only if you changed TS (dist/ + plugin/build/)
npm pack             # regenerates reactvision-react-viro-onnx-<version>.tgz

# in the app:
rm -rf node_modules/@reactvision/react-viro-onnx
npm install <path-to>/reactvision-react-viro-onnx-<version>.tgz
```

The detection core's binaries are in the npm package but not in git: run `npm run build:core` (needs `eskiuc`, Xcode and the Android NDK; see [core/README.md](core/README.md)) after cloning and after editing `core/`, before `npm pack` or using the folder as a dependency.

Symptoms of a stale tarball: a config-plugin resolution error during `expo prebuild` (no `app.plugin.js` in `node_modules`), or native changes never taking effect / no `ViroONNX` log lines. To skip re-packing during active dev, point the dep at the **folder** (`file:../path/react-viro-onnx`) instead of the tarball.

## Bundle a model

Ship an `.onnx` next to your app and reference it by name via the `model` prop. The prompt-free `yoloe-26n` model carries 4,585 classes; its label names are read from the ONNX `names` metadata at load time.

## Exporting a text-prompt model

The stock prompt-free model has poor recall on specific common classes (it rarely emits "cup", "keyboard", etc. confidently). For high-recall detection of **your** classes, export a **text-prompt (RepRTA)** model that bakes your class list into the detection head via CLIP text embeddings.

`scripts/export_text_model.py` does this:

```bash
# In a Python env with torch (e.g. a venv):
pip install ultralytics
python scripts/export_text_model.py
# → yoloe-26n-seg.onnx with your CLASSES baked in (downloads weights + mobileclip text encoder on first run)
```

Edit the `CLASSES` list in the script to your target classes, re-run, then bundle the resulting `.onnx` (rename as you like, e.g. `yoloe-26n-text.onnx`) and point the `model` prop at it.

The export is a [clean model](#clean-models) and writes your class list into the `names` metadata, so **no native changes are needed**: the provider reads the new names automatically. Pass `--end2end` for an app on `react-viro-onnx` 1.1 or older.

Because the head is reparametrized to your classes, the model emits only those classes. You usually just run it in `prompt-free` mode:

```tsx
<ViroObjectDetector model="yoloe-26n-text" mode="prompt-free" />
```

`mode="text"` is **not** what bakes in your classes — that happens here, at export time. `text` mode is only a runtime label post-filter; add it (with `categories`) on top of the exported model when you want to narrow the output to a subset of the baked classes:

```tsx
<ViroObjectDetector
  model="yoloe-26n-text"
  mode="text"
  categories={["cup", "laptop", "keyboard"]}  // a subset of the exported CLASSES
/>
```

> Static, not dynamic: the class set is fixed at export time. Changing classes means re-exporting. Fully dynamic runtime text prompts would require bundling the CLIP text encoder + a model that accepts embedding inputs (not currently implemented).

## Clean models

A stock Ultralytics export computes segmentation masks and selects 300 proposals inside the model (`output0 [1,300,38]`). The detector uses no masks, and its core can select the proposals itself. A clean model stops at the detection head and outputs `boxes [1,4,A]` and `scores [1,C,A]`, which makes each inference shorter with the same weights and the same detections.

Convert a model you already have, prompt-free or with your own classes:

```bash
pip install onnx numpy onnxruntime
python scripts/clean_model.py yoloe-26n.onnx yoloe-26n-clean.onnx
```

The script checks the result against the original before writing it. Clean models need `react-viro-onnx` 1.2.0 or newer. End-to-end models keep working as before, with nothing to change.

With a large vocabulary and a low confidence threshold, a clean model can return more detections. An end-to-end model fills its 300 proposals with several classes for the same box, which leaves out weaker objects.

## API

The provider registers itself automatically when the native pod/AAR is linked — there's nothing to call. The only exposed helper is a version probe:

```ts
import { ViroONNX } from "@reactvision/react-viro-onnx";

ViroONNX.getVersion();  // linked ORT version, e.g. "1.22.0" on Android and "1.20.0" on iOS; "unavailable" if the native module is not linked
```

## Performance

Inference is the per-frame bottleneck. `maxFPS` throttles how often it runs; the camera keeps rendering at native FPS regardless.

- **Android** runs on the CPU, on two threads: phones pair a few fast cores with several slow ones, and more threads were slower on the mid-range phone we measured. NNAPI is no longer used. Android 15 deprecated it, creating a session on it failed for the stock YOLOE exports, and with a model it did take it was several times slower than the CPU. Check the logs:
  - `ONNX Runtime inference provider registered.`: module loaded.
  - `ORT session ready (CPU) …`: the model loaded.
  - `infer run=<ms>ms`: wall-clock per inference. This is the number to watch. Off by default; set `DEBUG = true` in `ViroONNXModule.java` to log it.
- **iOS** creates the session with the **CoreML EP** as an ML Program, on all compute units (CPU, GPU and the Neural Engine), and falls back to the CPU when CoreML cannot take the model; below iOS 15, where ML Programs do not exist, it runs on the CPU. The older NeuralNetwork format is not used: on the GPU and the Neural Engine it computes in float16 and YOLOE's outputs come out wrong. `viro_onnx_provider` (C API) reports `CoreML` or `CPU`.
- **Use a clean model** (see [Clean models](#clean-models)): the same detections in about two thirds of the time on Android. With the 40-class `yoloe-26n` text export on a mid-range phone (MediaTek MT6789), an inference went from 451 ms with 1.1.1 to 399 ms with this version, and to 270 ms with the clean model.
- INT8 quantization is faster still, but in our tests it lost between a fifth and almost half of the detections. Measure it on your own images before you use it.
- The package ships no model. Set `model` explicitly: `ViroObjectDetector` defaults to `yoloe-26s`. The nano `yoloe-26n` is the fastest; larger variants are slower.

## Platform parity

iOS is the reference implementation. Android has parity for AR-session detection: NMS, class names, `text`-mode filtering, `maxDetections`, center-square crop, and an **aligned `screenBoundingBox`** in dp (the renderer feeds the detector the full uncropped frame + the viewport crop rectangle, the Android equivalent of iOS's `displayTransform`). Remaining gaps:
- `worldPosition` (3D hit-test) is not yet emitted on Android.
- Android AR sees the central ~55–60% of the vertical FOV (center-square crop of a portrait frame) vs iOS cropping a landscape sensor frame.


## Documentation

- ViroReact docs: <https://viro-community.readme.io/docs/overview>

## Community

Discord is the best place to find the team and other developers building with ViroReact:

<a href="https://discord.gg/A6TaFNqwVc">
  <img src="https://discordapp.com/api/guilds/774471080713781259/widget.png?style=banner2" />
</a>

## Find Out More

- Website: <https://reactvision.xyz>
- ViroReact: <https://reactvision.xyz/viro-react>
- ReactVision Studio: <https://studio.reactvision.xyz>
- Blog: <https://updates.reactvision.xyz>

---

MIT licensed. © ReactVision, Inc.
