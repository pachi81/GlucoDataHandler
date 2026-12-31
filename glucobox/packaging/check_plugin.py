"""Check the exact PhoneBox bundle that will ship with the Windows setup."""
import json
from pathlib import Path
from zipfile import ZipFile

root = Path(__file__).resolve().parents[1]
with ZipFile(root / "glucobox-plugin.zip") as archive:
    assert archive.testzip() is None
    files = archive.namelist()
    assert len(files) == len(set(files)) <= 100
    assert sum(i.file_size for i in archive.infolist()) <= 2 * 1024 * 1024
    expected = {"glucobox/" + f for f in (
        "LICENSE", "glucose.css", "glucose.js", "glucose.html", "icon.png",
        "plugin.json", "locales/en.json", "locales/fr.json")}
    assert set(files) == expected
    for name in files:
        assert archive.read(name) == (root / "phonebox" / name).read_bytes()
    manifest = json.loads(archive.read("glucobox/plugin.json"))
    assert manifest["id"] == "glucobox" and manifest["version"] == "0.4.2-alpha"
    assert manifest["author"].startswith("Mikael57fr")
    assert manifest["reads"] == {"push": ["glucobox.live", "glucobox.demo"], "state": []}
    assert manifest["widgets"][0]["id"] == "glucose"
    for locale in ("en", "fr"):
        strings = json.loads(archive.read(f"glucobox/locales/{locale}.json"))
        for option in manifest["widgets"][0]["options"]:
            assert strings["widgets.glucose.options." + option["key"] + ".label"]
print("PhoneBox widget package verified")
