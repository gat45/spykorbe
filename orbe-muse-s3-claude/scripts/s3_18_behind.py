

# The Orbe's particles behind the Muse avatar, animated. muse_avatar_render.c fills what is not avatar
# with one colour; with muse_avatar_bg_dst it keeps what is already in the strip instead, and muse_ui.c
# first draws the Orbe there. The white matte (Muse option) makes a uniform white avatar background
# transparent, so the particles show around the character, not only in the margins. While the avatar
# shows, the Orbe keeps stepping (muse_pixel_render) and the canvas redraws when it changes, with the
# avatar's cheaper three-phase filter. >orb.behind=off restores the pause; >orb.enable=off stops all.
ar = av.parent / 'muse_avatar_render.c'
edit(ar, 'static uint16_t sample(const uint16_t *row,int x,const uint16_t *base,const uint8_t *alpha,uint16_t bg) {',
     'bool muse_avatar_bg_dst;   /* s3_18.py: keep the strip\'s pixels (the Orbe) as the background */\n'
     '#define MUSE_BG (muse_avatar_bg_dst ? row[x-x0] : background)\n'
     'static uint16_t sample(const uint16_t *row,int x,const uint16_t *base,const uint8_t *alpha,uint16_t bg) {')
edit(ar, '            for(int x=x0;x<=x1;x++)row[x-x0]=background;\n',
     '            if(!muse_avatar_bg_dst) for(int x=x0;x<=x1;x++)row[x-x0]=background;\n')
edit(ar, '        for(int x=x0;x<start;x++)row[x-x0]=background;\n        for(int x=stop+1;x<=x1;x++)row[x-x0]=background;\n',
     '        if(!muse_avatar_bg_dst) {\n        for(int x=x0;x<start;x++)row[x-x0]=background;\n'
     '        for(int x=stop+1;x<=x1;x++)row[x-x0]=background;\n        }\n')
_txt = ar.read_text()
assert _txt.count('alpha,background)') >= 7, _txt.count('alpha,background)')
ar.write_text(_txt.replace('alpha,background)', 'alpha,MUSE_BG)'))
edit(av.parent / 'muse_avatar_render.h', 'bool muse_avatar_blit_transform(',
     'extern bool muse_avatar_bg_dst;   /* s3_18.py */\nbool muse_avatar_blit_transform(')

ui = av.parent / 'muse_ui.c'
edit(ui, '        if (s_strips[i] == dsc->user_data && s_strip_images[i]) {\n#if CONFIG_MUSE_AVATAR_WHITE_MATTE\n',
     '        if (s_strips[i] == dsc->user_data && s_strip_images[i]) {\n'
     '#ifdef CONFIG_MUSE_BOARD_WAVESHARE_S3_18\n'
     '            { extern int orb_behind_avatar(void);   /* s3_18.py: the Orbe first, the avatar over it */\n'
     '              if (orb_behind_avatar()) {\n'
     '                  muse_pixel_scale((uint16_t *)buf->data, buf->header.stride / sizeof(uint16_t), full->x1, full->x2, y1, y2);\n'
     '                  muse_avatar_bg_dst = true;\n'
     '              } }\n'
     '#endif\n'
     '#if CONFIG_MUSE_AVATAR_WHITE_MATTE\n')
edit(ui, '                                        buf->header.stride / sizeof(uint16_t),full->x1,full->x2,y1,y2);\n#endif\n            break;\n',
     '                                        buf->header.stride / sizeof(uint16_t),full->x1,full->x2,y1,y2);\n#endif\n'
     '            muse_avatar_bg_dst = false;\n            break;\n')
edit(ui, '        muse_avatar_filter_t filter=MUSE_AVATAR_BILINEAR;\n',
     '        muse_avatar_filter_t filter=MUSE_AVATAR_BILINEAR;\n'
     '#ifdef CONFIG_MUSE_BOARD_WAVESHARE_S3_18\n'
     '        { extern int orb_behind_avatar(void); if (orb_behind_avatar()) filter=MUSE_AVATAR_FAST_SMOOTH; }   /* s3_18.py */\n'
     '#endif\n')
_old = ('    if (render_builtin && (!muse_board->epaper || mode != s_last_epaper_pose)) {\n'
        '        muse_pixel_render(&pose);\n        invalidate_muse();\n        s_last_epaper_pose = mode;\n    }\n')
edit(ui, _old, _old +
     '#if defined(CONFIG_MUSE_BOARD_WAVESHARE_S3_18) && CONFIG_MUSE_AVATAR_SYNC\n'
     '    else if (s_avatar_visible) {   /* s3_18.py: the Orbe animates behind the avatar */\n'
     '        extern int orb_behind_avatar(void);\n'
     '        extern unsigned orb_revision(void);\n'
     '        if (orb_behind_avatar()) {\n'
     '            unsigned r = orb_revision();\n'
     '            muse_pixel_render(&pose);\n'
     '            if (orb_revision() != r) invalidate_muse();\n'
     '        }\n'
     '    }\n'
     '#endif\n')
dev.write_text(dev.read_text() + '# s3_18.py: uniform white avatar backgrounds become transparent (the Orbe shows behind)\n'
               'CONFIG_MUSE_AVATAR_WHITE_MATTE=y\n')
print('s3_18: Orbe particles animated behind the Muse avatar (white matte, >orb.behind=on|off)')
