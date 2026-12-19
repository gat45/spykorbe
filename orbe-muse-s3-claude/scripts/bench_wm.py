"""Bench of world-model baselines on the JEPA hardware data, same protocol as jepa_hw/jepa.py:
same logs, same train/test split by session (test = s21soir, test-soir), same normalisation (train mean/sd),
same windows (W=8, H=2), same probe targets (min of int / blk over the next H steps), MAE in log units x sd.
Adds the skill score S = 1 - MSE/MSE_persistence and splits stable / transition samples.
B0 persistence, B1 linear extrapolation, B2 NLMS online (residual), B3 NLinear (ridge on X - last, residual),
B4 ANN residual (one hidden layer, numpy), plus the absolute ridge jepa.py used (ridge_raw), and gated
versions (gate = clip(train cross-validated skill, 0, 1))."""
import re, sys, json
from pathlib import Path
import numpy as np

HB = re.compile(r'hb t=(\d+)s .*?wifi=(\w+) ws=(\w+) raw=\w+ ble=(\w+) int=(\d+)K/(\d+)K min=(\d+)K '
                r'dma=(\d+)K/\d+K psram=(\d+)K tun rx\+(\d+)/\d+B tx\+(\d+)/\d+B')
HWJ = re.compile(r'hwj: ([-0-9 ]+)$')
NF = 12

def parse(path):
    rows, src = [], None
    for line in Path(path).read_text(errors='replace').splitlines():
        m = HWJ.search(line)
        if m:
            v = [float(x) for x in m.group(1).split()]
            if len(v) >= 13: rows.append(v[1:13]); src = 'hwj'
            continue
        m = HB.search(line)
        if m and src != 'hwj':
            t, wifi, ws, ble, i, b, mn, d, ps, rx, tx = m.groups()
            rows.append([float(i), float(b), float(mn), float(d), float(ps), wifi == 'up', ws == 'up', ble != 'off',
                         float(rx), float(tx), 0, 0])
    return np.array(rows, np.float64).reshape(-1, NF)

def windows(seqs, W, H):
    X, R = [], []
    for s in seqs:
        for t in range(W - 1, len(s) - H):
            X.append(s[t - W + 1:t + 1]); R.append(s[t + 1:t + H + 1])
    return np.array(X), np.array(R)

def ridge(A, y, lam=1e-2):
    A1 = np.c_[A, np.ones(len(A))]
    w = np.linalg.solve(A1.T @ A1 + lam * np.eye(A1.shape[1]), A1.T @ y)
    return lambda B: np.c_[B, np.ones(len(B))] @ w

def ann_residual(A, y, hid=16, steps=3000, lr=3e-3, seed=0):
    """One hidden layer, tanh, output layer starts at zero (the residual head starts as persistence)."""
    rng = np.random.default_rng(seed)
    mu, sd = A.mean(0), A.std(0) + 1e-6
    W1 = rng.normal(0, 1 / np.sqrt(A.shape[1]), (A.shape[1], hid)); b1 = np.zeros(hid)
    W2 = np.zeros(hid); b2 = 0.
    m = [np.zeros_like(p) for p in (W1, b1, W2)] + [0.]; v = [np.zeros_like(p) for p in (W1, b1, W2)] + [0.]
    An = (A - mu) / sd
    for t in range(1, steps + 1):
        h = np.tanh(An @ W1 + b1); p = h @ W2 + b2; e = p - y
        gW2 = h.T @ e / len(y) + 1e-3 * W2; gb2 = e.mean()
        dh = np.outer(e, W2) * (1 - h * h)
        gW1 = An.T @ dh / len(y) + 1e-3 * W1; gb1 = dh.mean(0)
        for i, (p_, g) in enumerate(zip((W1, b1, W2, b2), (gW1, gb1, gW2, gb2))):
            m[i] = .9 * m[i] + .1 * g; v[i] = .999 * v[i] + .001 * g * g
            step = lr * (m[i] / (1 - .9 ** t)) / (np.sqrt(v[i] / (1 - .999 ** t)) + 1e-8)
            if i == 0: W1 -= step
            elif i == 1: b1 -= step
            elif i == 2: W2 -= step
            else: b2 -= step
    return lambda B: np.tanh(((B - mu) / sd) @ W1 + b1) @ W2 + b2

def nlms_online(Xs, last, y, k, mu=.2):
    """Online, in order: predicts the change from the last change and the window minus last; learns after."""
    w = np.zeros(4); out = np.zeros(len(y))
    for i in range(len(y)):
        x = np.array([.1, Xs[i, -1, k] - Xs[i, -2, k], Xs[i, :, k].mean() - last[i], last[i]])
        out[i] = last[i] + w @ x
        e = (y[i] - last[i]) - w @ x
        w += mu * e * x / (1e-3 + x @ x)
    return out

def main(trainp, testp, W=8, H=2):
    names_test = ('s21soir', 'test-soir')
    files = [Path(p) for p in trainp + testp]
    seqs = {f: parse(f) for f in files}
    seqs = {f: s for f, s in seqs.items() if len(s) > W + H}
    test = [f for f in seqs if any(k in f.name for k in names_test)]
    train = [f for f in seqs if f not in test]
    tr = np.concatenate([seqs[f] for f in train])
    mu, sd = tr.mean(0), tr.std(0) + 1e-3
    norm = lambda s: (s - mu) / sd
    Xtr, Rtr = windows([norm(seqs[f]) for f in train], W, H)
    Xte, Rte = windows([norm(seqs[f]) for f in test], W, H)
    res = {'n_train': len(Xtr), 'n_test': len(Xte), 'train_logs': [f.name for f in train], 'test_logs': [f.name for f in test]}
    for k, name in ((0, 'int'), (1, 'blk')):
        ytr, yte = Rtr[:, :, k].min(1), Rte[:, :, k].min(1)
        ltr, lte = Xtr[:, -1, k], Xte[:, -1, k]
        Ftr, Fte = Xtr.reshape(len(Xtr), -1), Xte.reshape(len(Xte), -1)
        Dtr = (Xtr - Xtr[:, -1:, :]).reshape(len(Xtr), -1); Dte = (Xte - Xte[:, -1:, :]).reshape(len(Xte), -1)
        # gate from train: chronological half split, skill of the residual head on the second half
        def gate_of(fit_feats_tr):
            h = len(ytr) // 2
            f = fit_feats_tr(slice(0, h))
            p = f(slice(h, None)); base = ((ytr[h:] - ltr[h:]) ** 2).mean()
            s = 1 - ((ytr[h:] - ltr[h:] - p) ** 2).mean() / max(base, 1e-12)
            return float(np.clip(s, 0, 1)), float(s)
        nl = ridge(Dtr, ytr - ltr)
        g3, s3cv = gate_of(lambda tr_: (lambda te_: ridge(Dtr[tr_], (ytr - ltr)[tr_])(Dtr[te_])))
        an = ann_residual(Dtr, ytr - ltr)
        g4, s4cv = gate_of(lambda tr_: (lambda te_: ann_residual(Dtr[tr_], (ytr - ltr)[tr_], steps=1500)(Dtr[te_])))
        preds = {
            'B0_persistence': lte,
            'B1_extrapolation': lte + (Xte[:, -1, k] - Xte[:, -2, k]),
            'B2_nlms_online': nlms_online(Xte, lte, yte, k),
            'B3_nlinear': lte + nl(Dte),
            'B3_nlinear_gated': lte + g3 * nl(Dte),
            'B4_ann_residual': lte + an(Dte),
            'B4_ann_residual_gated': lte + g4 * an(Dte),
            'ridge_raw_absolute (jepa.py)': ridge(Ftr, ytr)(Fte),
        }
        base_mse = ((lte - yte) ** 2).mean()
        stable = np.abs(yte - lte) < 1e-9
        out = {}
        for n, p in preds.items():
            e = p - yte
            out[n] = {'mae': float(np.abs(e).mean() * sd[k]), 'skill': float(1 - (e ** 2).mean() / max(base_mse, 1e-12)),
                      'mae_stable': float(np.abs(e[stable]).mean() * sd[k]) if stable.any() else None,
                      'mae_transition': float(np.abs(e[~stable]).mean() * sd[k]) if (~stable).any() else None}
        out['_gates'] = {'B3': [g3, s3cv], 'B4': [g4, s4cv]}
        out['_samples'] = {'stable': int(stable.sum()), 'transition': int((~stable).sum()),
                           'train_level_mean': float(ytr.mean() * sd[k] + mu[k]), 'test_level_mean': float(yte.mean() * sd[k] + mu[k])}
        res[name] = out
    print(json.dumps(res, indent=1))

if __name__ == '__main__':
    a = sys.argv[1:]; i = a.index('--test')
    main(a[:i], a[i + 1:])
