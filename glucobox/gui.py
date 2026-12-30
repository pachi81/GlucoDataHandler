"""GlucoBox Windows desktop companion. Run from a stable local folder."""
import argparse
import ctypes
from ctypes import wintypes
from pathlib import Path
import queue
import tkinter as tk
from tkinter import ttk, messagebox
import os

from settings import (Config, SettingsError, load_config, save_config, configure_startup,
                      startup_enabled)
from runner import Worker

VERSION = "0.2.0-alpha"


class Instance:
    """One desktop GUI per Windows logon session."""
    def __init__(self):
        self.handle = None
        self.kernel = None
        if os.name == "nt":
            self.kernel = ctypes.WinDLL("kernel32", use_last_error=True)
            self.kernel.CreateMutexW.argtypes = [ctypes.c_void_p, wintypes.BOOL, wintypes.LPCWSTR]
            self.kernel.CreateMutexW.restype = wintypes.HANDLE
            self.kernel.CloseHandle.argtypes = [wintypes.HANDLE]
            self.kernel.CloseHandle.restype = wintypes.BOOL
            self.handle = self.kernel.CreateMutexW(None, False, r"Local\GlucoBoxDesktopV1")
            error = ctypes.get_last_error()
            if not self.handle:
                raise SettingsError("Impossible de verrouiller l'instance GlucoBox.")
            if error == 183:
                self.kernel.CloseHandle(self.handle)
                self.handle = None
                raise SettingsError("GlucoBox est déjà ouvert. Vérifiez la barre des tâches.")

    def close(self):
        if self.handle:
            self.kernel.CloseHandle(self.handle)
            self.handle = None


class Window:
    def __init__(self, root, auto=False):
        self.root = root
        self.worker = None
        self.events = queue.Queue()
        self.closing = False
        self.config_error = False
        try:
            config = load_config()
            auto_enabled = startup_enabled()
        except (SettingsError, OSError):
            config = Config()
            auto_enabled = False
            self.config_error = True
        root.title("GlucoBox — " + VERSION)
        root.minsize(475, 390)
        root.geometry("530x455")
        root.protocol("WM_DELETE_WINDOW", self.close)
        self.mode = tk.StringVar(value="demo" if config.demo else "live")
        self.region = tk.StringVar(value=config.region)
        self.port = tk.StringVar(value=str(config.port))
        self.account = tk.StringVar(value=config.account)
        self.password = tk.StringVar(value=config.password)
        self.remember = tk.BooleanVar(value=config.remember)
        self.auto = tk.BooleanVar(value=auto_enabled)
        self.show_password = tk.BooleanVar(value=False)
        self.status = tk.StringVar(value="Prêt")
        self.detail = tk.StringVar(value="Choisissez la source, puis démarrez le connecteur.")
        self.render()
        if self.config_error:
            self.status.set("Paramètres à reconfigurer")
            self.detail.set("Les paramètres sont illisibles. Saisissez les informations à nouveau avant de démarrer.")
        self.update_fields()
        root.after(100, self.drain)
        if auto and not self.config_error and config.auto_start and auto_enabled:
            try:
                config.validate()
            except SettingsError:
                self.status.set("Démarrage automatique suspendu")
            else:
                root.after(300, lambda: self.start(automatic=True))

    def render(self):
        page = ttk.Frame(self.root, padding=18)
        page.pack(fill="both", expand=True)
        page.columnconfigure(1, weight=1)
        ttk.Label(page, text="GlucoBox", font=("Segoe UI", 22, "bold")).grid(row=0,column=0,columnspan=3,sticky="w")
        ttk.Label(page, text="Affichage complémentaire • ne remplace pas Dexcom Follow",
                  wraplength=480).grid(row=1,column=0,columnspan=3,sticky="w",pady=(0,12))
        ttk.Label(page, text="Source").grid(row=2,column=0,sticky="w",pady=4)
        mode_frame = ttk.Frame(page)
        mode_frame.grid(row=2,column=1,columnspan=2,sticky="w")
        self.demo_radio = ttk.Radiobutton(mode_frame, text="Démo", value="demo", variable=self.mode, command=self.update_fields)
        self.live_radio = ttk.Radiobutton(mode_frame, text="Dexcom Share", value="live", variable=self.mode, command=self.update_fields)
        self.demo_radio.pack(side="left",padx=(0,12))
        self.live_radio.pack(side="left")
        ttk.Label(page,text="Région").grid(row=3,column=0,sticky="w",pady=4)
        self.region_field = ttk.Combobox(page,values=("eu","us","jp"),state="readonly",textvariable=self.region,width=12)
        self.region_field.grid(row=3,column=1,sticky="w")
        ttk.Label(page,text="Compte Dexcom").grid(row=4,column=0,sticky="w",pady=4)
        self.account_field = ttk.Entry(page,textvariable=self.account)
        self.account_field.grid(row=4,column=1,columnspan=2,sticky="ew",pady=4)
        ttk.Label(page,text="Mot de passe").grid(row=5,column=0,sticky="w",pady=4)
        self.password_field = ttk.Entry(page,textvariable=self.password,show="•")
        self.password_field.grid(row=5,column=1,sticky="ew",pady=4)
        self.show_field = ttk.Checkbutton(page,text="Afficher",variable=self.show_password,command=self.toggle_password)
        self.show_field.grid(row=5,column=2,sticky="w",padx=(5,0))
        ttk.Label(page,text="Port PhoneBox").grid(row=6,column=0,sticky="w",pady=4)
        self.port_field = ttk.Entry(page,textvariable=self.port,width=10)
        self.port_field.grid(row=6,column=1,sticky="w")
        self.remember_field = ttk.Checkbutton(page,text="Mémoriser les identifiants (chiffrement Windows)",variable=self.remember,command=self.update_fields)
        self.remember_field.grid(row=7,column=0,columnspan=3,sticky="w",pady=(8,2))
        self.auto_field = ttk.Checkbutton(page,text="Démarrer automatiquement à l’ouverture de session",variable=self.auto)
        self.auto_field.grid(row=8,column=0,columnspan=3,sticky="w")
        ttk.Label(page,textvariable=self.status,font=("Segoe UI",11,"bold")).grid(row=9,column=0,columnspan=3,sticky="w",pady=(14,1))
        ttk.Label(page,textvariable=self.detail,wraplength=475).grid(row=10,column=0,columnspan=3,sticky="w")
        ttk.Separator(page).grid(row=11,column=0,columnspan=3,sticky="ew",pady=12)
        buttons = ttk.Frame(page)
        buttons.grid(row=12,column=0,columnspan=3,sticky="ew")
        self.start_button = ttk.Button(buttons,text="Enregistrer et démarrer",command=self.start)
        self.start_button.pack(side="left")
        self.stop_button = ttk.Button(buttons,text="Arrêter",command=self.stop,state="disabled")
        self.stop_button.pack(side="left",padx=6)
        self.save_button = ttk.Button(buttons,text="Enregistrer",command=self.save_only)
        self.save_button.pack(side="left")
        self.fields = [self.account_field,self.password_field,self.remember_field,self.show_field]
        self.controls = [self.demo_radio,self.live_radio,self.port_field,self.auto_field]

    def toggle_password(self):
        self.password_field.configure(show="" if self.show_password.get() else "•")

    def update_fields(self):
        running = self.worker is not None and self.worker.is_alive()
        live = self.mode.get()=="live" and not running
        for field in self.fields:
            field.configure(state="normal" if live else "disabled")
        self.region_field.configure(state="readonly" if live else "disabled")
        for field in self.controls:
            field.configure(state="disabled" if running else "normal")
        self.start_button.configure(state="disabled" if running else "normal")
        self.save_button.configure(state="disabled" if running else "normal")
        self.stop_button.configure(state="normal" if running else "disabled")

    def collect(self):
        try:
            port = int(self.port.get())
        except ValueError:
            raise SettingsError("Port PhoneBox invalide.")
        return Config(self.mode.get()=="demo", self.region.get(), port, self.account.get().strip(),
                      self.password.get(), self.remember.get(), self.auto.get()).validate()

    def persist(self):
        config = self.collect()
        # Save before registering autostart. If the second operation fails,
        # report it; no hidden fallback or success claim.
        save_config(config)
        configure_startup(config.auto_start, Path(__file__).resolve())
        return config

    def save_only(self):
        try:
            self.persist()
            self.status.set("Paramètres enregistrés")
            self.detail.set("Le lancement automatique dépend de l’option sélectionnée.")
        except (SettingsError,OSError) as exc:
            messagebox.showerror("GlucoBox",str(exc) if isinstance(exc,SettingsError) else "Impossible d’enregistrer les paramètres Windows.")

    def start(self, automatic=False):
        if self.worker is not None and self.worker.is_alive():
            return
        try:
            config = self.collect() if automatic else self.persist()
        except (SettingsError,OSError) as exc:
            self.status.set("Configuration à vérifier")
            self.detail.set(str(exc) if isinstance(exc,SettingsError) else "Impossible d’enregistrer les paramètres Windows.")
            return
        self.worker = Worker(config,lambda kind,detail:self.events.put((kind,detail)))
        self.worker.start()
        self.update_fields()
        if automatic:
            self.root.iconify()

    def stop(self):
        if self.worker is not None and self.worker.is_alive():
            self.worker.stop()
            self.status.set("Arrêt en cours…")
            self.detail.set("Attente de la fin de la requête en cours.")
            self.stop_button.configure(state="disabled")

    def drain(self):
        if self.closing:
            return
        try:
            while True:
                kind, detail = self.events.get_nowait()
                if kind=="ok":
                    self.status.set("Connecté • "+("Démo" if self.mode.get()=="demo" else "Dexcom"))
                    self.detail.set("Dernière transmission à PhoneBox : "+detail)
                elif kind=="source_error":
                    self.status.set("Source indisponible")
                    self.detail.set("Nouvelle tentative automatique dans quelques minutes.")
                elif kind=="phonebox_error":
                    self.status.set("PhoneBox indisponible")
                    self.detail.set("Vérifiez l’agent et le port local. Nouvelle tentative automatique.")
                elif kind=="stale":
                    self.status.set("Aucune mesure récente")
                    self.detail.set("Le widget masque la valeur ancienne.")
                elif kind=="stopped":
                    self.status.set("Arrêté")
                    self.detail.set("La transmission est arrêtée.")
                    self.root.after(100,self.update_fields)
                elif kind=="running":
                    self.status.set(detail)
                else:
                    self.status.set("Erreur interne")
                    self.detail.set(detail)
        except queue.Empty:
            pass
        self.root.after(150,self.drain)

    def close(self):
        if self.closing:
            if messagebox.askyesno("GlucoBox","Quitter immédiatement sans attendre la fin de la requête ? La dernière valeur peut rester visible jusqu’à son expiration."):
                self.root.destroy()
            return
        if self.worker is not None and self.worker.is_alive():
            if not messagebox.askyesno("GlucoBox","Fermer GlucoBox arrête la transmission. Vous pouvez aussi le réduire. Fermer ?"):
                return
            self.closing = True
            self.stop()
            self.root.after(150,self.wait_close)
            return
        self.closing = True
        self.root.destroy()

    def wait_close(self):
        if self.worker is not None and self.worker.is_alive():
            self.root.after(150,self.wait_close)
        else:
            self.root.destroy()


def main():
    parser = argparse.ArgumentParser(description="GlucoBox")
    parser.add_argument("--autostart",action="store_true")
    args = parser.parse_args()
    root = tk.Tk()
    if os.name != "nt":
        root.withdraw()
        messagebox.showerror("GlucoBox","Cette interface et la persistance sécurisée nécessitent Windows.")
        root.destroy()
        return
    try:
        instance = Instance()
    except SettingsError as exc:
        root.withdraw()
        messagebox.showinfo("GlucoBox",str(exc))
        root.destroy()
        return
    try:
        Window(root,auto=args.autostart)
        root.mainloop()
    finally:
        instance.close()


if __name__=="__main__":
    main()
