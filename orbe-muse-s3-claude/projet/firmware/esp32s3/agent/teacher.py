"""Teacher for the on-board Orbe agent: Qwen (llama-server) labels real board situations.

Input: hwj lines (SD logs hwj/*.log, or console captures with 'hwj: ' lines), columns
  t_ms int blk min dma psram wifi rssi mode rx tx lat us   (hw_probe.h)
Each 10 s window becomes one situation (summary features, see features()). The current
governor level is not in the logs, so every window is asked at each of the 4 levels: the
decision depends on where the Orbe stands (25 cells with margin -> grow, 100 when tight -> shrink).

The teacher sees the numbers and calls ONE tool (or none). Output: JSONL with the raw summary,
the level, the action id and the teacher's short reason. Answers are cached by prompt (sha256),
so a rerun costs nothing.

  llama-server -m <qwen.gguf> --jinja -c 4096 --port 8080        (started by you)
  py -3.12 teacher.py --out labels.jsonl  <logs...>
"""
import argparse, glob, hashlib, json, os, sys, urllib.request

COLS = "t int blk min dma psram wifi rssi mode rx tx lat us".split()   # + batt_mv chg temp_c on newer lines (unused yet)
LEVELS = ["normal (100 neurones, 10 Hz, la population de 200 peut gagner)", "économe (100 neurones, 5 Hz)",
          "50 neurones, 5 Hz", "25 neurones, 5 Hz"]
# Action ids, shared with train_agent.py and agent_infer.h. 0 = do nothing.
ACTIONS = ["rien", "orb.cells=25", "orb.cells=50", "orb.cells=100", "orb.cells=auto",
           "orb.gov=lean", "orb.gov=normal", "orb.gov=auto"]

TOOLS = [
    {"type": "function", "function": {"name": "orb_set_cells",
        "description": "Fixer la taille de l'Orbe : 25, 50 ou 100 neurones, ou 'auto' (le gouverneur réflexe décide).",
        "parameters": {"type": "object", "properties": {"cells": {"type": "string", "enum": ["25", "50", "100", "auto"]}},
                       "required": ["cells"]}}},
    {"type": "function", "function": {"name": "orb_set_governor",
        "description": "'lean' = économe (100 neurones à 5 Hz), 'normal' = l'Orbe peut grandir, 'auto' = réflexes.",
        "parameters": {"type": "object", "properties": {"mode": {"type": "string", "enum": ["auto", "lean", "normal"]}},
                       "required": ["mode"]}}},
]
SYSTEM = ("Tu pilotes l'Orbe, un réseau de neurones à impulsions sur une carte ESP32-S3 qui fait aussi tourner "
          "l'assistant vocal Muse. Priorité absolue : que Muse ait assez de RAM interne et de processeur "
          "(plus grand bloc interne sous 12 Ko ou latence de l'Orbe au-dessus de 150 ms = danger). "
          "Quand il y a de la marge, l'Orbe peut grandir pour mieux prédire. Évite les changements inutiles : "
          "si la situation est stable et le niveau actuel convient, n'appelle aucun outil. "
          "Appelle au plus UN outil. Donne la raison en une phrase.")


def read_samples(path):
    rows = []
    with open(path, encoding="utf-8", errors="replace") as f:
        for line in f:
            if "hwj: " in line:
                line = line.split("hwj: ", 1)[1]
            parts = line.split()
            if len(parts) < 13:
                continue
            try:
                rows.append({c: int(v) for c, v in zip(COLS, parts[:13])})
            except ValueError:
                continue
    return rows


def windows(rows, span_ms=10000, step_ms=5000):
    if not rows:
        return
    start = rows[0]["t"]
    while True:
        w = [r for r in rows if start <= r["t"] < start + span_ms]
        if not w or w[-1]["t"] < start + span_ms * 0.6:
            break
        if len(w) >= 10:
            yield w
        start += step_ms


def summary(w):
    g = lambda k: [r[k] for r in w]
    mean = lambda v: sum(v) / len(v)
    return {"blk_min": min(g("blk")), "blk_moy": round(mean(g("blk")), 1), "blk_tendance": w[-1]["blk"] - w[0]["blk"],
            "int_min": min(g("int")), "int_moy": round(mean(g("int")), 1), "min_depuis_boot": w[-1]["min"],
            "psram_moy": round(mean(g("psram"))), "wifi": w[-1]["wifi"], "rssi": round(mean(g("rssi"))),
            "mode_muse": w[-1]["mode"], "paquets_in": sum(g("rx")), "paquets_out": sum(g("tx")),
            "lat_moy": round(mean(g("lat")), 1), "lat_max": max(g("lat")),
            "cout_moy_us": round(mean(g("us"))), "cout_max_us": max(g("us"))}


def ask(url, s, level, cache):
    user = ("Niveau actuel de l'Orbe : " + LEVELS[level] + ".\nMesures des 10 dernières secondes "
            "(Ko, dBm, ms, µs ; mode_muse : 0 veille, 1 repos, 2 écoute, 3 réflexion, 4 parole...) :\n"
            + json.dumps(s, ensure_ascii=False))
    key = hashlib.sha256((SYSTEM + user).encode()).hexdigest()
    if key in cache:
        return cache[key]
    body = json.dumps({"messages": [{"role": "system", "content": SYSTEM}, {"role": "user", "content": user}],
                       "tools": TOOLS, "temperature": 0, "max_tokens": 400}).encode()
    req = urllib.request.Request(url + "/v1/chat/completions", body, {"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=600) as r:
        msg = json.load(r)["choices"][0]["message"]
    action, calls = 0, msg.get("tool_calls") or []
    if calls:
        fn = calls[0]["function"]
        try:
            a = json.loads(fn.get("arguments") or "{}")
        except json.JSONDecodeError:
            a = {}
        cmd = ("orb.cells=" + str(a.get("cells"))) if fn["name"] == "orb_set_cells" else ("orb.gov=" + str(a.get("mode")))
        action = ACTIONS.index(cmd) if cmd in ACTIONS else -1
    out = {"action": action, "reason": (msg.get("content") or "").strip()[:300]}
    cache[key] = out
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("logs", nargs="+")
    ap.add_argument("--out", default="labels.jsonl")
    ap.add_argument("--url", default="http://127.0.0.1:8080")
    ap.add_argument("--cache", default="teacher_cache.json")
    a = ap.parse_args()
    cache = json.load(open(a.cache, encoding="utf-8")) if os.path.exists(a.cache) else {}
    files = sorted({p for g in a.logs for p in glob.glob(g)})
    n = bad = 0
    with open(a.out, "w", encoding="utf-8") as out:
        for path in files:
            for w in windows(read_samples(path)):
                s = summary(w)
                for level in range(4):
                    r = ask(a.url, s, level, cache)
                    if r["action"] < 0:
                        bad += 1
                        continue
                    out.write(json.dumps({"file": os.path.basename(path), "t": w[0]["t"], "level": level,
                                          "s": s, **r}, ensure_ascii=False) + "\n")
                    n += 1
                json.dump(cache, open(a.cache, "w", encoding="utf-8"))
            print(f"{os.path.basename(path)}: {n} labels so far", flush=True)
    print(f"done: {n} labels, {bad} invalid answers dropped -> {a.out}")


if __name__ == "__main__":
    sys.exit(main())
