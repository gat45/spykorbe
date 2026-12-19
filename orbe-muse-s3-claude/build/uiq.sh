d=$(ls -dt /dev/shm/s318.* | head -1); f=$d/esp32/components/muse/muse_ui.c; echo $d
grep -nE 's_avatar_visible *=|render_builtin *=|orb_avatar_seen|orb_behind_avatar|muse_pixel_render\(|static bool render_builtin|bool render_builtin' $f | head -40
