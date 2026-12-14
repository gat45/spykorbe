"""Optional bounded host capture of the audited Hexora gate, without root or writes to the device."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import time
from .telemetry import parse_gate

GATE_BLOB = 'd1c086efd568c9b4ec31fa56266323b7b6a08de2'


def verify_script(raw):
    blob=hashlib.sha1(b'blob '+str(len(raw)).encode()+b'\0'+raw).hexdigest()
    if blob != GATE_BLOB: raise ValueError('gate script differs from audited version')
    return raw


def capture_once(raw, serial, alias, timeout_ms, runner=subprocess.run):
    verify_script(raw)
    if not serial or not alias or any(c.isspace() for c in serial) or serial.startswith('-'):
        raise ValueError('explicit serial and device alias required')
    start=time.time_ns()//1000000; mono=time.monotonic_ns()
    try:
        result=runner(['adb','-s',serial,'shell','-T','sh','-s'],input=raw,capture_output=True,timeout=timeout_ms/1000,check=False)
        end=time.time_ns()//1000000; duration=(time.monotonic_ns()-mono)//1000000
        if end<start or duration>timeout_ms or result.returncode not in (0,1):
            raise ValueError('capture time or exit status invalid')
        sample=parse_gate(result.stdout.decode('utf-8'),end,alias)
        if sample['gate_reported_ok'] != (result.returncode==0): raise ValueError('gate verdict/exit mismatch')
        sample['capture']={'start_ms':start,'end_ms':end,'duration_ms':duration,'clock':'host_unix_ms','gate_blob':GATE_BLOB}
        return sample,{'start_ms':start,'end_ms':end,'ok':True,'gate_reported_ok':sample['gate_reported_ok']}
    except (OSError,ValueError,subprocess.TimeoutExpired) as exc:
        return None,{'start_ms':start,'end_ms':time.time_ns()//1000000,'ok':False,'error':type(exc).__name__}


def main():
    p=argparse.ArgumentParser(description=__doc__); p.add_argument('--gate',type=Path,required=True)
    p.add_argument('--serial',required=True); p.add_argument('--device',required=True)
    p.add_argument('--count',type=int,required=True); p.add_argument('--interval-ms',type=int,default=10000)
    p.add_argument('--timeout-ms',type=int,default=8000); p.add_argument('--output',type=Path,required=True); a=p.parse_args()
    if not 1<=a.count<=3600 or not 5000<=a.interval_ms or not 0<a.timeout_ms<a.interval_ms: p.error('invalid bounded capture schedule')
    raw=verify_script(a.gate.read_bytes()); log=a.output.with_suffix(a.output.suffix+'.events.jsonl')
    if a.output.exists() or log.exists(): p.error('capture files must not exist')
    with a.output.open('x',encoding='utf-8') as out, log.open('x',encoding='utf-8') as events:
        for i in range(a.count):
            begin=time.monotonic(); sample,event=capture_once(raw,a.serial,a.device,a.timeout_ms)
            events.write(json.dumps(event)+'\n'); events.flush()
            if sample is not None: out.write(json.dumps(sample,allow_nan=False)+'\n'); out.flush()
            if i+1<a.count: time.sleep(max(0,a.interval_ms/1000-(time.monotonic()-begin)))


if __name__=='__main__': main()
