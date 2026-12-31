"""Prepare verified TinyASR data for the Store or build the Studio static library on macOS."""
import argparse
import hashlib
from pathlib import Path
import shutil
import subprocess
import tempfile

from package_voice import materialize, model_archive


def documents(stage, revisions):
    notice = ("TinyASR for Ada Studio. TinyASR and Telegram models are licensed under Apache-2.0.\n"
              "Silero VAD is licensed under MIT.\n"
              "Training corpus attribution: ESPnet YODAS v3 (CC BY 3.0), "
              "https://huggingface.co/datasets/espnet/yodas3\n" +
              "".join(f"{url} {revision}\n" for url, revision in revisions.items()))
    return {"LICENSE": (stage / "tinyasr/LICENSE").read_bytes(),
            "LICENSE.Silero": (stage / "LICENSE.Silero").read_bytes(), "NOTICE": notice.encode()}


def build_models(stage, output, docs):
    files = {**docs, **{name: (stage / "models" / name).read_bytes()
                       for name in ("en-ru-uk.tzf", "silero_vad.onnx")}}
    archive = output / "TinyASR-Models-1.0.0.zip"
    payload = model_archive(files)
    archive.write_bytes(payload)
    for name, data in {archive.name: payload, **files}.items():
        print(hashlib.sha256(data).hexdigest(), len(data), name)


def framework(stage, output, docs):
    headers = stage / "Headers"
    headers.mkdir()
    shutil.copyfile(stage / "tinyasr/include/tinyasr.h", headers / "tinyasr.h")
    (headers / "module.modulemap").write_text(
        'module CTinyASR { header "tinyasr.h" export * }\n', encoding="ascii")
    command = ["xcodebuild", "-create-xcframework"]
    for sdk, targets in (("iphoneos", ["aarch64-apple-ios"]),
                         ("iphonesimulator", ["aarch64-apple-ios-sim", "x86_64-apple-ios"])):
        parts = []
        for target in targets:
            path = stage / f"{target}.a"
            subprocess.run(["rustc", "--edition=2024", "-O", "-C", "panic=abort",
                            "--target", target, "--crate-name", "tinyasr", "--crate-type", "staticlib",
                            "--cfg", 'feature="std"', "--cfg", 'feature="c-api"',
                            "--remap-path-prefix", f"{stage}=upstream", stage / "tinyasr/src/lib.rs",
                            "-o", path], check=True)
            parts.append(path)
        library = stage / sdk / "libCTinyASR.a"
        library.parent.mkdir()
        subprocess.run(["xcrun", "lipo", "-create", *parts, "-output", library], check=True)
        command.extend(["-library", library, "-headers", headers])
    subprocess.run([*command, "-output", output / "CTinyASR.xcframework"], check=True)
    for name, data in docs.items():
        (output / name).write_bytes(data)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("product", choices=("models", "framework"))
    parser.add_argument("--cache", type=Path, default=Path(".build-tools/voice-086/upstream"))
    parser.add_argument("--output", type=Path, default=Path(".build-tools/ipad"))
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as tmp:
        stage = Path(tmp).resolve()
        revisions = materialize(args.cache, stage, include_models=args.product == "models")
        make = build_models if args.product == "models" else framework
        make(stage, args.output.resolve(), documents(stage, revisions))


if __name__ == "__main__":
    main()
