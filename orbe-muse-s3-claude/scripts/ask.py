import sys, time, re, serial
port, cmds = sys.argv[1], sys.argv[2:]
s = serial.Serial(); s.port = port; s.baudrate = 115200; s.timeout = 0.2; s.dtr = False; s.rts = False; s.open()
time.sleep(0.3); s.reset_input_buffer()
for c in cmds:
    s.write((c + "\n").encode()); t = time.time(); buf = b""
    while time.time() - t < 2.5: buf += s.read(4096)
    for l in buf.decode("utf-8", "replace").splitlines():
        if l.startswith("@") or "avatar" in l or "Orbe" in l or "spykorbe" in l:
            l = re.sub(r"mgst_[A-Za-z0-9_-]+", "mgst_XXX", l)
            l = re.sub(r"([0-9a-fA-F]{2}:){5}[0-9a-fA-F]{2}", "MAC", l)
            print(c, "=>", l[:600])
s.close()
