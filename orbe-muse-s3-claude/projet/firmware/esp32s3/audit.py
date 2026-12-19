"""Run from Linux/WSL with Python 3 and gcc. No device or SDK required."""
from pathlib import Path
import subprocess
import tempfile

root = Path(__file__).resolve().parent
source = (root / "avatar/cortex.h").read_text()
variants = {
    "full": (),
    "no_spike_features": ("net->feature[f+1]=net->rates[f]=", "net->feature[f+1]=0.f*"),
    "no_recall": ("int k=1;k<5;k++", "int k=1;k<4;k++"),
    "fixed100": (),
}
with tempfile.TemporaryDirectory() as work:
    for label, change in variants.items():
        code = source
        if change:
            old, new = change
            assert code.count(old) == 1, old
            code = code.replace(old, new)
        Path(work, "cortex.h").write_text(code)
        exe = Path(work, "bench")
        subprocess.run(["gcc", "-O3", "-DFIRST_SEED=18341", "-DCHECK_TRIAL_HISTORY",
                        "-DPOP=100" if label=="fixed100" else "-DPOP=0",
                        "-I", work, "-Iavatar", "bench.c", "-lm", "-o", exe],
                       cwd=root, check=True)
        print(label, flush=True)
        subprocess.run([exe], check=True)
