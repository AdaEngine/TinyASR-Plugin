# TinyASR for Ada Studio

Dictate an Ada AI prompt in English, Russian or Ukrainian on Windows x64 or Linux x64. Review the text and edit it before sending. The extension runs locally and is separate from exported games.

**Desktop 1.1.0 is a source preview.** The GitHub source archives cannot be installed in Studio. The signed 1.0.0 ZIPs below remain available until a reviewed publisher signs the new desktop packages.

The new provider requires Studio system plugin protocol 5, tool API 5 and a reviewed speech publisher. [TinyASR.ada](TinyASR.ada) registers the languages and audio format, starts the Rust worker, frames PCM and maps partial, committed and replacement messages into previews and one final result. Python is used for packaging and tests. No Python or Rust toolchain is required on the user's machine. Live microphone and device-loss checks are pending.

## Installation

1. For 1.1, wait for the signed ZIP for your platform. The published 1.0 packages use the legacy protocol 4 interface. Their links are [Windows ZIP](https://github.com/AdaEngine/TinyASR-Plugin/releases/download/v1.0.0/TinyASR-windows-x64.zip) and [Linux ZIP](https://github.com/AdaEngine/TinyASR-Plugin/releases/download/v1.0.0/TinyASR-linux-x64.zip). If you downloaded the [Asset Store bundle](https://store.adaengine.org/store/assets/8f47260e-205b-4aa6-a3da-a8dd49c77b30), unpack only the outer ZIP and keep the two platform ZIPs intact.
2. Open **File → Install Extension from File…** in Studio. Select the ZIP for your system. Check the version and publisher fingerprint below. The worker runs native code under your account. Choose **Trust Publisher and Install** if you trust this release.
3. In **Studio Tools**, select **TinyASR → Allow and use for dictation** for the current project. For the legacy release, choose **Allow and Enable**. Repeat for each project or updated release.
4. In an Ada AI conversation, choose **EN**, **RU** or **UK** and click the microphone. Wait for **Recording**, speak, then select **Done**. Review the draft and press **Send** yourself. **Escape** discards the recording.

Studio controls the microphone, draft, Undo and Send. For each take the script requests the signed worker with the selected language. The worker opens the two packaged model files. The worker consumes mono 16 kHz Float32 audio through a local pipe and returns text. The selected agent receives your prompt when you send it. Disable or uninstall the extension in Studio Tools. On Linux, ensure the extension directory permits execution and install Zenity if the file chooser is unavailable.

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

Use a protected signing environment to inject `ADA_TINYASR_SIGNING_KEY` as a base64-encoded 32-byte Ed25519 seed. Never store this value in source, shell history, archives or logs. Add `--sign --version 1.1.0` to each packaging command. ZIP files are written to `.build-tools/voice-086/` by default. Keep the same publisher for compatible updates. A key change requires a reviewed Studio trust update. The Studio preview pins this SHA-256 fingerprint of the raw public key.

```text
bd79cf0ea16336832b53f8f07784176b8e2f12e8b84cc52089dc3f8558e52980
```

For protocol 4 compatibility tests set `ADA_VOICE_PACKAGES` to the folder containing the two published 1.0 ZIPs when running `EditorSpeechTests`. For `EditorDictationTests`, also set `ADA_VOICE_FIXTURE` to an authorized English sample containing “bridge” in headerless mono 48 kHz little-endian Float32 PCM. The integration test starts the matching worker from a Unicode path, observes a preview, checks the final text and cancels a second session. It does not open a microphone.

### Verify a protocol 5 update

[The Swift contract test](tests/TinyASRContract.swift) runs the production AdaScript entry against split worker frames. In AdaEngine, `SystemPluginSpeechTests` also runs the real worker without opening a microphone. Its optional integration test expects `ADA_SYSTEM_SPEECH_FIXTURE` to contain a disposable test publisher's raw 32-byte public key named `publisher.pub`, plus `windows-x64.zip` or `linux-x64.zip` and a second package with the suffix `-update.zip`. Use the same signed assets and a higher version for the update. Change the final line in the test copy of the script to `editor.speech.finish("Updated " + committed);` so the test can distinguish the scripts. Both test releases are signed with the same disposable key. Only the isolated test store accepts that key. Set `ADA_VOICE_FIXTURE` as described above.

Never publish fixture keys or test variants. Check that changing the script invalidates the existing project grant, the new ZIP cannot run on older Studio builds and the app still accepts the reviewed legacy ZIP. Recording begins only after the script acknowledges the worker greeting. A pause keeps the draft open. Only Done can produce a final result.

## License and attribution

This repository and TinyASR use Apache-2.0. The release includes the Telegram TinyASR language pack under Apache-2.0 and Silero VAD under MIT. See [LICENSE](LICENSE), [LICENSE.Silero](LICENSE.Silero), [NOTICE](NOTICE) and [pinned upstream files](provenance.json) for source revisions, model credits and modifications.
