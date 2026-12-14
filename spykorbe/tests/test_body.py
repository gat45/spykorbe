import unittest
from spykorbe.body.telemetry import parse_gate, parse_aux, catalog_report, encode, replay, REPORTS

GATE = 'status=0 cpu_min_max=1800MHz zones_valides=20 cpu=45000C npu=51000C gpu=42000C mem=8192MiB\nOK: etat comparable\n'

class TestBody(unittest.TestCase):
    def sample(self,t=1000,text=GATE): return parse_gate(text,t,'synthetic-device')
    def test_units(self):
        a=self.sample(); self.assertEqual(a['values']['cpu_temp'],45); self.assertEqual(a['values']['cpu_cap_min'],1800)
        self.assertEqual(encode(a,1000,100,16384),[.45,.51,.42,.5])
    def test_missing(self):
        for change in ('npu=0C','npu=120000C'):
            a=self.sample(text=GATE.replace('npu=51000C',change)); self.assertIsNone(a['values']['npu_temp'])
            with self.assertRaises(ValueError): encode(a,1000,100,16384)
        self.assertIsNone(self.sample(text=GATE.replace('mem=8192MiB','mem=MiB'))['values']['mem_available'])
    def test_aux(self):
        r=parse_aux('ram','MemTotal: 16384 kB\nMemAvailable: 8192 kB\nSwapTotal: 0 kB',1000,'x')
        self.assertEqual(r['values'],{'MemTotal':16.,'MemAvailable':8.,'SwapTotal':0.})
        self.assertEqual(parse_aux('thermal','cpu_max_mc=45000 batt_dc=326',1000,'x')['values'],{'cpu_temp':45.,'battery_temp':32.6})
        self.assertIsNone(parse_aux('thermal','cpu_max_mc=0 batt_dc=',1000,'x')['values']['battery_temp'])
        with self.assertRaises(ValueError): encode(r,1000,100,16384)
        with self.assertRaises(ValueError): parse_aux('ram','MemTotal: 1 kB\nMemAvailable: 2 kB',1000,'x')
    def test_bad_parse(self):
        for text in (GATE+GATE, GATE.splitlines()[0], 'status=2 cpu7_max=1497MHz zone_max=44C -> REFUS'):
            with self.assertRaises(ValueError): self.sample(text=text)
    def test_freshness(self):
        a=self.sample()
        for now in (999,1101):
            with self.assertRaises(ValueError): encode(a,now,100,16384)
        self.assertEqual(len(encode(a,1100,100,16384)),4)
    def test_report_isolation(self):
        for name,(kind,key) in REPORTS.items():
            r=catalog_report(name,{key:{}},'synthetic.json'); self.assertEqual(r['kind'],kind); self.assertFalse(r['live'])
            with self.assertRaises(ValueError): encode(r,1000,100,16384)
            with self.assertRaises(ValueError): replay([r],1000,0,16384)
        self.assertEqual(catalog_report('cache_replay',{'capacity_per_layer':{}},'x')['noncausal_references'],['belady','static_full_trace'])
    def test_shadow(self):
        a=[self.sample(1000),self.sample(2000),self.sample(4000),self.sample(5000,GATE.replace('gpu=42000C','gpu=0C')),self.sample(6000)]
        r=replay(a,1000,0,16384); self.assertFalse(r['actions']); self.assertFalse(r['trained'])
        self.assertEqual([x.get('ticks') for x in r['rows']],[1,2,1,None,1]); self.assertTrue(r['rows'][2]['gap_reset'])
        self.assertEqual(r,replay(a,1000,0,16384))
    def test_stream_identity(self):
        a=self.sample(); b=self.sample(2000); b['device']='other'
        for seq in ([a,a],[self.sample(2000),a],[a,b]):
            with self.assertRaises(ValueError): replay(seq,1000,0,16384)
    def test_refusal_observed_not_authorization(self):
        a=self.sample(text=GATE.replace('status=0','status=2').replace('OK: etat comparable','REFUS: etat non comparable'))
        r=replay([a],1000,0,16384); self.assertTrue(r['rows'][0]['accepted']); self.assertFalse(r['rows'][0]['gate_reported_ok']); self.assertFalse(r['actions'])
    def test_wrong_units_and_bounds(self):
        a=self.sample(); a['units']['cpu_temp']='mC'
        with self.assertRaises(ValueError): encode(a,1000,100,16384)
        with self.assertRaises(ValueError): encode(self.sample(),1000,100,1)

if __name__=='__main__': unittest.main()
