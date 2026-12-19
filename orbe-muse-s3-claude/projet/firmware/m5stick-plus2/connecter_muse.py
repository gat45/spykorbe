"""Local setup assistant for the Muse StickC Plus2. No PC-side token storage."""
import json
import re
import sys
import time
import webbrowser
import tkinter as tk
from tkinter import ttk, messagebox
import serial
from serial.tools import list_ports

BOARD = "M5Stack StickC Plus2"
PORTAL = "https://gadgets.muse.ai/settings/sdk-tokens"
FORMAT = re.compile(r"mgst_[A-Za-z0-9_-]{42}[AEIMQUYcgkosw048]")

def receive(s, prefix, timeout):
    end = time.monotonic() + timeout
    while time.monotonic() < end:
        line = s.readline(1600)
        if line.startswith(prefix):
            return line[len(prefix):].strip()
    raise TimeoutError

def read_status(s):
    s.reset_input_buffer()
    s.write(b">status\n")
    result = json.loads(receive(s, b"@status ", 3))
    if result.get("board") != BOARD:
        raise ValueError
    return result["device"]

def send_token(s, key, expected):
    if not FORMAT.fullmatch(key):
        raise ValueError
    device = read_status(s)
    if device["name"] != expected or device["link"]["paired"]:
        raise ValueError
    s.write(b">sdk_token=" + key.encode("ascii") + b"\n")
    return receive(s, b"@sdk_token ", 5) == b"ok"

def open_stick():
    candidates = [p for p in list_ports.comports() if (p.vid,p.pid)==(0x1a86,0x55d4)]
    if len(candidates)!=1:
        raise OSError
    s=serial.Serial(None,115200,timeout=.25,write_timeout=2)
    s.dtr=s.rts=False
    s.port=candidates[0].device
    s.open()
    return s

def describe(d):
    if not all(k in d for k in ("name","link","wifi")):
        return "Plus2 • statut réseau indisponible sur ce profil USB"
    return (f"{d['name']}   •   Wi-Fi {d['wifi']['state']}\n"
            f"Muse   {d['link']['state']}   •   Appairé   {'oui' if d['link']['paired'] else 'non'}")

def main():
    root=tk.Tk()
    root.title("SPYKORBE  |  Connexion Muse")
    root.resizable(False,False)
    box=ttk.Frame(root,padding=22)
    box.pack()
    status=tk.StringVar(value="Lecture du M5…")
    note=tk.StringVar()
    selected=None
    def label(value,**style):
        ttk.Label(box,text=value,wraplength=460,justify="left",**style).pack(anchor="w",pady=5)
    def refresh():
        nonlocal selected
        selected=None
        try:
            with open_stick() as port:
                d=read_status(port)
            status.set(describe(d))
            if not d["link"]["paired"]:
                selected=d["name"]
        except (OSError,ValueError,KeyError):
            status.set("Vérifie le câble USB et ferme les autres moniteurs série.")
        submit.configure(state="normal" if selected else "disabled")
    def save():
        key=entry.get().strip()
        entry.delete(0,tk.END)
        if not FORMAT.fullmatch(key):
            note.set("Format invalide. Copie le jeton SDK complet depuis Muse.")
            return
        if not selected or not messagebox.askokcancel("Configuration USB",
            f"Enregistrer le jeton SDK sur {selected} et redémarrer ce M5 ?\n"
            "Cette opération remplace son éventuel jeton précédent."):
            return
        try:
            with open_stick() as port:
                ok=send_token(port,key,selected)
            if ok:
                note.set("Jeton enregistré. Après le redémarrage, continue sur le téléphone.")
                submit.configure(state="disabled")
                root.after(5500,refresh)
            else:
                note.set("Le M5 a refusé le jeton. Vérifie sa provenance.")
        except (OSError,ValueError,KeyError):
            note.set("Confirmation non reçue. Actualise l’état avant de réessayer.")
    label("M5StickC Plus2",font=("Segoe UI",16,"bold"))
    ttk.Label(box,textvariable=status).pack(anchor="w",pady=5)
    ttk.Button(box,text="Actualiser l’état USB",command=refresh).pack(anchor="w")
    label("1. Crée un jeton SDK sur le portail officiel de Muse.")
    ttk.Button(box,text="Ouvrir le portail Muse",command=lambda:webbrowser.open(PORTAL)).pack(anchor="w")
    label("2. Colle le jeton ici. Il sera envoyé par USB au M5. Le programme ne l’écrit pas sur le PC.")
    entry=ttk.Entry(box,width=57,show="•",exportselection=False)
    entry.pack(fill="x",pady=6)
    submit=ttk.Button(box,text="Enregistrer sur le M5",command=save,state="disabled")
    submit.pack(anchor="w")
    ttk.Label(box,textvariable=note,wraplength=460,foreground="#005d6e").pack(anchor="w",pady=5)
    label("3. Sur le téléphone, active le Bluetooth et ouvre Muse. Dans Settings → Devices → Developer mode, active Allow community devices. Reviens à Devices, touche + et sélectionne le nom affiché ci-dessus.")
    label("4. Suis la demande de confirmation sur l’écran du M5 et sélectionne un réseau Wi-Fi 2,4 GHz. Actualise ensuite l’état USB.")
    root.after(100,refresh)
    root.mainloop()

if __name__=="__main__":
    if "--status" in sys.argv:
        with open_stick() as port:
            print(describe(read_status(port)))
    else:
        main()
