

# Muse's own face beside the Orbe. Muse builds either its default face (avatar/muse_pixel.c at the top of
# the tree) or a custom one (components/muse/avatar/), never both: with the Orbe in, choosing Muse's
# built-in avatar showed the Orbe, and there was nothing to switch off (measured 18/12: >avatar said
# "builtin", no Orbe pause). The default face is now compiled too, under muse_face_* names, and the
# Orbe's public functions hand over to it while >orb.enable=off (kept on the SD). Then the Orbe does
# not step at all: no pose reaches its worker, only the 1 Hz hardware probe runs.
import re as _re
_face = (Path(sys.argv[1]).resolve() / 'avatar/muse_pixel.c').read_text()
_names = ('render', 'scale', 'set_size', 'set_background', 'accent', 'working_accent', 'cell_rgb565')
_face, _n = _re.subn(r'\bmuse_pixel_(%s)\b' % '|'.join(_names), r'muse_face_\1', _face)
assert _n >= 7, _n
_face = ('/* s3_18.py: Muse\'s default face, renamed so it lives beside the Orbe (muse_pixel.c hands over). */\n'
         '#define MUSE_PIXEL_RING_CACHE 0   /* as Muse builds it without BLE gadget audio: no 1 KB internal RAM */\n'
         + _face.replace('#include "muse_pixel.h"\n', '#include "muse_pixel.h"\n'
         'uint32_t muse_face_accent(muse_mode_t mode);\nuint32_t muse_face_working_accent(void);\n'
         'void muse_face_render(const muse_pose_t *pose);\nuint16_t muse_face_cell_rgb565(int x, int y);\n'
         'void muse_face_set_size(int px);\nvoid muse_face_scale(uint16_t *dst, int stride_px, int x0, int x1, int y0, int y1);\n'
         'void muse_face_set_background(uint32_t rgb);\n', 1))
(av / 'muse_face.c').write_text(_face)
edit(av.parent / 'CMakeLists.txt', 'list(APPEND srcs "avatar/muse_pixel.c")', 'list(APPEND srcs "avatar/muse_pixel.c" "avatar/muse_face.c")')

edit(px, 'uint32_t muse_pixel_accent(muse_mode_t mode) {\n', '''uint32_t muse_face_accent(muse_mode_t mode);
uint32_t muse_face_working_accent(void);
void muse_face_render(const muse_pose_t *pose);
uint16_t muse_face_cell_rgb565(int x, int y);
void muse_face_set_size(int px);
void muse_face_scale(uint16_t *dst, int stride_px, int x0, int x1, int y0, int y1);
void muse_face_set_background(uint32_t rgb);
uint32_t muse_pixel_accent(muse_mode_t mode) {
    if(!orb_enabled) return muse_face_accent(mode);   /* s3_18.py: Muse's face */
''')
edit(px, 'uint32_t muse_pixel_working_accent(void) { return orb_rgb[8]; }',
     'uint32_t muse_pixel_working_accent(void) { return orb_enabled ? orb_rgb[8] : muse_face_working_accent(); }')
edit(px, 'void muse_pixel_set_background(uint32_t rgb) {\n', 'void muse_pixel_set_background(uint32_t rgb) {\n    muse_face_set_background(rgb);\n')
edit(px, 'void muse_pixel_set_size(int px) {\n', 'void muse_pixel_set_size(int px) {\n    muse_face_set_size(px);\n')
edit(px, 'uint16_t muse_pixel_cell_rgb565(int x,int y) {\n', 'uint16_t muse_pixel_cell_rgb565(int x,int y) {\n    if(!orb_enabled) return muse_face_cell_rgb565(x,y);\n')
edit(px, 'unsigned orb_revision(void) { return revision; }', 'unsigned orb_revision(void) { return orb_enabled ? revision : 0; }   /* 0: Muse redraws its face as usual */')
edit(px, 'void muse_pixel_scale(uint16_t *dst,int stride_px,int x0,int x1,int y0,int y1) {\n',
     'void muse_pixel_scale(uint16_t *dst,int stride_px,int x0,int x1,int y0,int y1) {\n'
     '    if(!orb_enabled) { muse_face_scale(dst,stride_px,x0,x1,y0,y1); return; }\n')
# The pause branch: off now means Muse's face, not an empty screen.
edit(px, '''    if(!orb_enabled || (!orb_behind && orb_avatar_any && (xTaskGetTickCount()-orb_avatar_tick)*portTICK_PERIOD_MS<3000)) {
        if(!orb_paused) {   /* s3_18.py: Muse avatar on screen, or >orb.enable=off: the Orbe rests */
            for(int i=0;i<192*192;i++) grid[i]=bg;
            revision++; orb_paused=1;
            ESP_LOGI("spykorbe","Orbe paused (%s)",orb_enabled?"Muse avatar":"orb.enable=off");
        }
        last=-1; return;
    }
    if(orb_paused) { orb_paused=0; dirty=1; ESP_LOGI("spykorbe","Orbe back"); }
''', '''    if(!orb_enabled) {   /* s3_18.py: >orb.enable=off, Muse's own face, the Orbe does not step */
        if(orb_paused!=2) { orb_paused=2; ESP_LOGI("spykorbe","Orbe off: Muse face"); }
        muse_face_render(pose); last=-1; return;
    }
    if(!orb_behind && orb_avatar_any && (xTaskGetTickCount()-orb_avatar_tick)*portTICK_PERIOD_MS<3000) {
        if(orb_paused!=1) {   /* the paired avatar on screen and >orb.behind=off: the Orbe rests */
            for(int i=0;i<192*192;i++) grid[i]=bg;
            revision++; orb_paused=1;
            ESP_LOGI("spykorbe","Orbe paused (Muse avatar)");
        }
        last=-1; return;
    }
    if(orb_paused) { orb_paused=0; dirty=1; revision++; ESP_LOGI("spykorbe","Orbe back"); }
''')
# Switching between the Orbe and Muse's face redraws the whole canvas once (integrate.py's hook).
edit(ui, '    unsigned revision = orb_revision();\n    if (revision) {\n',
     '    unsigned revision = orb_revision();\n'
     '    static int was_orb = -1;   /* s3_18.py: Orbe <-> Muse face */\n'
     '    if ((revision != 0) != was_orb) { was_orb = revision != 0; s_cells_valid = false; lv_obj_invalidate(s_canvas); return; }\n'
     '    if (revision) {\n')
print("s3_18: Muse's own face built in, shown with >orb.enable=off (the Orbe stops)")
