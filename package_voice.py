"""Build the optional native speech extension from a pinned, verified source set."""
import argparse
import base64
import gzip
import hashlib
import io
import json
import os
import re
import subprocess
import tempfile
import urllib.request
import zipfile
from pathlib import Path

from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

HERE = Path(__file__).resolve().parent
TARGETS = {"windows-x64": "x86_64-pc-windows-msvc", "linux-x64": "x86_64-unknown-linux-musl"}


def archive(platform, version, files, key):
    if not re.fullmatch(r"(?:0|[1-9][0-9]{0,8})(?:\.(?:0|[1-9][0-9]{0,8})){2}", version):
        raise ValueError("Invalid extension version")
    worker = "voice.exe" if platform == "windows-x64" else "voice"
    expected = {worker, "en-ru-uk.tzf", "silero_vad.onnx", "LICENSE", "LICENSE.Silero", "NOTICE"}
    if (platform not in TARGETS or set(files) != expected
            or not all(files.values()) or sum(map(len, files.values())) > 128 * 1024**2 - 65536):
        raise ValueError("Invalid speech payload")
    entry = "TinyASR.ada"
    source = (HERE / entry).read_text(encoding="utf-8")
    if source.count('version: "1.1.0"') != 1:
        raise ValueError("Invalid script version marker")
    files = {**files, entry: source.replace('version: "1.1.0"', f'version: "{version}"').encode("utf-8")}
    languages = ["en", "ru", "uk"]
    manifest = {
        "extensionID": "org.adaengine.tinyasr", "version": version,
        "minimumStudioVersion": "0.0.0", "protocolVersion": 5,
        "platform": platform, "capability": "speech.transcribe", "transport": "native",
        "worker": worker, "entryPoint": entry,
        "system": {
            "entry": entry, "kind": "speech",
            "speech": {"name": "TinyASR", "languages": languages, "format": "f32le-16000-mono"},
            "programs": [{"id": "recognizer", "file": worker, "arguments": [[lang] for lang in languages],
                          "timeoutSeconds": 600, "maximumInputBytes": 20971520}],
        },
        "publisherKey": base64.b64encode(key.public_key().public_bytes_raw()).decode(),
        "files": {name: hashlib.sha256(value).hexdigest() for name, value in files.items()},
    }
    encoded = json.dumps(manifest, separators=(",", ":"), sort_keys=True).encode()
    output = io.BytesIO()
    with zipfile.ZipFile(output, "w") as package:
        members = {**files, "manifest.json": encoded, "manifest.sig": key.sign(encoded)}
        for name, value in sorted(members.items()):
            info = zipfile.ZipInfo(name)
            info.create_system = 3
            info.external_attr = (0o100755 if name == worker else 0o100644) << 16
            package.writestr(info, value, compress_type=zipfile.ZIP_DEFLATED)
    return output.getvalue()



def model_archive(files):
    """Build the Store data package with no executable or extension manifest."""
    required = {"en-ru-uk.tzf", "silero_vad.onnx", "LICENSE", "LICENSE.Silero", "NOTICE"}
    if set(files) != required or not all(files.values()) or sum(map(len, files.values())) > 42_000_000:
        raise ValueError("Invalid model package")
    output = io.BytesIO()
    with zipfile.ZipFile(output, "w") as archive:
        for name, value in sorted(files.items()):
            info = zipfile.ZipInfo(name)
            info.create_system = 3
            info.external_attr = 0o100644 << 16
            archive.writestr(info, value, compress_type=zipfile.ZIP_DEFLATED, compresslevel=9)
    return output.getvalue()


def materialize(cache, stage, *, include_models=True):
    """Compile only verified files, even when reusing an existing checkout."""
    lock = json.loads((HERE / "provenance.json").read_bytes())
    for name, metadata in lock["files"].items():
        if not include_models and name.startswith("models/"):
            continue
        target = stage / name
        source = cache / name
        if not source.is_file():
            if "transform" in metadata:
                data = gzip.decompress((stage / (name + ".gz")).read_bytes())
            else:
                url = metadata["url"]
                if not url.startswith(("https://raw.githubusercontent.com/", "https://huggingface.co/")):
                    raise ValueError("Unexpected upstream")
                with urllib.request.urlopen(url, timeout=90) as response:
                    data = response.read(metadata["size"] + 1)
        else:
            data = source.read_bytes()
        if len(data) != metadata["size"] or hashlib.sha256(data).hexdigest() != metadata["sha256"]:
            raise ValueError(f"Upstream integrity check failed for {name}")
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(data)
        if not source.exists():
            source.parent.mkdir(parents=True, exist_ok=True)
            source.write_bytes(data)
    return lock["revisions"]


def build(platform, cache, output):
    with tempfile.TemporaryDirectory() as directory:
        stage = Path(directory)
        revisions = materialize(cache, stage)
        # Expose the project's own event encoder without a second JSON implementation.
        source = stage / "tinyasr/src/lib.rs"
        with source.open("a", encoding="utf-8") as handle:
            handle.write("\n// Modified by AdaEngine to export TinyASR's JSON encoder.\npub use ffi::events_json;\n")
        flags = ["rustc", "--edition=2024", "-O", "-C", "panic=abort", "--target", TARGETS[platform],
                 "--remap-path-prefix", f"{stage}=upstream", "--remap-path-prefix", f"{HERE}=worker"]
        if platform == "linux-x64":
            flags.extend(["-C", "linker=rust-lld", "-C", "link-self-contained=yes"])
        else:
            flags.extend(["-C", "target-feature=+crt-static"])
        library = stage / "libtinyasr.rlib"
        subprocess.run([*flags, "--crate-name", "tinyasr", "--crate-type", "rlib",
                        "--cfg", 'feature="std"', "--cfg", 'feature="c-api"', source, "-o", library], check=True)
        worker = "voice.exe" if platform == "windows-x64" else "voice"
        subprocess.run([*flags, "--extern", f"tinyasr={library}", HERE / "worker.rs",
                        "-o", stage / worker], check=True)
        notice = ("AdaEngine TinyASR voice worker. Modified tinyasr/src/lib.rs to re-export events_json.\n"
                  "TinyASR and Telegram models: Apache-2.0. Silero VAD: MIT.\n"
                  "Training corpus attribution: ESPnet YODAS v3 (CC BY 3.0), "
                  "https://huggingface.co/datasets/espnet/yodas3\n" +
                  "".join(f"{url} {revision}\n" for url, revision in revisions.items()))
        files = {worker: (stage / worker).read_bytes(), "LICENSE": (stage / "tinyasr/LICENSE").read_bytes(),
                 "LICENSE.Silero": (stage / "LICENSE.Silero").read_bytes(), "NOTICE": notice.encode()}
        for name in ("en-ru-uk.tzf", "silero_vad.onnx"):
            files[name] = (stage / "models" / name).read_bytes()
        output.mkdir(parents=True, exist_ok=True)
        for name, value in files.items():
            (output / name).write_bytes(value)
        (output / worker).chmod(0o700)
        return files


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("platform", choices=TARGETS)
    parser.add_argument("--version", default="1.1.0")
    parser.add_argument("--cache", type=Path, default=Path(".build-tools/voice-086/upstream"))
    parser.add_argument("--output", type=Path, default=Path(".build-tools/voice-086"))
    parser.add_argument("--sign", action="store_true", help="Read a base64 Ed25519 seed from ADA_TINYASR_SIGNING_KEY")
    args = parser.parse_args()
    secret = os.environ.pop("ADA_TINYASR_SIGNING_KEY", None)
    if args.sign and not secret:
        parser.error("Provide ADA_TINYASR_SIGNING_KEY to sign the extension")
    files = build(args.platform, args.cache, args.output / args.platform)
    if args.sign:
        key = Ed25519PrivateKey.from_private_bytes(base64.b64decode(secret, validate=True))
        result = archive(args.platform, args.version, files, key)
        path = args.output / f"TinyASR-{args.platform}.zip"
        path.write_bytes(result)
        print(path, hashlib.sha256(result).hexdigest())
        print("Publisher:", base64.b64encode(key.public_key().public_bytes_raw()).decode())


if __name__ == "__main__":
    main()
