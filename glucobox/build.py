"""Build the installable PhoneBox plugin ZIP from checked-in source."""
from pathlib import Path
from zipfile import ZipFile, ZIP_DEFLATED

ROOT = Path(__file__).resolve().parent
PLUGIN = ROOT / "phonebox" / "glucobox"
OUTPUT = ROOT / "glucobox-plugin.zip"
with ZipFile(OUTPUT, "w", ZIP_DEFLATED) as z:
    for source in sorted(PLUGIN.rglob("*")):
        if source.is_file():
            z.write(source, source.relative_to(PLUGIN.parent))
with ZipFile(OUTPUT) as z:
    if z.testzip() is not None:
        raise RuntimeError("Bad ZIP")
print(OUTPUT)
