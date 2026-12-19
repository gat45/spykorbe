"""Apply to a disposable, pinned Muse esp32 tree only."""
from pathlib import Path
import sys
import shutil

src=Path(__file__).resolve().parent
root=Path(sys.argv[1]).resolve()/'components/muse'
dest=root/'avatar'
assert not dest.exists(), "Use a fresh SDK directory without a custom avatar"
shutil.copytree(src/'avatar',dest)
ui=root/'muse_ui.c'
text=ui.read_text()
marker="static void invalidate_muse(void)\n{"
assert text.count(marker)==1
# A single 64x64 sample misses fine lines in the 192x192 surface.
ui.write_text(text.replace(marker,marker+"""
    extern unsigned orb_revision(void);
    static unsigned seen;
    unsigned revision = orb_revision();
    if (revision) {
        if (revision != seen || !s_cells_valid) {
            seen = revision;
            s_cells_valid = true;
            lv_obj_invalidate(s_canvas);
        }
        return;
    }
"""))
