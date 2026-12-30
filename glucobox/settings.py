"""Per-user Windows settings with DPAPI protection; no plaintext credential file."""
import base64
import ctypes
from ctypes import wintypes
from dataclasses import dataclass, field
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile

RUN_KEY = r"Software\Microsoft\Windows\CurrentVersion\Run"
RUN_NAME = "GlucoBox"
REGIONS = ("eu", "us", "jp")


class SettingsError(Exception):
    pass


@dataclass(frozen=True)
class Config:
    demo: bool = True
    region: str = "eu"
    port: int = 8765
    account: str = field(default="", repr=False)
    password: str = field(default="", repr=False)
    remember: bool = False
    auto_start: bool = False
    provider: str = "dexcom"
    patient_id: str = field(default="", repr=False)

    def validate(self):
        if type(self.demo) is not bool or type(self.remember) is not bool or type(self.auto_start) is not bool:
            raise SettingsError("Options invalides.")
        if self.region not in REGIONS or type(self.port) is not int or not 1 <= self.port <= 65535:
            raise SettingsError("Région ou port local invalide.")
        if self.provider not in ("dexcom","libre") or not isinstance(self.patient_id,str):
            raise SettingsError("Source ou profil invalide.")
        if not isinstance(self.account, str) or not isinstance(self.password, str):
            raise SettingsError("Identifiants invalides.")
        if not self.demo and (not self.account.strip() or not self.password):
            raise SettingsError("Renseignez le compte de la source choisie et son mot de passe.")
        if not self.demo and self.provider=="libre" and not self.patient_id:
            raise SettingsError("Recherchez puis sélectionnez explicitement le profil LibreLinkUp.")
        if self.auto_start and not self.demo and not self.remember:
            raise SettingsError("Le démarrage automatique nécessite de mémoriser les identifiants.")
        return self


def config_dir():
    if os.name != "nt" or not os.environ.get("LOCALAPPDATA"):
        raise SettingsError("La configuration protégée nécessite Windows.")
    return Path(os.environ["LOCALAPPDATA"]) / "GlucoBox"


def _dpapi(data, decrypt=False):
    if os.name != "nt":
        raise SettingsError("DPAPI est disponible uniquement sur Windows.")
    if not data:
        raise SettingsError("Données de chiffrement manquantes.")

    class DATA_BLOB(ctypes.Structure):
        _fields_ = [("cbData", wintypes.DWORD),
                    ("pbData", ctypes.POINTER(ctypes.c_ubyte))]

    crypt = ctypes.WinDLL("crypt32", use_last_error=True)
    kernel = ctypes.WinDLL("kernel32", use_last_error=True)
    ptr = ctypes.POINTER(DATA_BLOB)
    protect = crypt.CryptProtectData
    protect.argtypes = [ptr, wintypes.LPCWSTR, ptr, ctypes.c_void_p, ctypes.c_void_p, wintypes.DWORD, ptr]
    protect.restype = wintypes.BOOL
    unprotect = crypt.CryptUnprotectData
    unprotect.argtypes = [ptr, ctypes.c_void_p, ptr, ctypes.c_void_p, ctypes.c_void_p, wintypes.DWORD, ptr]
    unprotect.restype = wintypes.BOOL
    kernel.LocalFree.argtypes = [ctypes.c_void_p]
    kernel.LocalFree.restype = ctypes.c_void_p
    buf = (ctypes.c_ubyte * len(data)).from_buffer_copy(data)
    dpin = DATA_BLOB(len(data), ctypes.cast(buf, ctypes.POINTER(ctypes.c_ubyte)))
    out = DATA_BLOB()
    try:
        # CRYPTPROTECT_UI_FORBIDDEN; no LOCAL_MACHINE flag (current-user scope).
        if decrypt:
            ok = unprotect(ctypes.byref(dpin), None, None, None, None, 1, ctypes.byref(out))
        else:
            ok = protect(ctypes.byref(dpin), "GlucoBox", None, None, None, 1, ctypes.byref(out))
        if not ok:
            raise SettingsError("Échec du chiffrement/déchiffrement Windows (DPAPI).")
        return ctypes.string_at(out.pbData, out.cbData)
    finally:
        ctypes.memset(buf, 0, len(data))
        if out.pbData:
            if decrypt and out.cbData:
                ctypes.memset(out.pbData, 0, out.cbData)
            kernel.LocalFree(ctypes.cast(out.pbData, ctypes.c_void_p))


def protect_credentials(account, password, patient_id=""):
    values={"account": account, "password": password}
    if patient_id:
        values["patient_id"]=patient_id
    raw = json.dumps(values, ensure_ascii=False).encode("utf-8")
    return base64.b64encode(_dpapi(raw)).decode("ascii")


def unprotect_credentials(blob):
    try:
        value = json.loads(_dpapi(base64.b64decode(blob, validate=True), decrypt=True))
        account, password = value["account"], value["password"]
        patient_id=value.get("patient_id","")
        if not isinstance(account, str) or not isinstance(password, str) or not isinstance(patient_id,str):
            raise ValueError
        return account, password, patient_id
    except (ValueError, KeyError, TypeError) as exc:
        raise SettingsError("Identifiants enregistrés illisibles.") from None


def load_config(path=None):
    path = Path(path) if path is not None else config_dir() / "settings.json"
    if not path.exists():
        return Config()
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
        if not isinstance(raw, dict) or raw.get("version") != 1:
            raise ValueError
        account, password, patient_id = unprotect_credentials(raw["credentials"]) if raw.get("credentials") else ("", "", "")
        result = Config(raw["demo"], raw["region"], raw["port"], account, password,
                        bool(raw.get("credentials")), raw.get("auto_start", False),raw.get("provider","dexcom"),patient_id)
        # Live mode without saved credentials is valid on load; user must enter them.
        if (type(result.demo) is not bool or type(result.auto_start) is not bool
                or result.provider not in ("dexcom","libre") or result.region not in REGIONS or type(result.port) is not int or not 1 <= result.port <= 65535):
            raise ValueError
        if result.auto_start and not result.demo and not result.remember:
            raise ValueError
        return result
    except (OSError, ValueError, KeyError, TypeError):
        raise SettingsError("Les paramètres enregistrés sont illisibles.") from None


def save_config(config, path=None):
    config.validate()
    path = Path(path) if path is not None else config_dir() / "settings.json"
    serial = {"version":1,"demo":config.demo,"region":config.region,"port":config.port,
              "auto_start":config.auto_start,"provider":config.provider}
    if config.remember and config.account and config.password:
        serial["credentials"] = protect_credentials(config.account, config.password,config.patient_id if config.provider=="libre" else "")
    path.parent.mkdir(parents=True, exist_ok=True)
    name = None
    try:
        with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", dir=path.parent, delete=False) as handle:
            name = Path(handle.name)
            json.dump(serial, handle, indent=2)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(name, path)
        name = None
    finally:
        if name is not None:
            name.unlink(missing_ok=True)


def startup_command(script):
    if getattr(sys, "frozen", False):
        args = [sys.executable, "--autostart"]
    else:
        pythonw = Path(sys.executable).with_name("pythonw.exe")
        if not pythonw.is_file():
            raise SettingsError("pythonw.exe est introuvable.")
        args = [str(pythonw), str(Path(script).resolve()), "--autostart"]
    command = subprocess.list2cmdline(args)
    if len(command) > 260:
        raise SettingsError("Chemin trop long pour le démarrage Windows.")
    return command


def configure_startup(enable, script):
    if os.name != "nt":
        raise SettingsError("Le démarrage automatique nécessite Windows.")
    import winreg
    with winreg.CreateKeyEx(winreg.HKEY_CURRENT_USER, RUN_KEY, 0, winreg.KEY_SET_VALUE) as key:
        if enable:
            winreg.SetValueEx(key, RUN_NAME, 0, winreg.REG_SZ, startup_command(script))
        else:
            try:
                winreg.DeleteValue(key, RUN_NAME)
            except FileNotFoundError:
                pass


def startup_enabled():
    if os.name != "nt":
        return False
    import winreg
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_KEY) as key:
            return isinstance(winreg.QueryValueEx(key, RUN_NAME)[0], str)
    except FileNotFoundError:
        return False
