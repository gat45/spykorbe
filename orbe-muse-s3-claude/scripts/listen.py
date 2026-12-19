import sys, time, re, serial
port, secs, out = sys.argv[1], float(sys.argv[2]), sys.argv[3]
s = serial.Serial(); s.port = port; s.baudrate = 115200; s.timeout = 0.2; s.dtr = False; s.rts = False; s.open()
buf = b""; t = time.time()
while time.time() - t < secs: buf += s.read(4096)
s.close()
txt = re.sub(r"mgst_[A-Za-z0-9_-]+", "mgst_XXX", buf.decode("utf-8", "replace"))
open(out, "w", encoding="utf-8").write(txt)
