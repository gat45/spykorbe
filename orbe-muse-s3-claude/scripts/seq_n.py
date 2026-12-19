"""Passive capture with console commands at set times, no reset (dtr/rts off). Masks tokens and MACs.
Usage: seq_n.py PORT OUT  then pairs of  SECONDS COMMAND  ('-' = no command, only wait)."""
import sys, time, re, serial
port, out, plan = sys.argv[1], sys.argv[2], sys.argv[3:]
s = serial.Serial(); s.port = port; s.baudrate = 115200; s.timeout = 0.2; s.dtr = False; s.rts = False; s.open()
f = open(out, "w", encoding="utf-8")
def pump(secs):
    end = time.time() + secs; buf = b""
    while time.time() < end:
        buf += s.read(4096)
        *lines, buf = buf.split(b"\n")
        for l in lines:
            l = l.decode("utf-8", "replace").rstrip()
            l = re.sub(r"mgst_[A-Za-z0-9_-]+", "mgst_XXX", l)
            l = re.sub(r"([0-9a-fA-F]{2}:){5}[0-9a-fA-F]{2}", "MAC", l)
            f.write(l + "\n")
for i in range(0, len(plan), 2):
    secs, cmd = float(plan[i]), plan[i + 1]
    if cmd != "-":
        s.write((cmd + "\n").encode()); f.write(f"### sent {cmd}\n")
    pump(secs)
f.close(); s.close()
