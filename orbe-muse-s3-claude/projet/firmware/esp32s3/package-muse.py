"""Verify and package a completed S3-206 build without serial I/O."""
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import zipfile

build = Path(sys.argv[1]).resolve()
sdk = build.parent
here = Path(__file__).resolve().parent
app = build / 'muse-gadget.bin'
files = json.loads((build / 'flasher_args.json').read_text())['flash_files']
expected = {'0x0': 'bootloader/bootloader.bin', '0x10000': 'partition_table/partition-table.bin',
            '0x1d000': 'ota_data_initial.bin', '0x20000': app.name}
if files != expected or not 0 < app.stat().st_size <= 4194304:
    raise ValueError('Unexpected partition map or application size')
symbols = subprocess.check_output(['xtensa-esp-elf-nm', str(app.with_suffix('.elf'))], text=True)
found = [s for s in symbols.splitlines() if s.endswith((' orb_worker',' muse_pixel_render'))]
if len(found) != 2:
    raise ValueError('Missing custom avatar or worker')
if 'virtual_lcd' in symbols or b'SIMULATION ONLY virtual panel' in app.read_bytes():
    raise ValueError('Virtual panel firmware must never be packaged')
for f in (here/'avatar').glob('*'):
    if f.read_bytes() != (sdk/'components/muse/avatar'/f.name).read_bytes():
        raise ValueError(f'Source differs from SDK copy: {f}')
config = (build/'sdkconfig').read_text().splitlines()
if 'CONFIG_MUSE_BOARD_WAVESHARE_S3_206=y' not in config:
    raise ValueError('Wrong board')
if any(s.startswith('CONFIG_GADGET_SDK_TOKEN=') and not s.endswith('=""') for s in config):
    raise ValueError('Personalized builds are not packaged')
digest = {}
with zipfile.ZipFile(sys.argv[2], 'x', zipfile.ZIP_DEFLATED) as z:
    for name in files.values():
        data = (build/name).read_bytes()
        digest[name] = hashlib.sha256(data).hexdigest()
        z.writestr(name, data)
    z.writestr('manifest.json', json.dumps(dict(offsets=files,sha256=digest,symbols=found,
        board='Waveshare ESP32-S3-Touch-AMOLED-2.06',idf='v6.0.3',
        muse='5e011153dca517d7f75ac530ab868f083f38880d',hardware_tested=False),indent=2))
    z.write(sdk.parent/'LICENSE','Muse-LICENSE')
    for f in (sdk/'licenses').glob('*.txt'):
        z.write(f,'licenses/'+f.name)
    for name in ['README.md','build-muse.sh','package-muse.py','check.c','export.py',
                 'platformio.ini','src/main.cpp','avatar/muse_pixel.c','avatar/model.h','avatar/cortex.h',
                 'bench.c','bench-graphics.c','graphics.h','snapshot.c','simulate.sh','test-bands.py',
                 'sim/CMakeLists.txt','sim/main/CMakeLists.txt','sim/main/sim.c',
                 'avatar/scene.h','avatar/shell.h','avatar/orb_memory.h','avatar/forecast.h','check-memory.c','export-shell.cjs','integrate.py',
                 'sim/virtual-panel.h','sim/virtualize.py','sim/octal.defaults','run-muse-qemu.sh','sim/panel-png.c',
                 'sim/reference/cortex.h','sim/reference/model.h','SIMULATION.md']:
        z.write(here/name,name)
    if len(sys.argv)>3:
        for item in Path(sys.argv[3]).iterdir():
            if item.is_file() and item.suffix in ('.log','.png'):
                z.write(item,'results/'+item.name)
    # The upstream board script cleans its dependency lock after linking.
    deps = (build/'muse_build.log').read_text().rsplit('NOTE: Processing ',1)[-1]
    deps = [s for s in deps.splitlines() if s.startswith('NOTE: [') and '/' in s]
    z.writestr('components.txt','\n'.join(dict.fromkeys(deps))+'\n')
print(found, digest)
