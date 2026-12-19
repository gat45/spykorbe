"""Replay the M3-BT..M4.5 patch scripts on a fake SDK tree, without the SDK.

Only the Bluetooth files (headset.c, plus2_hfp.c/.h, retry.h, ...) are real.
Every other SDK file is a permissive placeholder that accepts any edit, so the
run proves the exact-string anchors still match in the Bluetooth sources, then
runs test_recovery.py on the generated headset.c and plus2_hfp.c.

Usage: python check_patch_chain.py <firmware/m5stick-plus2 dir>
"""
import pathlib
import runpy
import shutil
import subprocess
import sys
import tempfile

here = pathlib.Path(sys.argv[1]).resolve()
REAL = {"headset.c", "headset.h", "plus2_hfp.c", "plus2_hfp.h", "hf_pcm.h",
        "retry.h", "voice.c", "voice.h", "sbc_format.c"}


class AnyInt(int):
    """Matches any expected count (some scripts assert 2 copies)."""
    def __eq__(self, o): return True
    def __ne__(self, o): return False
    __hash__ = int.__hash__


class Any(str):
    """Placeholder SDK file: every anchor is found once, every edit succeeds."""
    def count(self, *a): return AnyInt(1)
    def index(self, *a): return 0
    def replace(self, *a): return self
    def __getitem__(self, k): return self
    def __add__(self, o): return self
    def __radd__(self, o): return self
    def __contains__(self, k): return False
    def splitlines(self, *a): return []


orig_read, orig_write, orig_open = pathlib.Path.read_text, pathlib.Path.write_text, pathlib.Path.open


def real(p): return p.name in REAL and p.exists()


def read_text(self, *a, **k):
    return orig_read(self, *a, **k) if real(self) or self.suffix == ".py" else Any("")


def write_text(self, data, *a, **k):
    if self.name in REAL:
        k.setdefault("newline", "")
        return orig_write(self, str(data), *a, **k)
    return len(data)


class Sink:
    def __enter__(self): return self
    def __exit__(self, *a): return False
    def write(self, s): return len(s)


def open_(self, mode="r", *a, **k):
    if "a" in mode and self.name not in REAL:
        return Sink()
    return orig_open(self, mode, *a, **k)


pathlib.Path.read_text, pathlib.Path.write_text, pathlib.Path.open = read_text, write_text, open_
orig_copy = shutil.copy


def copy(src, dst):
    dst = pathlib.Path(dst)
    target = dst / pathlib.Path(src).name if dst.is_dir() else dst
    if target.name in REAL:
        return orig_copy(src, dst)
    return str(target)


shutil.copy = copy

chain = ["plus2_headset.py", "plus2_mic.py", "plus2_reconnect.py", "plus2_quiet.py",
         "plus2_keys.py", "plus2_route.py", "plus2_exclusive.py"]
with tempfile.TemporaryDirectory() as work:
    root = pathlib.Path(work)
    for d in ("components/muse/boards", "components/muse/avatar", "main", "devices"):
        (root / d).mkdir(parents=True)
    for name in chain:
        sys.argv = [name, str(root)]
        try:
            runpy.run_path(str(here / name), run_name="__main__")
        except (AssertionError, SystemExit, ValueError) as e:
            if isinstance(e, SystemExit) and not e.code:
                pass
            else:
                print(f"FAIL {name}: anchor not found: {str(e)[:120]!r}")
                sys.exit(1)
        print(f"OK   {name}")
    pathlib.Path.read_text, pathlib.Path.write_text, pathlib.Path.open = orig_read, orig_write, orig_open
    shutil.copy = orig_copy
    out = pathlib.Path(__file__).resolve().parent / ("generated-M4.5-" + here.parents[1].name)
    out.mkdir(exist_ok=True)
    for f in ("headset.c", "plus2_hfp.c", "plus2_hfp.h"):
        orig_copy(root / "components/muse" / f, out / f)
    r = subprocess.run([sys.executable, str(here / "bluetooth/test_recovery.py"), str(root)],
                       capture_output=True, text=True)
    print(r.stdout.strip() or r.stderr.strip()[-600:])
    sys.exit(r.returncode)
