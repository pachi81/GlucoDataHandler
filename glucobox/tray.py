"""Windows notification-area icon; all UI callbacks go through the Tk queue."""
from pathlib import Path
import threading

ICON_PATH=Path(__file__).resolve().parent/"phonebox"/"glucobox"/"icon.png"


class Tray:
    def __init__(self, emit):
        self.emit=emit
        self.icon=None
        self.thread=None
        self.closing=threading.Event()

    def start(self):
        try:
            import pystray
            from PIL import Image
            with Image.open(ICON_PATH) as source:
                image=source.convert("RGBA")
            self.icon=pystray.Icon("GlucoBox",image,"GlucoBox",
                pystray.Menu(pystray.MenuItem("Ouvrir GlucoBox",lambda *_: self.emit("tray_open",""),default=True),
                             pystray.MenuItem("Quitter",lambda *_: self.emit("tray_quit",""))))
            self.thread=threading.Thread(target=self._run,daemon=True,name="GlucoBoxTray")
            self.thread.start()
        except Exception:
            self.emit("tray_error","")

    def _run(self):
        def setup(icon):
            try:
                if self.closing.is_set():
                    icon.stop()
                    return
                icon.visible=True
                self.emit("tray_ready","")
            except Exception:
                self.emit("tray_error","")
        try:
            self.icon.run(setup=setup)
        except Exception:
            self.emit("tray_error","")
        finally:
            if not self.closing.is_set():
                self.emit("tray_error","")

    def stop(self):
        self.closing.set()
        if self.icon is not None:
            try:
                self.icon.stop()
            except Exception:
                pass
