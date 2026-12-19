import serial,sys,time,re
dur=float(sys.argv[1]); out=open(sys.argv[2],"a",encoding="utf-8"); end=time.time()+dur
def op():
    s=serial.Serial(); s.port="COM16"; s.baudrate=115200; s.timeout=0.2; s.dtr=False; s.rts=False; s.open(); return s
s=None
while time.time()<end:
    try:
        if s is None: s=op(); out.write("\n=== port open %s\n"%time.strftime("%H:%M:%S"))
        b=s.read(4096)
        if b: out.write(re.sub(r"[A-Za-z0-9_\-]{32,}","<m>",b.decode("utf-8","replace"))); out.flush()
    except Exception as e:
        out.write("\n=== port lost %s %s\n"%(time.strftime("%H:%M:%S"),type(e).__name__)); out.flush()
        try: s.close()
        except: pass
        s=None; time.sleep(1)
