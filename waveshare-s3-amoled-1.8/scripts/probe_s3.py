import struct, sys, os, re
d = sys.argv[1]
p0 = open(os.path.join(d, "part00.bin"), "rb").read()
# Partition table at 0x8000
print("== partitions")
parts = []
for i in range(0x8000, 0x8C00, 32):
    e = p0[i:i+32]
    if e[:2] != b"\xaa\x50":
        break
    t, st, off, size = e[2], e[3], *struct.unpack("<II", e[4:12])
    name = e[12:28].split(b"\0")[0].decode(errors="replace")
    parts.append((name, t, st, off, size))
    print(f"{name:16} type={t} sub={st:#04x} off={off:#08x} size={size//1024}K")

def read(off, n):
    out = b""
    while n > 0:
        idx, o = divmod(off, 0x100000)
        fn = os.path.join(d, f"part{idx:02d}.bin")
        if not os.path.exists(fn):
            return None
        chunk = open(fn, "rb").read()[o:o+n]
        out += chunk; off += len(chunk); n -= len(chunk)
    return out

print("== apps")
for name, t, st, off, size in parts:
    if t != 0:
        continue
    h = read(off, 0x200)
    if h is None:
        print(name, "not read"); continue
    if h[0] != 0xE9:
        print(name, "empty"); continue
    # esp_app_desc_t after image header(24) + first segment header(8)
    desc = h[32:32+256]
    magic, sec, _, ver, proj, tm, dt, idf = struct.unpack("<II8s32s32s16s16s32s", desc[:144])
    s = lambda b: b.split(b"\0")[0].decode(errors="replace")
    print(f"{name}: magic={magic:#x} version={s(ver)} project={s(proj)} built={s(dt)} {s(tm)} idf={s(idf)}")
otad = [p for p in parts if p[1] == 1 and p[2] == 0]
if otad:
    b = read(otad[0][3], 0x2000)
    if b:
        print("otadata seq:", struct.unpack("<I", b[0:4])[0], struct.unpack("<I", b[0x1000:0x1004])[0])
# board hints in first app
print("== hints")
txt = b""
for i in range(1, 6):
    fn = os.path.join(d, f"part{i:02d}.bin")
    if os.path.exists(fn):
        txt += open(fn, "rb").read()
keys = rb"(?i)(sdkconfig\.muse[\w\-]*|CONFIG_MUSE_BOARD_\w+|board[_ ]?name[^\0]{0,40}|waveshare[^\0]{0,40}|lilygo[^\0]{0,40}|freenove[^\0]{0,40}|m5stack[^\0]{0,40}|sd ?card[^\0]{0,30}|sdmmc[^\0]{0,30}|camera[^\0]{0,30}|ov2640|ov5640|st7789|ili9341|gc9a01|sh8601|co5300|es8311|es7210)"
seen = set()
for m in re.finditer(keys, txt):
    v = m.group(0)[:60].decode(errors="replace")
    if v.lower() not in seen:
        seen.add(v.lower())
        print(v)
    if len(seen) > 40:
        break
