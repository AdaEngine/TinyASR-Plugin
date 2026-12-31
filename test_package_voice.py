"""Check the real archive producer with an ephemeral test publisher."""
import base64
import hashlib
import io
import json
import unittest
import zipfile

import package_voice as voice
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey


class VoiceArchiveTests(unittest.TestCase):
    def setUp(self):
        self.key = Ed25519PrivateKey.generate()
        self.files = {name: b"data" for name in (
            "voice", "en-ru-uk.tzf", "silero_vad.onnx", "LICENSE", "LICENSE.Silero", "NOTICE"
        )}

    def encode(self, version="1.0.0"):
        return voice.archive("linux-x64", version, self.files, self.key)

    def test_signed_inventory(self):
        data = self.encode()
        self.assertEqual(self.encode(), data)
        with zipfile.ZipFile(io.BytesIO(data)) as package:
            wire = package.read("manifest.json")
            self.key.public_key().verify(package.read("manifest.sig"), wire)
            manifest = json.loads(wire)
            self.assertEqual(manifest["capability"], "speech.transcribe")
            self.assertEqual(manifest["publisherKey"], base64.b64encode(self.key.public_key().public_bytes_raw()).decode())
            self.assertEqual(set(manifest["files"]), set(self.files))
            for name, value in self.files.items():
                self.assertEqual(manifest["files"][name], hashlib.sha256(value).hexdigest())
                self.assertEqual(package.read(name), value)

    def test_rejects_unexpected_payload_before_signing(self):
        self.files["tool.ada"] = b"unrelated panel"
        with self.assertRaisesRegex(ValueError, "payload"):
            self.encode()

    def test_rejects_missing_detector(self):
        del self.files["silero_vad.onnx"]
        with self.assertRaisesRegex(ValueError, "payload"):
            self.encode()

    def test_rejects_incompatible_version(self):
        with self.assertRaisesRegex(ValueError, "version"):
            self.encode("nightly")


if __name__ == "__main__":
    unittest.main()
