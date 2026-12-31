"""Validate the data-only package independently of the desktop ZIPs."""
import io
import unittest
import zipfile

import package_voice


class ModelArchiveTests(unittest.TestCase):
    def test_mobile_release_has_only_models_and_notices(self):
        make = getattr(package_voice, "model_archive", None)
        self.assertTrue(callable(make), "A data-only TinyASR package is required for iPad")
        files = {name: b"content" for name in (
            "en-ru-uk.tzf", "silero_vad.onnx", "LICENSE", "LICENSE.Silero", "NOTICE"
        )}
        payload = make(files)
        self.assertEqual(payload, make(files))
        with zipfile.ZipFile(io.BytesIO(payload)) as package:
            self.assertEqual(set(package.namelist()), set(files))
            for info in package.infolist():
                self.assertEqual((info.external_attr >> 16) & 0o777, 0o644)
                self.assertEqual(package.read(info), files[info.filename])
        for extra in ("voice", "voice.exe", "bin/worker.dylib", "../LICENSE"):
            with self.assertRaises(ValueError):
                make({**files, extra: b"unknown"})
        with self.assertRaises(ValueError):
            make({**files, "en-ru-uk.tzf": b""})
        with self.assertRaises(ValueError):
            make({name: data for name, data in files.items() if name != "NOTICE"})
