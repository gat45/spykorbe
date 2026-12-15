import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from spykorbe.body.qualify import GATE_BLOB, UNITS, audit, qualify, strict_json, windows


def fixture(n=120, offset=0, failed=(), missing=(), duration=200, step=10000):
    samples, events = [], []
    for i in range(n):
        start = offset+i*step; end = start+duration
        e = dict(start_ms=start,end_ms=end,ok=i not in failed)
        if i in failed:
            e['error'] = 'TimeoutExpired'; events.append(e); continue
        verdict = i % 3 != 0; e['gate_reported_ok'] = verdict; events.append(e)
        values = dict(thermal_status=0,cpu_cap_min=1632,zones_valid=64,cpu_temp=41.7,npu_temp=41.1,gpu_temp=41.8,mem_available=6476)
        if i in missing: values['gpu_temp'] = None
        samples.append(dict(schema=1,kind='measurement',source='hexora:thermal_gate/v3',device='synthetic',observed_ms=end,
            units=dict(UNITS),values=values,gate_reported_ok=verdict,
            capture=dict(start_ms=start,end_ms=end,duration_ms=duration,clock='host_unix_ms',gate_blob=GATE_BLOB)))
    return samples, events


def qualify_fixture(samples,events,pilot=False):
    return qualify(samples,events,len(events),10000,2000,16384,pilot)


class TestQualify(unittest.TestCase):
    def test_exact_windows_and_refusal(self):
        s,e=fixture(); r=qualify_fixture(s,e)
        self.assertEqual((r['valid'],r['eligible_windows'],r['gate_refusals']),(120,98,40))
        self.assertEqual(r['issues'],[])
    def test_gap_and_missing(self):
        s,e=fixture(failed=(50,),missing=(90,)); r=qualify_fixture(s,e)
        self.assertEqual(r['segment_lengths'],[50,39,29]); self.assertEqual(r['eligible_windows'],52)
        self.assertIn('fewer_than_60_forecast_windows',r['issues'])
        self.assertEqual((r['failed_attempts'],r['missing_channels']),(1,1))
    def test_mismatch_and_truncation(self):
        s,e=fixture()
        for a,b,n in ((s[:-1],e,120),(s,e[:-1],120),(s,e,121)):
            with self.assertRaises(ValueError): qualify(a,b,n,10000,2000,16384)
        s[2]['gate_reported_ok']=not s[2]['gate_reported_ok']
        with self.assertRaises(ValueError): qualify_fixture(s,e)
    def test_bad_metadata(self):
        for key,value in (('gate_blob','different'),('clock','other'),('duration_ms',9999)):
            s,e=fixture(); s[1]['capture'][key]=value
            with self.assertRaises(ValueError): qualify_fixture(s,e)
    def test_hidden_failure(self):
        s,e=fixture(failed=(1,),step=5000)
        with self.assertRaisesRegex(ValueError,'hidden'): qualify_fixture(s,e)
    def test_quality_failures(self):
        s,e=fixture(missing=tuple(range(15)),duration=6000); r=qualify_fixture(s,e)
        self.assertIn('valid_fraction_below_90_percent',r['issues']); self.assertIn('capture_p95_above_half_cadence',r['issues'])
        s,e=fixture(30,step=20000); r=qualify_fixture(s,e,True)
        self.assertIn('start_cadence_below_90_percent',r['issues']); self.assertIn('pilot_has_no_forecast_window',r['issues'])
    def test_json_strict(self):
        for text in ('{"a":1,"a":2}','{"a":NaN}','{"a":Infinity}'):
            with self.assertRaises(ValueError): strict_json(text)
    def test_horizon_jitter(self):
        self.assertEqual(windows([list(range(0,1200000,10000))],10000,2000),98)
        self.assertEqual(windows([list(range(0,1440000,12000))],10000,2000),0)
    def make_dataset(self,root):
        cfg=dict(kind='synthetic',cadence_ms=10000,tolerance_ms=2000,memory_scale_mib=16384,splits={})
        for i,name in enumerate(('pilot','train1','train2','validation1','validation2','test1','test2')):
            n=30 if i==0 else 120; s,e=fixture(n,offset=i*2000000)
            path=root/(name+'.jsonl')
            for f,rows in ((path,s),(path.with_suffix('.jsonl.events.jsonl'),e)):
                f.write_text(''.join(json.dumps(r)+'\n' for r in rows),encoding='utf-8')
            entry=dict(file=path.name,attempts=n)
            if i==0: cfg['pilot']=entry
            else: cfg['splits'].setdefault(name[:-1],[]).append(entry)
        return cfg
    def test_dataset_and_pilot_exclusion(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d); cfg=self.make_dataset(root); r,m=audit(cfg,root)
            self.assertTrue(r['eligible']); self.assertFalse(r['physical_identity_verified']); self.assertEqual(len(r['sessions']),7)
            self.assertEqual(m['splits']['train'],['train1.jsonl','train2.jsonl']); self.assertNotIn('pilot',m['splits'])
            cfg['splits']['test'][1]=cfg['splits']['train'][0]
            with self.assertRaisesRegex(ValueError,'duplicate'): audit(cfg,root)
    def test_pilot_only(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d); cfg=self.make_dataset(root); cfg.pop('splits')
            r,m=audit(cfg,root,True); self.assertTrue(r['eligible']); self.assertIsNone(m)
            self.assertEqual(r['mode'],'pilot'); self.assertEqual(r['sessions'][0]['eligible_windows'],8)
            c=root/'config.json'; c.write_text(json.dumps(cfg))
            result=subprocess.run([sys.executable,'-m','spykorbe.body.qualify',str(c),'--report',str(root/'pilot-report.json'),'--pilot-only'],capture_output=True,text=True)
            self.assertEqual(result.returncode,0,result.stderr)
            self.assertTrue((root/'pilot-report.json').exists())
    def test_overlap_and_path(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d); cfg=self.make_dataset(root); cfg['splits']['train'].reverse()
            with self.assertRaisesRegex(ValueError,'overlapping'): audit(cfg,root)
            cfg=self.make_dataset(root); cfg['pilot']['file']='../outside.jsonl'
            with self.assertRaisesRegex(ValueError,'outside'): audit(cfg,root)
    def test_cli_writes_manifest_only_if_eligible(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d); cfg=self.make_dataset(root); c=root/'config.json'; c.write_text(json.dumps(cfg))
            cmd=[sys.executable,'-m','spykorbe.body.qualify',str(c),'--report',str(root/'report.json'),'--manifest',str(root/'model.json')]
            r=subprocess.run(cmd,capture_output=True,text=True); self.assertEqual(r.returncode,0,r.stderr)
            self.assertTrue((root/'model.json').exists())
            for f in ('model.json','report.json'): (root/f).unlink()
            s,e=fixture(120,offset=12000000,missing=tuple(range(15)))
            for f,rows in (('test2.jsonl',s),('test2.jsonl.events.jsonl',e)):
                (root/f).write_text(''.join(json.dumps(x)+'\n' for x in rows))
            r=subprocess.run(cmd,capture_output=True,text=True); self.assertEqual(r.returncode,1,r.stderr)
            self.assertFalse((root/'model.json').exists()); self.assertFalse(json.loads((root/'report.json').read_text())['eligible'])

if __name__ == '__main__': unittest.main()
