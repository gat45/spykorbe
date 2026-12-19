import serial, time, sys, re
s = serial.Serial('COM16', 115200, timeout=0.2)
s.dtr = False; s.rts = True; time.sleep(0.1); s.rts = False
end = time.time() + float(sys.argv[1]); buf = b''
while time.time() < end:
    buf += s.read(4096)
txt = buf.decode('utf-8', 'replace')
# no secrets: mask long hex/base64 tokens
txt = re.sub(r'[A-Za-z0-9+/=_-]{32,}', '<masqué>', txt)
open(sys.argv[2], 'w', encoding='utf-8').write(txt)
