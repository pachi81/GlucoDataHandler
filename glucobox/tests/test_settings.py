import base64
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
import settings

class SettingsTests(unittest.TestCase):
    def test_defaults(self):
        with tempfile.TemporaryDirectory() as td:
            self.assertEqual(settings.load_config(Path(td)/"settings.json"),settings.Config())

    @patch("settings._dpapi")
    def test_encrypted_roundtrip(self,dpapi):
        original=settings.Config(False,"eu",8765,"test-account","test-password",True,True)
        plaintext=json.dumps({"account":"test-account","password":"test-password"},ensure_ascii=False).encode()
        dpapi.side_effect=lambda data,decrypt=False: plaintext if decrypt else b"ciphertext"
        with tempfile.TemporaryDirectory() as td:
            path=Path(td)/"settings.json"
            settings.save_config(original,path)
            raw=path.read_text()
            self.assertNotIn("test-account",raw)
            self.assertNotIn("test-password",raw)
            self.assertEqual(json.loads(raw)["credentials"],base64.b64encode(b"ciphertext").decode())
            self.assertEqual(settings.load_config(path),original)
            self.assertNotIn("test-password",repr(original))

    @patch("settings._dpapi")
    def test_no_persistence_when_unchecked(self,dpapi):
        config=settings.Config(False,"eu",8765,"test-account","test-password",False,False)
        with tempfile.TemporaryDirectory() as td:
            path=Path(td)/"settings.json"
            settings.save_config(config,path)
            self.assertNotIn("credentials",path.read_text())
            self.assertEqual(settings.load_config(path).password,"")
            dpapi.assert_not_called()

    def test_autostart_requires_remember_in_live_mode(self):
        with self.assertRaises(settings.SettingsError):
            settings.Config(False,"eu",8765,"x","y",False,True).validate()

    def test_invalid_port(self):
        with self.assertRaises(settings.SettingsError):
            settings.Config(port=0).validate()

    def test_corrupt_file_fails_closed(self):
        with tempfile.TemporaryDirectory() as td:
            path=Path(td)/"settings.json"
            path.write_text('{"version":1,"port":"8765"}')
            with self.assertRaises(settings.SettingsError):
                settings.load_config(path)

    @unittest.skipUnless(settings.os.name=="nt","Real DPAPI requires Windows")
    def test_dpapi_real_roundtrip(self):
        payload=b"synthetic test"
        protected=settings._dpapi(payload)
        self.assertNotEqual(protected,payload)
        self.assertEqual(settings._dpapi(protected,decrypt=True),payload)

class LibreSettingsTests(unittest.TestCase):
    def test_explicit_patient_required(self):
        with self.assertRaises(settings.SettingsError):
            settings.Config(False,"eu",8765,"test","secret",False,False,"libre","").validate()

    @patch("settings._dpapi")
    def test_profile_encrypted_and_legacy_settings(self, dpapi):
        original=settings.Config(False,"eu",8765,"sample","secret",True,True,"libre","synthetic-id")
        plaintext=json.dumps({"account":"sample","password":"secret","patient_id":"synthetic-id"}).encode()
        dpapi.side_effect=lambda data,decrypt=False: plaintext if decrypt else b"ciphertext"
        with tempfile.TemporaryDirectory() as td:
            path=Path(td)/"settings.json"
            settings.save_config(original,path)
            self.assertNotIn("synthetic-id",path.read_text())
            self.assertEqual(settings.load_config(path),original)
            path.write_text('{"version":1,"demo":true,"region":"eu","port":8765,"auto_start":false}')
            self.assertEqual(settings.load_config(path).provider,"dexcom")

if __name__=="__main__":
    unittest.main()
