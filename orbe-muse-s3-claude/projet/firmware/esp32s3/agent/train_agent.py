"""Train the on-board Orbe agent from the teacher's labels (teacher.py) and export it to C.

Model: a tiny tool-calling language model. A minGRU (Feng et al. 2024: gates depend on the
input only, h_t = (1-z)*h_{t-1} + z*h~) reads the situation (20 numbers) added to each token
embedding and writes the tool call token by token:  <bos> orb.cells= 50 <end>  or  <bos> rien <end>.
Decoding follows the tools' grammar, so the board can only ever emit a valid command.

Baselines on the same held-out files (split by log file, never by window):
  always-nothing, the reflex rule (what gov.h does on its own), and a logistic regression.
The agent is kept only if it beats them; otherwise the negative result is written down.

  py -3.12 train_agent.py labels.jsonl                  train, report, export agent_weights.h
  py -3.12 train_agent.py labels.jsonl --check          + C parity test (gcc)
"""
import argparse, json, math, random, subprocess, sys
from pathlib import Path
import numpy as np, torch, torch.nn as nn

ACTIONS = ["rien", "orb.cells=25", "orb.cells=50", "orb.cells=100", "orb.cells=auto",
           "orb.gov=lean", "orb.gov=normal", "orb.gov=auto"]
VOCAB = ["<bos>", "<end>", "rien", "orb.cells=", "orb.gov=", "25", "50", "100", "auto", "lean", "normal"]
NEXT = {0: [2, 3, 4], 2: [1], 3: [5, 6, 7, 8], 4: [9, 10, 8], 5: [1], 6: [1], 7: [1], 8: [1], 9: [1], 10: [1]}

def tokens(a):
    s = ACTIONS[a]
    if s == "rien": return [0, 2, 1]
    head, val = s.split("=")
    return [0, VOCAB.index(head + "="), VOCAB.index(val), 1]

def action_of(toks):
    if toks[1] == 2: return 0
    return ACTIONS.index(VOCAB[toks[1]] + VOCAB[toks[2]])

# Situation -> 20 numbers in ~0..1, same scales in agent_infer.h (ORBA_SCALE).
FEAT = [("blk_min", 64), ("blk_moy", 64), ("blk_tendance", 16), ("int_min", 64), ("int_moy", 64),
        ("min_depuis_boot", 64), ("psram_moy", 8192), ("wifi", 1), ("rssi", -100), ("mode_muse", 8),
        ("paquets_in", 500), ("paquets_out", 500), ("lat_moy", 200), ("lat_max", 400),
        ("cout_moy_us", 20000), ("cout_max_us", 100000)]
NF = len(FEAT) + 4

def features(s, level):
    x = [float(s[k]) / d for k, d in FEAT]
    return x + [1.0 if level == i else 0.0 for i in range(4)]

def reflex(s, level):
    """What gov.h does alone: tight -> one level down, margin -> back up. Expressed as tools."""
    tight = s["blk_min"] < 12 or s["int_min"] < 24 or s["lat_max"] > 150
    if tight: return [5, 2, 1, 1][level]            # lean, 50, 25, (already 25: 25)
    return [0, 7, 3, 2][level] if level else 0      # margin: auto / 100 / 50, else nothing


class MinGRU(nn.Module):
    def __init__(self, h=32):
        super().__init__()
        self.emb = nn.Embedding(len(VOCAB), h)
        self.ctx = nn.Linear(NF, h)
        self.z = nn.Linear(h, h)
        self.c = nn.Linear(h, h)
        self.out = nn.Linear(h, len(VOCAB))
        self.h = h

    def forward(self, x, toks):                      # x (B,NF), toks (B,T) -> logits (B,T,V)
        u = self.emb(toks) + self.ctx(x)[:, None, :]
        z, c = torch.sigmoid(self.z(u)), self.c(u)
        h, outs = torch.zeros(x.shape[0], self.h), []
        for t in range(toks.shape[1]):
            h = (1 - z[:, t]) * h + z[:, t] * c[:, t]
            outs.append(self.out(torch.tanh(h)))
        return torch.stack(outs, 1)

    @torch.no_grad()
    def decide(self, x):
        toks = [0]
        while toks[-1] != 1 and len(toks) < 4:
            lg = self.forward(x[None], torch.tensor([toks]))[0, -1]
            allowed = NEXT[toks[-1]]
            toks.append(max(allowed, key=lambda k: lg[k].item()))
        return action_of(toks)


def load(path):
    rows = [json.loads(l) for l in open(path, encoding="utf-8") if l.strip()]
    files = sorted({r["file"] for r in rows})
    random.Random(0).shuffle(files)
    test = set(files[: max(1, len(files) // 4)])
    tr = [r for r in rows if r["file"] not in test]
    te = [r for r in rows if r["file"] in test]
    return tr, te, files, test


def train(tr, h, steps, seed):
    torch.manual_seed(seed)
    m = MinGRU(h)
    X = torch.tensor([features(r["s"], r["level"]) for r in tr], dtype=torch.float32)
    seqs = [tokens(r["action"]) for r in tr]
    T = 4
    Y = torch.tensor([s + [1] * (T - len(s)) for s in seqs])
    mask = torch.tensor([[1.0] * (len(s) - 1) + [0.0] * (T - len(s)) for s in seqs])
    opt = torch.optim.AdamW(m.parameters(), 3e-3, weight_decay=1e-4)
    for _ in range(steps):
        i = torch.randint(0, len(tr), (min(256, len(tr)),))
        lg = m(X[i], Y[i, :-1])
        loss = (nn.functional.cross_entropy(lg.reshape(-1, len(VOCAB)), Y[i, 1:].reshape(-1), reduction="none")
                * mask[i].reshape(-1)).sum() / mask[i].sum()
        opt.zero_grad(); loss.backward(); opt.step()
    return m


def score(pred, rows):
    acc = sum(p == r["action"] for p, r in zip(pred, rows)) / len(rows)
    shrink = {1, 2, 5}
    sh = [(p, r["action"]) for p, r in zip(pred, rows) if r["action"] in shrink]
    rec = sum(p in shrink for p, _ in sh) / len(sh) if sh else float("nan")
    return acc, rec


def logistic(tr, te):
    X = np.array([features(r["s"], r["level"]) for r in tr]); y = np.array([r["action"] for r in tr])
    W = np.zeros((NF + 1, len(ACTIONS)))
    Xb = np.hstack([X, np.ones((len(X), 1))])
    for _ in range(3000):
        p = np.exp(Xb @ W - (Xb @ W).max(1, keepdims=True)); p /= p.sum(1, keepdims=True)
        p[np.arange(len(y)), y] -= 1
        W -= 0.5 * (Xb.T @ p / len(y) + 1e-3 * W)
    Xt = np.hstack([np.array([features(r["s"], r["level"]) for r in te]), np.ones((len(te), 1))])
    return list((Xt @ W).argmax(1))


def export(m, path):
    sd = {k: v.detach().numpy().astype(np.float32) for k, v in m.state_dict().items()}
    f = lambda a: ",".join(f"{v:.8e}f" for v in a.ravel())
    lines = ["/* Generated by train_agent.py: the on-board Orbe agent (minGRU tool caller). */", "#pragma once",
             f"#define ORBA_H {m.h}", f"#define ORBA_NF {NF}", f"#define ORBA_V {len(VOCAB)}"]
    for k, v in sd.items():
        lines.append(f"static const float orba_{k.replace('.', '_')}[{v.size}] = {{{f(v)}}};")
    lines.append("static const float ORBA_SCALE[%d] = {%s};" % (len(FEAT), ",".join(f"{d}.f" for _, d in FEAT)))
    Path(path).write_text("\n".join(lines) + "\n", encoding="utf-8")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("labels")
    ap.add_argument("--hidden", type=int, default=32)
    ap.add_argument("--steps", type=int, default=3000)
    ap.add_argument("--check", action="store_true")
    a = ap.parse_args()
    tr, te, files, test = load(a.labels)
    print(f"labels: {len(tr)} train / {len(te)} test, {len(files)} log files ({len(test)} held out)")
    dist = np.bincount([r["action"] for r in tr + te], minlength=len(ACTIONS))
    print("teacher actions:", {ACTIONS[i]: int(n) for i, n in enumerate(dist) if n})
    res = {"toujours rien": score([0] * len(te), te),
           "réflexe gov.h": score([reflex(r["s"], r["level"]) for r in te], te),
           "logistique": score(logistic(tr, te), te)}
    for seed in range(3):
        m = train(tr, a.hidden, a.steps, seed)
        X = torch.tensor([features(r["s"], r["level"]) for r in te], dtype=torch.float32)
        res[f"minGRU h={a.hidden} graine {seed}"] = score([m.decide(x) for x in X], te)
    print(f"{'modèle':28} {'accord prof':>12} {'rappel réduire':>15}")
    for k, (acc, rec) in res.items():
        print(f"{k:28} {acc:12.3f} {rec:15.3f}")
    n = sum(p.numel() for p in m.parameters())
    print(f"minGRU: {n} paramètres, {4*n} octets en float32")
    here = Path(__file__).resolve().parent
    export(m, here / "agent_weights.h")
    print("exported agent_weights.h (last seed)")
    if a.check:
        X = torch.tensor([features(r["s"], r["level"]) for r in te[:200]], dtype=torch.float32)
        want = [m.decide(x) for x in X]
        src = ["#include <stdio.h>", '#include "agent_infer.h"', "int main(void){ int bad=0;",
               f"static const float X[{len(X)}][{NF}]={{" + ",".join("{" + ",".join(f"{v:.8e}f" for v in x) + "}" for x in X.tolist()) + "};",
               f"static const int W[{len(X)}]={{" + ",".join(map(str, want)) + "};",
               f"for(int i=0;i<{len(X)};i++) if(orba_decide(X[i])!=W[i]) bad++;",
               f'printf("parity: %d/%d differ\\n",bad,{len(X)}); return bad!=0; }}']
        (here / "check_agent.c").write_text("\n".join(src) + "\n", encoding="utf-8")
        exe = here / "check_agent.exe"
        r = subprocess.run(["gcc", "-std=c11", "-O2", "-Wall", "-Wextra", "-Werror", f"-I{here}",
                            str(here / "check_agent.c"), "-lm", "-o", str(exe)])
        sys.exit(r.returncode or subprocess.run([str(exe)]).returncode)


if __name__ == "__main__":
    main()
