"""JEPA for the gadget's own hardware: learn to predict, in latent space, how its resources evolve.

JEPA (Assran et al. 2023, LeCun 2022): a context encoder embeds the recent past, a target
encoder (EMA copy, no gradient) embeds a window H steps later, and a predictor maps the
context embedding to the target embedding. The loss lives in latent space: no reconstruction
of raw values. VICReg variance/covariance terms keep the embedding from collapsing.

Usage:  py -3.12 jepa.py train  logs...  --out run/      (hb and hwj lines, see parse())
        py -3.12 jepa.py export run/ jepa_hw_weights.h
Evaluation is on held-out log files (never seen in training), against three baselines:
persistence (last value), ridge on the raw window, and the context embedding without the
predictor (identity). Negative results are reported as they come.
"""
import argparse, json, math, re, sys
from pathlib import Path
import numpy as np
import torch, torch.nn as nn, torch.nn.functional as F

# One feature vector per sample. hb: Muse heartbeat (every 5 s). hwj: s3 probe (10 Hz, hw_probe.h).
FEATS = ['int', 'blk', 'min', 'dma', 'psram', 'wifi', 'ws', 'ble', 'rx', 'tx', 'busy', 'us']
HB = re.compile(r'hb t=(\d+)s .*?wifi=(\w+) ws=(\w+) raw=\w+ ble=(\w+) int=(\d+)K/(\d+)K min=(\d+)K '
                r'dma=(\d+)K/\d+K psram=(\d+)K tun rx\+(\d+)/\d+B tx\+(\d+)/\d+B')
HWJ = re.compile(r'hwj: ([-0-9 ]+)$')   # t_ms int blk min dma psram wifi ws ble rx tx busy us


def parse(path):
    rows, src = [], None
    for line in Path(path).read_text(errors='replace').splitlines():
        m = HWJ.search(line)
        if m:
            v = [float(x) for x in m.group(1).split()]
            if len(v) >= 13:   # extra columns (battery, temperature) are ignored here
                rows.append(v[1:13]); src = 'hwj'
            continue
        m = HB.search(line)
        if m and src != 'hwj':
            t, wifi, ws, ble, i, b, mn, d, ps, rx, tx = m.groups()
            rows.append([float(i), float(b), float(mn), float(d), float(ps),
                         wifi == 'up', ws == 'up', ble != 'off', float(rx), float(tx), 0, 0])
    return np.array(rows, np.float32).reshape(-1, len(FEATS))


def windows(seqs, W, H):
    X, Y, R = [], [], []
    for s in seqs:
        for t in range(W - 1, len(s) - H):
            X.append(s[t - W + 1:t + 1]); Y.append(s[t + H - W + 1:t + H + 1])
            R.append(s[t + 1:t + H + 1])          # raw future, for probes only
    return (np.array(X), np.array(Y), np.array(R)) if X else (None, None, None)


class Enc(nn.Module):
    def __init__(s, W, Fn, D, Hd):
        super().__init__(); s.a = nn.Linear(W * Fn, Hd); s.b = nn.Linear(Hd, D)
    def forward(s, x): return s.b(F.gelu(s.a(x.flatten(1))))


class Pred(nn.Module):
    def __init__(s, D, Hd):
        super().__init__(); s.a = nn.Linear(D, Hd); s.b = nn.Linear(Hd, D)
    def forward(s, z): return z + s.b(F.gelu(s.a(z)))   # residual: identity is the start point


def vicreg(z):
    z = z - z.mean(0)
    std = torch.sqrt(z.var(0) + 1e-4)
    cov = (z.T @ z) / max(1, len(z) - 1)
    off = cov - torch.diag(torch.diag(cov))
    return F.relu(1 - std).mean(), (off ** 2).sum() / z.shape[1]


def ridge(A, y, lam=1e-2):
    A1 = np.c_[A, np.ones(len(A))]
    w = np.linalg.solve(A1.T @ A1 + lam * np.eye(A1.shape[1]), A1.T @ y)
    return lambda B: np.c_[B, np.ones(len(B))] @ w


def train(a):
    torch.manual_seed(a.seed); np.random.seed(a.seed)
    files = [Path(p) for p in a.logs]
    seqs = {f: parse(f) for f in files}
    seqs = {f: s for f, s in seqs.items() if len(s) >= a.W + a.H + 1}
    test = [f for f in seqs if any(k in f.name for k in a.test)]
    trainf = [f for f in seqs if f not in test]
    tr = np.concatenate([seqs[f] for f in trainf])
    mu, sd = tr.mean(0), tr.std(0) + 1e-3
    norm = lambda s: (s - mu) / sd
    Xtr, Ytr, Rtr = windows([norm(seqs[f]) for f in trainf], a.W, a.H)
    Xte, Yte, Rte = windows([norm(seqs[f]) for f in test], a.W, a.H)
    print(f'train {len(trainf)} logs {len(Xtr)} windows | test {len(test)} logs {len(Xte)} windows')
    Fn = len(FEATS)
    enc, pred = Enc(a.W, Fn, a.D, a.Hd), Pred(a.D, a.Hd)
    tgt = Enc(a.W, Fn, a.D, a.Hd); tgt.load_state_dict(enc.state_dict())
    for p in tgt.parameters(): p.requires_grad_(False)
    opt = torch.optim.AdamW(list(enc.parameters()) + list(pred.parameters()), lr=a.lr, weight_decay=1e-3)
    Xt, Yt = torch.tensor(Xtr), torch.tensor(Ytr)
    for step in range(a.steps):
        i = torch.randint(0, len(Xt), (min(a.batch, len(Xt)),))
        zc = enc(Xt[i]); zp = pred(zc)
        with torch.no_grad(): zt = tgt(Yt[i])
        lat = F.mse_loss(F.layer_norm(zp, (a.D,)), F.layer_norm(zt, (a.D,)))
        v, c = vicreg(zc)
        loss = lat + a.var * v + a.cov * c
        opt.zero_grad(); loss.backward(); opt.step()
        tau = 1 - (1 - a.ema) * (math.cos(math.pi * step / a.steps) + 1) / 2
        with torch.no_grad():
            for pt, pe in zip(tgt.parameters(), enc.parameters()): pt.mul_(tau).add_(pe, alpha=1 - tau)
        if step % max(1, a.steps // 5) == 0 or step == a.steps - 1:
            print(f'step {step} latent {lat.item():.4f} var {v.item():.3f} cov {c.item():.4f}')

    res = {'W': a.W, 'H': a.H, 'D': a.D, 'seed': a.seed, 'train_logs': [f.name for f in trainf],
           'test_logs': [f.name for f in test], 'n_train': len(Xtr), 'n_test': len(Xte)}
    with torch.no_grad():
        def emb(X): return enc(torch.tensor(X)).numpy()
        ztr, zte = emb(Xtr), emb(Xte)
        # 1. latent prediction vs identity (does the predictor know where the state goes?)
        zp = pred(torch.tensor(zte)); zt = tgt(torch.tensor(Yte))
        ln = lambda z: F.layer_norm(z, (a.D,))
        res['latent_mse_pred'] = F.mse_loss(ln(zp), ln(zt)).item()
        res['latent_mse_identity'] = F.mse_loss(ln(torch.tensor(zte)), ln(zt)).item()
        res['embed_std_min'] = float(zte.std(0).min())
    # 2. probes: minimum free internal RAM and largest block over the next H steps (normalized units)
    for k, name in ((0, 'int'), (1, 'blk')):
        ytr, yte = Rtr[:, :, k].min(1), Rte[:, :, k].min(1)
        last = Xte[:, -1, k]
        raw = ridge(Xtr.reshape(len(Xtr), -1), ytr)(Xte.reshape(len(Xte), -1))
        lat = ridge(ztr, ytr)(zte)
        both = ridge(np.c_[ztr, Xtr[:, -1]], ytr)(np.c_[zte, Xte[:, -1]])
        mae = lambda p: float(np.abs(p - yte).mean() * sd[k])   # back to log units (KB or B)
        res[f'probe_{name}_mae'] = {'persistence': mae(last), 'ridge_raw': mae(raw),
                                    'jepa_latent': mae(lat), 'jepa_latent+last': mae(both)}
    out = Path(a.out); out.mkdir(parents=True, exist_ok=True)
    torch.save({'enc': enc.state_dict(), 'pred': pred.state_dict(), 'tgt': tgt.state_dict(),
                'mu': mu, 'sd': sd, 'args': vars(a)}, out / 'jepa.pt')
    (out / 'result.json').write_text(json.dumps(res, indent=1))
    print(json.dumps(res, indent=1))


def export(a):
    ck = torch.load(Path(a.run) / 'jepa.pt', weights_only=False)
    g = ck['args']; lines = ['/* jepa.py export: hardware JEPA weights (float32). Do not edit. */', '#pragma once',
                             f'#define HWJ_W {g["W"]}', f'#define HWJ_H {g["H"]}', f'#define HWJ_D {g["D"]}',
                             f'#define HWJ_HD {g["Hd"]}', f'#define HWJ_F {len(FEATS)}']
    def arr(name, t):
        v = np.asarray(t, np.float32).ravel()
        lines.append(f'static const float {name}[{len(v)}]={{' + ','.join(f'{x:.8e}f' for x in v) + '};')
    arr('hwj_mu', ck['mu']); arr('hwj_sd', ck['sd'])
    for pre, sd in (('enc', ck['enc']), ('tgt', ck['tgt']), ('pred', ck['pred'])):
        for k, t in sd.items(): arr(f'hwj_{pre}_{k.replace(".", "_")}', t.numpy())
    Path(a.header).write_text('\n'.join(lines) + '\n')
    print('wrote', a.header)


if __name__ == '__main__':
    ap = argparse.ArgumentParser(); sub = ap.add_subparsers(dest='cmd', required=True)
    t = sub.add_parser('train'); t.add_argument('logs', nargs='+'); t.add_argument('--out', required=True)
    t.add_argument('--test', nargs='+', default=['s21soir', 'test-soir'])
    for k, v in dict(W=8, H=2, D=16, Hd=32, steps=3000, batch=128, seed=0).items(): t.add_argument(f'--{k}', type=int, default=v)
    for k, v in dict(lr=3e-3, var=1.0, cov=0.04, ema=0.996).items(): t.add_argument(f'--{k}', type=float, default=v)
    e = sub.add_parser('export'); e.add_argument('run'); e.add_argument('header')
    a = ap.parse_args(); train(a) if a.cmd == 'train' else export(a)
