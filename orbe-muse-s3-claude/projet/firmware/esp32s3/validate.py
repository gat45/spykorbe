"""Host-only comparison. One row per task and group of three independent seeds."""
from pathlib import Path
import hashlib, subprocess, tempfile
import csv, sys
root=Path(__file__).resolve().parent
print("task,seed,rls,pop,mse,mae,max_abs,mse_over_hold,coverage,steps200,trials")
with tempfile.TemporaryDirectory() as work:
    for rls in (0,1):
        for pop in (0,100,200):
            binary=Path(work)/'bench'
            flags=['gcc','-O3','-DREPORT','-DRUNS=3','-DCHECK_TRIAL_HISTORY',
                   f'-DORB_RLS38={rls}',f'-DPOP={pop}','-Iavatar']
            header=subprocess.check_output(flags+['-E','-P','-x','c','-'],cwd=root,input=b'#include "cortex.h"\n')
            print('profile',rls,pop,'preprocessed',hashlib.sha256(header).hexdigest(),file=sys.stderr)
            # Compile the bench once per variant. Pass the seed group at runtime.
            subprocess.run(flags+['bench.c','-lm','-o',binary],cwd=root,check=True)
            for group in range(8,24):
                rows=subprocess.check_output([binary,str(group)],text=True)
                for row in csv.reader(rows.splitlines()):
                    assert len(row)==11 and float(row[8])==1
                    assert pop!=100 or int(row[9])==0
                    assert pop!=200 or int(row[9])==3*2048
                    row[1]=str(group)
                    print(','.join(row),flush=True)
