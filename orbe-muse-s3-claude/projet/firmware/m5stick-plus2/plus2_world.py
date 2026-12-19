"""Attach Muse and hardware observations to the existing Plus2 worker only."""
from pathlib import Path
import shutil
import sys

here = Path(__file__).parent
avatar = Path(sys.argv[1]) / "components/muse/avatar"
pixel = avatar / "muse_pixel.c"
text = pixel.read_text()
for old, new in [
    ('#include "forecast.h"', '#include "forecast.h"\n#include "orb_world_device.h"'),
    ('    orb_load(&brain);','    orb_load(&brain);\n    world_load();'),
    ('        observe_device(in.u,out.rates,us);',
     '        observe_device(in.u,out.rates,us);\n        world_observe(us);'),
    ('''            orb_save(&brain);
            next_save=before+900000000LL;
            learned=0;''','''            if(world_defer(world_phase,&prediction) || muse_voice_wifi_busy()){
                world_deferred++;
                next_save=before+1000000LL;
            } else {
                orb_save(&brain);
                if(!muse_voice_wifi_busy()) world_save();
                next_save=before+900000000LL;
                learned=0;
            }''')
]:
    if text.count(old)!=1:
        raise SystemExit("Unexpected Orbe integration")
    text=text.replace(old,new)
for header in ["orb_world.h","orb_world_device.h"]:
    shutil.copyfile(here/header,avatar/header)
pixel.write_text(text)
