"""M3-BT and M4.x console for an already provisioned StickC Plus2."""
import re
import sys
from serial import SerialException
import time
from connecter_muse import open_stick, read_status

def command(port, key, seconds):
    if key not in list("sbhmpx0123456789"):
        raise ValueError("Commande inconnue")
    port.write(f">headset={key}\n".encode())
    until=time.monotonic()+seconds
    ready=False
    while time.monotonic()<until:
        raw=port.readline(1200).decode(errors="ignore")
        line=re.sub(r"\x1b\[[\d;]*m","",raw)
        if "orbe_hfp: " in line:
            print(line.split("orbe_hfp: ",1)[1].strip(), flush=True)
        if "headset: " in line:
            msg=line.split("headset: ",1)[1].strip()
            print(msg,flush=True)
            if "ready=1" in msg:
                ready=True
                if key in ("s","b"):
                    port.write(f">headset={key}\n".encode())
            if "scan done" in msg:
                break
        elif any(s in line for s in ["Guru Meditation","abort()","assert failed"]):
            raise RuntimeError("Défaut du firmware")
    return ready

def main():
    with open_stick() as port:
        status=read_status(port)
        if "link" in status and "wifi" in status:
            print("Muse",status['link']['state'],"Wi-Fi",status['wifi']['state'],flush=True)
        else:
            print("M3-BT • état réseau indisponible par la console USB",flush=True)
        if sys.argv[1:]==["watch"]:
            # Initial counters, live protocol messages and final counters.
            command(port,"m",60)
            command(port,"m",2)
        elif len(sys.argv)>1:
            for key in sys.argv[1:]:
                command(port,key,15 if key=="s" else 12 if key.isdigit() else 4)
        else:
            print("Mode appairage du casque requis. Démarrer à faible volume.")
            while True:
                k=input("s recherche, b appareils mémorisés (M4.1), chiffre connexion, h micro HFP (M4), p voix A2DP, m état, x déconnexion, q quitter > ").strip()
                if k=="q":
                    break
                if k in list("sbhmpx0123456789"):
                    command(port,k,15 if k=="s" else 12 if k.isdigit() else 4)

if __name__=="__main__":
    try:
        main()
    except SerialException:
        sys.exit("Liaison USB indisponible. Rebrancher le Plus2 et vérifier le port avant de réessayer.")
