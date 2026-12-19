"""M3-BT for pre-provisioned Plus2. Apply only to a disposable M2 SDK."""
from pathlib import Path
import re,sys,shutil
root=Path(sys.argv[1])
bt=Path(__file__).parent/'bluetooth'
m=root/'components/muse'
main=root/'main'
def edit(p,old,new):
 s=p.read_text()
 assert s.count(old)==1,(p,old)
 p.write_text(s.replace(old,new))
for fn in ['sdkconfig.defaults','devices/sdkconfig.muse','devices/sdkconfig.muse-m5stack-stickc-plus2']:
 p=root/fn
 p.write_text(re.sub(r'^CONFIG_(?:BT_NIMBLE|BTDM_CTRL_MODE|BT_CTRL_BLE).*?\n','',p.read_text(),flags=re.M))
# Only the Plus2 board defaults select Classic Bluetooth. They load last.
p=root/'devices/sdkconfig.muse-m5stack-stickc-plus2'
with p.open('a') as f:
 f.write("""
CONFIG_BT_BLUEDROID_ENABLED=y
CONFIG_BT_CLASSIC_ENABLED=y
CONFIG_BT_BLE_ENABLED=n
CONFIG_BT_A2DP_ENABLE=y
CONFIG_BTDM_CTRL_MODE_BR_EDR_ONLY=y
CONFIG_BTDM_CTRL_BR_EDR_MAX_ACL_CONN=1
CONFIG_BTDM_CTRL_BR_EDR_MAX_SYNC_CONN=0
CONFIG_BT_ACL_CONNECTIONS=1
CONFIG_BT_ALLOCATION_FROM_SPIRAM_FIRST=y
CONFIG_MUSE_GATT_DBHASH=n
""")
shutil.copy(bt/'sbc_format.c',root)
with (root/'CMakeLists.txt').open('a') as f:
 s=(bt/'CMakeLists.txt').read_text()
 f.write('\n'+s[s.index('if(NOT IDF_TARGET'):])
for fn in ['ble_basic','ble_central','ble_client','factory_test']:
 edit(main/'CMakeLists.txt','    "'+fn+'.c"\n','')
edit(main/'factory_test.h','#include "host/ble_gatt.h"','struct ble_gatt_svc_def;')
for name in ['voice.h','voice.c','retry.h']:
 shutil.copy(bt/'main'/name,m)
edit(m/'CMakeLists.txt','        "muse_audio.c"','        "muse_audio.c"\n        "voice.c"\n        "headset.c"')
for p in (main/'ble_server.c',m/'muse_ble.c'):
 header=p.with_suffix('.h')
 s=re.sub(r'//[^\n]*|/\*.*?\*/','',header.read_text(),flags=re.S)
 # All unavailable BLE operations report off/false, never fake a connection.
 out='#include "'+header.name+'"\n#include <stdio.h>\n'
 for ret,name,args in re.findall(r'^(bool|void|int) ((?:ble_server|muse_ble)_\w+)\(([^;{}]*)\);',s,re.M):
  body={'bool':'return false;','int':'return 0;','void':''}[ret]
  if name=='muse_ble_status': body='*out=(muse_ble_status_t){.state=MUSE_BLE_OFF};'
  if name=='muse_ble_status_json': body='return snprintf(out,len,"{\\"state\\":\\"off\\"}");'
  out+=f'{ret} {name}({args}) {{ {body} }}\n'
 if p.parent==m:
  out+='const struct ble_gatt_svc_def *muse_ble_services(void){return NULL;}\n'
 p.write_text(out)
shutil.copy(bt/'headset.c',m)

shutil.copy(bt/'headset.h',m)
edit(m/'muse_audio.c','static int16_t s_out_stereo[','#include "headset.h"\nstatic int16_t s_out_stereo[')
edit(m/'muse_audio.c','''        for (size_t i = 0; i < n; i++) {
            s_out_stereo[2 * i] = mute ? 0 : mono[i];''','''        // Keep the normal DMA pacing and silence the buzzer on a routed stream.
        bool routed = headset_write(mono,n,mute ? 0 : muse_settings_volume());
        mute = mute || routed;
        for (size_t i = 0; i < n; i++) {
            s_out_stereo[2 * i] = mute ? 0 : mono[i];''')
anchor='static bool console_command(char *line, bool whole)\n{'
edit(m/'muse_input.c',anchor,'#include "headset.h"\n'+anchor+'''
    if(whole && !strncmp(line,"headset=",8) && strlen(line)==9 &&
       strchr("spmx0123456789",line[8])) {
        headset_command(line[8]);
        return true;
    }''')

edit(main/'app.c','    s_ble_started = true;', '    s_ble_started = ble_server_is_started();')
clear='size_t muse_audio_speaker_clear(int16_t *keep, size_t max)\n{'
tx=m/'muse_audio_tx_esp.c'
assert tx.read_text().count(clear)==2
tx.write_text(tx.read_text().replace(clear,'#include "headset.h"\n'+clear+'\n    headset_flush();'))

# No factory test characteristic without the phone provisioning service.
app=main/'app.c'
assert app.read_text().count('factory_test_on_button_press();')==3
app.write_text(app.read_text().replace('factory_test_on_button_press();','/* No provisioning GATT in headset mode. */'))
board=m/'boards/board_m5stack_stickc_plus2.c'
for name,port in [('mic',0),('spk',1)]:
 anchor=f'i2s_chan_config_t {name}_chan = I2S_CHANNEL_DEFAULT_CONFIG(I2S_NUM_{port}, I2S_ROLE_MASTER);'
 edit(board,anchor,anchor+f'\n    {name}_chan.dma_desc_num = 3;\n    {name}_chan.dma_frame_num = 160;')
shutil.copy(bt.parent/'orb_budget.h',m/'avatar')
worker=m/'avatar/orb_worker.h'
edit(worker,'static _Atomic(QueueHandle_t) visible_frames;', '#include "orb_budget.h"\n#include "headset.h"\nstatic OrbBudget budget;\nstatic _Atomic(QueueHandle_t) visible_frames;')
edit(worker,'        orb_step(&brain,u);',"""        bool busy=headset_active() || muse_voice_wifi_busy() || mode==MUSE_MODE_LISTENING ||
                  mode==MUSE_MODE_THINKING || mode==MUSE_MODE_SPEAKING ||
                  orb_anticipates_audio(&prediction);
        orb_budget_step(&budget,&brain,u,(uint32_t)(before/1000),busy);""")
edit(worker,'if(world_defer(world_phase,&prediction)', 'if(budget.limited || world_defer(world_phase,&prediction)')
