"""Banc complet du projet lang-fr (CPU, sans materiel).

Produit artifacts/bench_report.json, les poids entraines et les journaux.
Usage : python run_bench.py [--quick] [--epochs-gru 12] [--epochs-mlp 5]
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import platform
import shutil
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent
ART = HERE / "artifacts"


class Tee:
    def __init__(self, path: Path):
        path.parent.mkdir(parents=True, exist_ok=True)
        self.file = path.open("w", encoding="utf-8")

    def __call__(self, *parts):
        line = " ".join(str(p) for p in parts)
        print(line, flush=True)
        self.file.write(line + "\n")
        self.file.flush()

    def close(self):
        self.file.close()


def sha256_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--quick", action="store_true")
    ap.add_argument("--epochs-mlp", type=int, default=5)
    ap.add_argument("--epochs-gru", type=int, default=12)
    ap.add_argument("--temporal-steps", type=int, default=900)
    ap.add_argument("--seeds", type=int, nargs="+", default=[0, 1, 2])
    args = ap.parse_args()
    if args.quick:
        args.epochs_mlp = 1
        args.epochs_gru = 2
        args.temporal_steps = 200
        args.seeds = [0]

    os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")
    ART.mkdir(parents=True, exist_ok=True)
    log = Tee(ART / "bench.log")
    t0 = time.time()
    import numpy as np
    import bpe
    import corpus
    import export_c
    import gru_token as gru
    import mlp_byte
    import router
    import temporal

    log("== environnement ==")
    log("date", datetime.now(timezone.utc).isoformat())
    log("python", sys.version.split()[0], "numpy", np.__version__, "os", platform.platform())

    report: dict = {"env": {"python": sys.version.split()[0], "numpy": np.__version__}}

    # --- corpus + BPE ---
    stories, digest = corpus.load_stories()
    train_s, test_s = corpus.split(stories)
    log("== corpus ==")
    log("sha256", digest, "recits", len(stories), "train", len(train_s), "test", len(test_s))
    tok = bpe.train_bpe(train_s, vocab_size=512)
    bpe.save(tok, ART / "bpe_512.json")
    before = sum(len(s.encode()) for s in test_s)
    sizes = {}
    for v in (256, 512, 1024, 2048):
        if v == 512:
            t = tok
        elif v == 256:
            t = {"vocab_size": 256, "merges": [],
                 "expansions": {str(i): [i] for i in range(256)}}
        else:
            t = bpe.train_bpe(train_s, vocab_size=v)
        sizes[v] = sum(len(bpe.encode(s, t)) for s in test_s)
    log("BPE test 10 558 octets -> unites:", sizes)
    report["bpe"] = {"vocab": 512, "merges": len(tok["merges"]), "test_units": sizes}

    # --- MLP par octet, 3 graines ---
    log("== MLP par octet ==")
    a, b = mlp_byte.pairs(train_s), mlp_byte.pairs(test_s)
    bigram = mlp_byte.bigram_baseline(a, b)
    log(f"train {a.shape} test {b.shape} bigramme {bigram:.9f} bits/octet")
    mlp_report = {"bigram_bits": bigram, "seeds": {}}
    P0 = None
    for seed in args.seeds:
        ts = time.time()
        P = mlp_byte.train(a, seed=seed, epochs=args.epochs_mlp)
        fp = mlp_byte.evaluate(P, b)
        row = {"fp32_bits": fp[0], "fp32_top1": fp[1]}
        line = f"graine {seed} fp32 b/o={fp[0]:.9f} top1={fp[1]:.6f}"
        for bits in (8, 4, 2):
            q = mlp_byte.evaluate(mlp_byte.quantize(P, bits), b)
            row[f"q{bits}_bits"] = q[0]
            row[f"q{bits}_top1"] = q[1]
            line += f" | q{bits} b/o={q[0]:.9f} top1={q[1]:.6f}"
        path = ART / f"mlp_seed{seed}.bin"
        row["sha256"] = mlp_byte.save(P, path, 8)
        row["bytes"] = path.stat().st_size
        row["seconds"] = round(time.time() - ts, 2)
        mlp_report["seeds"][str(seed)] = row
        log(line, f"({row['seconds']}s, sha {row['sha256'][:16]})")
        if seed == 0:
            P0 = P
    report["mlp"] = mlp_report

    # --- routeur d'intentions ---
    log("== routeur d'intentions ==")
    trainset, testset = router.build_dataset()
    router_report = {}
    for heads in [("char",), ("language",), ("lexical",),
                  ("char", "language", "lexical")]:
        r = router.Router(P0, heads).fit(trainset)
        correct = sum(r.route(s) == j for s, j in testset)
        name = "+".join(heads)
        router_report[name] = correct
        log(f"{name:24s} {correct}/{len(testset)}")
        if heads == ("char", "language", "lexical"):
            r.w.astype("<f4").tofile(ART / "router.npy")
            router_report["errors"] = [
                [s, router.LABELS[r.route(s)]] for s, j in testset if r.route(s) != j]
            log("erreurs", router_report["errors"])
    report["router"] = router_report

    # --- GRU BPE ---
    log("== GRU BPE ==")
    stream = gru.token_stream(tok, train_s)
    test_stream = gru.token_stream(tok, test_s)
    chunks = gru.make_chunks(stream)
    test_chunks = gru.make_chunks(test_stream)
    Pg = gru.init_params(tok["vocab_size"], seed=0)
    log("vocab", tok["vocab_size"], "tokens_train", len(stream), "chunks", len(chunks),
        "tokens_test", len(test_stream), "parametres", gru.param_count(Pg))
    ts = time.time()
    gru.train(Pg, chunks, epochs=args.epochs_gru, seed=0,
              log=lambda s: log("  " + s))
    gru_sec = round(time.time() - ts, 2)
    fp_tr = gru.bits_per_token(Pg, chunks)
    fp_te = gru.bits_per_token(Pg, test_chunks)
    acc_te = gru.accuracy(Pg, test_chunks)
    Q, scales = gru.quantize_q8(Pg)
    D = gru.dequantize(Q, scales)
    q8_te = gru.bits_per_token(D, test_chunks)
    gru_path = ART / "gru_v512_0.npz"
    gru.save_npz(Pg, tok, gru_path)
    greedy = gru.generate(D, tok, "Le petit chat", max_new=40, greedy=True)
    sampled = gru.generate(D, tok, "Le petit chat", max_new=60, seed=7, temperature=0.7)
    train_bytes = sum(len(s.encode("utf-8")) + 2 for s in train_s)
    test_bytes = sum(len(s.encode("utf-8")) + 2 for s in test_s)
    fp_bpb = fp_te / (test_bytes / len(test_stream))
    q8_bpb = q8_te / (test_bytes / len(test_stream))
    log(f"fp32 train bpt={fp_tr:.5f} test bpt={fp_te:.5f} acc={acc_te:.4f}")
    log(f"q8 test bpt={q8_te:.5f} soit {q8_bpb:.5f} bits/octet ({gru_sec}s) "
        f"bytes={gru_path.stat().st_size}")
    log("glouton:", json.dumps(greedy, ensure_ascii=False))
    log("echantillon:", json.dumps(sampled, ensure_ascii=False))
    report["gru"] = {
        "vocab": tok["vocab_size"], "params": gru.param_count(Pg),
        "epochs": args.epochs_gru, "seconds": gru_sec,
        "train_bits_per_token": fp_tr, "test_bits_per_token": fp_te,
        "test_top1": acc_te, "q8_test_bits_per_token": q8_te,
        "test_bits_per_byte_fp32": fp_bpb, "test_bits_per_byte_q8": q8_bpb,
        "train_bytes": train_bytes, "test_bytes": test_bytes,
        "greedy_sample": greedy, "sampled": sampled,
        "bytes": gru_path.stat().st_size,
        "sha256": sha256_file(gru_path),
    }

    # --- memoire temporelle (sous-processus, journal complet) ---
    log("== memoire temporelle ==")
    tmp_json = ART / "temporal.json"
    proc = subprocess.run(
        [sys.executable, str(HERE / "temporal.py"), "--steps", str(args.temporal_steps),
         "--out", str(tmp_json)], capture_output=True, text=True, cwd=str(HERE),
        env={**os.environ, "OPENBLAS_NUM_THREADS": "1"})
    for line in proc.stdout.splitlines():
        log("  " + line)
    if proc.returncode != 0:
        log(proc.stderr)
        raise SystemExit("temporal.py a echoue")
    report["temporal"] = json.loads(tmp_json.read_text(encoding="utf-8"))["summary"]

    # --- export C + verification ---
    log("== export C ==")
    cdir = ART / "c"
    info = export_c.export_mlp(P0, cdir, n_vectors=32)
    ginfo = export_c.export_gru(D, tok, cdir, prompt="Le petit chat", max_new=12)
    log("headers", info["header"], info["vectors"], ginfo["header"], ginfo["vectors"])
    cc = os.environ.get("CC") or shutil.which("gcc") or shutil.which("clang") or "gcc"
    c_report = {}
    for name, src in (("mlp", HERE / "tests/c/mlp_c_test.c"),
                      ("gru", HERE / "tests/c/gru_c_test.c")):
        exe = cdir / f"{name}_c_test.exe"
        subprocess.run([cc, "-O2", "-ffp-contract=off", "-I", str(cdir), str(src),
                        "-lm", "-o", str(exe)], check=True, capture_output=True, text=True)
        run = subprocess.run([str(exe)], check=True, capture_output=True, text=True)
        c_report[name] = run.stdout.strip()
        log(name, c_report[name])
    report["export_c"] = c_report

    report["seconds_total"] = round(time.time() - t0, 2)
    (ART / "bench_report.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    log("rapport", ART / "bench_report.json", "duree", report["seconds_total"], "s")
    log.close()


if __name__ == "__main__":
    main()
