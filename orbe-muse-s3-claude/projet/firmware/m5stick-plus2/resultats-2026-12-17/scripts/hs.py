import serial,sys,time,re
s=serial.Serial(); s.port="COM16"; s.baudrate=115200; s.timeout=0.2; s.dtr=False; s.rts=False; s.open()
cmd=sys.argv[1]; dur=float(sys.argv[2]); s.reset_input_buffer()
s.write((cmd).encode()); end=time.time()+dur; buf=b""
while time.time()<end: buf+=s.read(4096)
s.close()
for l in buf.decode("utf-8","replace").splitlines():
    if "heartbeat" not in l:
        print(re.sub(r"[A-Za-z0-9_\-]{32,}","<masqué>",l)[:170])
