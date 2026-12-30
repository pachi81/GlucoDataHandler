"""Single bridge worker for the desktop UI; no personal values in status events."""
import threading
import time
import bridge
from libre import LibreLinkUp


class Worker(threading.Thread):
    def __init__(self, config, emit, interval=300, retry=15):
        super().__init__(daemon=True, name="GlucoBoxWorker")
        self.config = config.validate()
        self.emit = emit
        self.interval = interval
        self.retry = retry
        self.stop_event = threading.Event()

    def stop(self):
        self.stop_event.set()

    def run(self):
        config = self.config
        client = None if config.demo else (LibreLinkUp(config.account,config.password,config.patient_id)
                if config.provider=="libre" else bridge.Dexcom(config.account, config.password, config.region))
        next_read = 0.0
        readings = []
        source_error = ""
        attempted = False
        self.emit("running", "Connexion en cours…")
        try:
            while not self.stop_event.is_set():
                if time.monotonic() >= next_read:
                    self.emit("running", "Lecture de la source…")
                    try:
                        readings = (bridge.demo_readings(int(time.time()*1000))
                                    if config.demo else client.readings())
                        source_error = ""
                    except bridge.SourceError as exc:
                        # Exception strings from bridge.SourceError are sanitized codes.
                        readings = []
                        source_error = str(exc)
                        self.emit("source_error", str(exc))
                    next_read = time.monotonic() + self.interval
                if self.stop_event.is_set():
                    break
                data = bridge.payload(readings, config.demo)
                data["provider"]="demo" if config.demo else config.provider
                if source_error:
                    data.update(status="error", latest=None, history=[], delta=None)
                attempted = True
                try:
                    bridge.push(config.port, data, config.demo)
                    if data["status"] == "ok":
                        self.emit("ok", time.strftime("%H:%M:%S"))
                    elif source_error:
                        self.emit("source_error", source_error if config.provider=="libre" else "Source indisponible")
                    else:
                        self.emit("stale", "Aucune mesure récente")
                    delay = max(0.1, next_read-time.monotonic())
                except bridge.SourceError as exc:
                    self.emit("phonebox_error", str(exc))
                    # Do not re-poll Dexcom on every local push retry.
                    delay = min(self.retry, max(0.1, next_read-time.monotonic()))
                self.stop_event.wait(delay)
        except Exception:
            self.emit("internal_error", "Erreur interne. Relancez le programme.")
        finally:
            # Remove live data from the panel promptly at a normal stop. Failure
            # is harmless: the last push expires and the widget checks age.
            if attempted and self.stop_event.is_set():
                try:
                    bridge.push(config.port, {"schema":1,"demo":config.demo,"status":"stopped",
                                "latest":None,"history":[],"delta":None,"provider":"demo" if config.demo else config.provider}, config.demo)
                except bridge.SourceError:
                    pass
            self.emit("stopped", "Arrêté")
