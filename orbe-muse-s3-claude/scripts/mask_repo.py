import os, re, sys
root = sys.argv[1]
mac = re.compile(r"\b([0-9a-fA-F]{2}[:-]){5}[0-9a-fA-F]{2}\b")
ip_priv = re.compile(r"\b(192\.168|10\.\d{1,3}|172\.(1[6-9]|2\d|3[01]))\.\d{1,3}\.\d{1,3}\b")
ip_any = re.compile(r"\b(?:(?:25[0-5]|2[0-4]\d|1?\d?\d)\.){3}(?:25[0-5]|2[0-4]\d|1?\d?\d)\b")
ssid = re.compile(r"(connected with |SSID[\"' :=]+)([^\s,\"']+)")
tok = re.compile(r"mgst_[A-Za-z0-9_-]+")
logdirs = ("build", "mesures", "resultats")
n = 0
for dp, _, fs in os.walk(root):
    if os.sep + ".git" in dp: continue
    for f in fs:
        p = os.path.join(dp, f)
        if os.path.getsize(p) > 8 << 20: continue
        try: s = open(p, encoding="utf-8").read()
        except Exception: continue
        rel = os.path.relpath(p, root)
        islog = rel.split(os.sep)[0] in logdirs or f.endswith((".txt", ".log")) or "logs" in rel.split(os.sep)
        t = tok.sub("mgst_XXX", s)
        t = mac.sub("MAC", t)
        t = (ip_any if islog else ip_priv).sub("IP", t)
        if islog: t = ssid.sub(lambda m: m.group(1) + "SSID", t)
        if t != s:
            open(p, "w", encoding="utf-8", newline="").write(t); n += 1
print("masked files:", n)
