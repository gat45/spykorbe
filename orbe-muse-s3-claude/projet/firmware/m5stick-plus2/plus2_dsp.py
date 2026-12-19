"""Apply after plus2_audio.py. Avoid stacking the G gain on the SDK limiter."""
from pathlib import Path
import sys

p = Path(sys.argv[1]) / "components/muse/boards/board_m5stack_stickc_plus2.c"
s = p.read_text()
anchor = "    .audio_init = audio_init,"
if s.count(anchor) != 1 or ".speaker_speech_chain =" in s:
    raise SystemExit("Unexpected board definition")
start = s.index("            // Boost quiet syllables")
end = s.index("            if (a > peak)", start)
s = s[:start] + """            // muse_audio_write has already applied the speech DSP and volume.
            int cur = in[2 * i];
            unsigned a = cur < 0 ? -cur : cur;
            unsigned y = a;
""" + s[end:]
s = s.replace(anchor, anchor + "\n    .speaker_speech_chain = true,")
p.write_text("\n".join(line for line in s.split("\n") if not line.startswith("#define SPK_GAIN ")))
