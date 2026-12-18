import sys, time, re, serial
port, secs, out = sys.argv[1], float(sys.argv[2]), sys.argv[3]
mask = [(re.compile(r'([0-9a-fA-F]{2}[:-]){5}[0-9a-fA-F]{2}'), 'xx:xx:xx:xx:xx:xx'),
        (re.compile(r'[A-Za-z0-9_\-]{32,}'), '<masque>'),
        (re.compile(r'\b\d{1,3}\.\d{1,3}\.\d{1,3}\.\d{1,3}\b'), 'x.x.x.x')]
end = time.time() + secs; buf = b''
while time.time() < end:
    try:
        with serial.Serial(port, 115200, timeout=0.5) as s:
            s.dtr = False; s.rts = False
            while time.time() < end:
                buf += s.read(4096)
    except serial.SerialException:
        time.sleep(0.5)
txt = buf.decode('utf-8', 'replace')
for r, v in mask: txt = r.sub(v, txt)
open(out, 'w', encoding='utf-8').write(txt)
print(len(txt), 'chars')
