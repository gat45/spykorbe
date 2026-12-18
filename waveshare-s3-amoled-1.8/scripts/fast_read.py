"""Read 1 MB parts in one esptool session: 64 KB reads, 1 KB fallback, reconnect only after a failure."""
import sys, os, esptool
port, outdir, parts = sys.argv[1], sys.argv[2], [int(x) for x in sys.argv[3:]]

def connect():
    esp = esptool.cmds.detect_chip(port, 115200)
    esp = esp.run_stub()
    return esp

esp = connect()
def read(off, n):
    global esp
    for attempt in range(4):
        try:
            return esp.read_flash(off, n)
        except Exception as e:
            try: esp._port.close()
            except Exception: pass
            esp = connect()
    return None

for i in parts:
    buf = bytearray()
    for b in range(i * 0x100000, (i + 1) * 0x100000, 0x10000):
        data = read(b, 0x10000)
        if data is None:
            data = bytearray()
            for s in range(b, b + 0x10000, 0x400):
                d = read(s, 0x400)
                if d is None:
                    sys.exit(f"illisible {s:#x}")
                data += d
        buf += data
    open(os.path.join(outdir, f"part{i:02d}.bin"), "wb").write(buf)
    print(f"part{i:02d} OK", flush=True)
esp.hard_reset()
