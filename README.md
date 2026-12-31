# TinyASR for Ada Studio

Dictate an Ada AI prompt in English, Russian or Ukrainian on Windows x64 or Linux x64. Review the text and edit it before sending. The extension runs locally and is separate from exported games.

**Preview**. Requires a Studio build with native extension protocol 4 and `speech.transcribe` support. Earlier builds reject the package. The preview has been exercised with synthetic speech. Live microphone, device loss and staged desktop checks are pending.

## Installation

1. Download the signed [Windows ZIP](https://github.com/AdaEngine/TinyASR-Plugin/releases/download/v1.0.0/TinyASR-windows-x64.zip) or [Linux ZIP](https://github.com/AdaEngine/TinyASR-Plugin/releases/download/v1.0.0/TinyASR-linux-x64.zip). If you downloaded the [Asset Store bundle](https://store.adaengine.org/store/assets/8f47260e-205b-4aa6-a3da-a8dd49c77b30), unpack only the outer ZIP and keep the two platform ZIPs intact.
2. Open **File → Install Extension from File…** in Studio. Select the ZIP for your system. Check the version and publisher fingerprint below. The worker runs native code under your account. Choose **Trust Publisher and Install** if you trust this release.
3. In **Studio Tools**, select **TinyASR → Allow and Enable** for the current project. Repeat for each project or updated release.
4. In an Ada AI conversation, choose **EN**, **RU** or **UK** and click the microphone. Wait for **Recording**, speak, then select **Done**. Review the draft and press **Send** yourself. **Escape** discards the recording.

The microphone is controlled by Studio. For each take, Studio launches a worker with the selected language and two model files. The worker consumes mono 16 kHz Float32 audio through a local pipe and returns text. The selected agent receives your prompt when you send it. Disable or uninstall the extension in Studio Tools. On Linux, ensure the extension directory permits execution and install Zenity if the file chooser is unavailable.

## iPad

The [Speech Models package](https://store.adaengine.org/store/assets/cfed3106-ce90-4723-8b35-c767d35c0d9a) contains data and license notices only. It needs a compatible Ada Studio build with TinyASR linked into the app. In Voice with Ada, choose TinyASR, tap Download and select English, Russian or Ukrainian. Tap the voice bubble, dictate and tap Done. You can edit before sending. Choose Apple Speech to use system recognition without the model download. Apple Speech may use the network.

The reviewed 1.0.0 model ZIP is 35,321,650 bytes. Its SHA-256 is `d9f46538e7bd0e8aae3c9ab54fab57c73d4e1ed5cf51a229f86141354d97404a`. Studio must pin the exact published bytes. When repackaging, check the hash since compression library versions can change the archive.

Build the data on a host with Python and the dependencies below. Build the device and simulator static libraries on macOS with Xcode and rustup. Choose a fresh output directory for each framework build.

```sh
python package_ipad.py models
rustup target add aarch64-apple-ios aarch64-apple-ios-sim x86_64-apple-ios
python package_ipad.py framework --output .build-tools/ipad-native
```

The native output is CTinyASR.xcframework and its license files. Only the data ZIP belongs in the Store. Verify the signed IPA on a device before distribution. The iPad integration is a preview and has not been validated on a device.

## Build

Use Python 3.11+, `cryptography>=40`, Rust with edition 2024 support and the MSVC toolchain for Windows. The Linux target uses the Rust musl libraries and rust-lld. On a Windows x64 build host with MSVC on PATH, run from the repository root.

```sh
rustup target add x86_64-unknown-linux-musl
python -m unittest discover -s .
python package_voice.py windows-x64
python package_voice.py linux-x64
```

The first build fetches the exact files in `provenance.json`. Every build verifies sizes and SHA-256 digests before staging any source or model for use. A populated `--cache` supports offline builds. Inspect `.build-tools/voice-086/<platform>/`, including the upstream Apache 2.0 license, Silero MIT license and modification notice. The build re-exports the upstream event encoder in a temporary source copy.

## Sign and validate a release

Use a protected signing environment to inject `ADA_TINYASR_SIGNING_KEY` as a base64-encoded 32-byte Ed25519 seed. Never store this value in source, shell history, archives or logs. Add `--sign --version 1.0.0` to each packaging command. ZIP files are written to `.build-tools/voice-086/` by default. Keep the same publisher for compatible updates. A key change requires a reviewed Studio trust update. The Studio preview pins this SHA-256 fingerprint of the raw public key.

```text
bd79cf0ea16336832b53f8f07784176b8e2f12e8b84cc52089dc3f8558e52980
```

Set `ADA_VOICE_PACKAGES` to the absolute folder containing both ZIPs when running `EditorSpeechTests`. For `EditorDictationTests`, also set `ADA_VOICE_FIXTURE` to an authorized English sample containing “bridge” in headerless mono 48 kHz little-endian Float32 PCM. The integration test starts the matching worker from a Unicode path, observes a preview, checks the final text and cancels a second session. It does not open a microphone.

## License and attribution

This repository and TinyASR use Apache-2.0. The release includes the Telegram TinyASR language pack under Apache-2.0 and Silero VAD under MIT. See [LICENSE](LICENSE), [LICENSE.Silero](LICENSE.Silero), [NOTICE](NOTICE) and [pinned upstream files](provenance.json) for source revisions, model credits and modifications.
