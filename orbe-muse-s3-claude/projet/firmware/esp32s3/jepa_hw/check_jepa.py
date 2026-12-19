"""Host check: the C inference (jepa_hw_infer.h) matches torch on a real log sequence."""
import sys, subprocess, numpy as np, torch
from pathlib import Path
here = Path(__file__).resolve().parent; sys.path.insert(0, str(here))
import jepa
run, log, cc = Path(sys.argv[1]), sys.argv[2], sys.argv[3:]
ck = torch.load(run / 'jepa.pt', weights_only=False); g = ck['args']
jepa.export(type('A', (), {'run': str(run), 'header': str(here / 'jepa_hw_weights.h')}))
s = jepa.parse(log)[:g['W'] + 5]
enc = jepa.Enc(g['W'], len(jepa.FEATS), g['D'], g['Hd']); enc.load_state_dict(ck['enc'])
pred = jepa.Pred(g['D'], g['Hd']); pred.load_state_dict(ck['pred'])
x = torch.tensor(((s[-g['W']:] - ck['mu']) / ck['sd'])[None], dtype=torch.float32)
want = pred(enc(x)).detach().numpy()[0]
c = here / 'check_jepa_data.h'
c.write_text(f'#define N {len(s)}\nstatic const float seq[N][HWJ_F]={{' +
             ','.join('{' + ','.join(f'{v:.8e}f' for v in r) + '}' for r in s) + '};\n'
             'static const float want[HWJ_D]={' + ','.join(f'{v:.8e}f' for v in want) + '};\n')
src = here / 'check_jepa.c'
src.write_text('#include <stdio.h>\n#include "jepa_hw_infer.h"\n#include "check_jepa_data.h"\n'
               'int main(void){static HwJepa j; float z[HWJ_D]; int ready=0;\n'
               ' for(int t=0;t<N;t++) ready=hwj_step(&j,seq[t],z);\n'
               ' float e=0; for(int i=0;i<HWJ_D;i++){float d=fabsf(z[i]-want[i]); if(d>e)e=d;}\n'
               ' printf("max_abs_err=%g ready=%d surprise=%g\\n",e,ready,j.surprise);\n'
               ' return !(e<1e-4f && ready);}\n')
exe = Path(cc[0]) if cc else here / 'check_jepa.exe'
r = subprocess.run(['gcc', '-std=c11', '-O2', '-Wall', '-Wextra', '-Werror', f'-I{here}', str(src), '-lm', '-o', str(exe)])
sys.exit(r.returncode or subprocess.run([str(exe)]).returncode)
