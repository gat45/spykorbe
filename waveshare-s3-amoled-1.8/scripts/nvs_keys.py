"""List NVS namespaces/keys and entry types only. Never prints values."""
import struct, sys, os
d = sys.argv[1]
blob = open(os.path.join(d, "part00.bin"), "rb").read() + open(os.path.join(d, "part01.bin"), "rb").read()
TYPES = {0x01:"u8",0x11:"i8",0x02:"u16",0x12:"i16",0x04:"u32",0x14:"i32",0x08:"u64",0x18:"i64",0x21:"str",0x41:"blob",0x42:"blob_data",0x48:"blob_idx"}
for pname, start, size in (("nvsfactory", 0x9000, 0x32000), ("nvs", 0x3B000, 0xD2000)):
    ns = {}
    keys = []
    for page in range(start, start + size, 0x1000):
        hdr = blob[page:page+32]
        state = struct.unpack("<I", hdr[0:4])[0]
        if state == 0xFFFFFFFF:
            continue
        bitmap = blob[page+32:page+64]
        i = 0
        while i < 126:
            st = (bitmap[i // 4] >> ((i % 4) * 2)) & 3
            e = blob[page+64+i*32: page+64+(i+1)*32]
            if st != 2:  # 2 = written
                i += 1; continue
            nsi, typ, span = e[0], e[1], max(e[2], 1)
            key = e[8:24].split(b"\0")[0].decode(errors="replace")
            if nsi == 0 and typ == 0x01:
                ns[e[24]] = key
            else:
                size_hint = struct.unpack("<H", e[24:26])[0] if typ in (0x21, 0x42, 0x41) else ""
                keys.append((nsi, key, TYPES.get(typ, hex(typ)), size_hint))
            i += span
    print(f"== {pname}: {len(keys)} entries")
    seen = set()
    for nsi, key, t, sz in keys:
        k = (nsi, key)
        if k in seen: continue
        seen.add(k)
        print(f"  {ns.get(nsi, nsi)}.{key} [{t}{' '+str(sz)+'B' if sz != '' else ''}]")
