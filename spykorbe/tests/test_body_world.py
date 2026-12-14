import unittest
import numpy as np
from spykorbe.body.telemetry import CHANNELS, UNITS
from spykorbe.cognition.body_world import segments, features, design, fit, predict, demo, evaluate, forecast_last


def records(start=0,n=50):
    return [dict(schema=1,kind='measurement',source='hexora:thermal_gate/v3',device='test',observed_ms=start+i*1000,units=dict(UNITS),values=dict(zip(CHANNELS,[40+i/10,41,42,9000]))) for i in range(n)]


class TestWorld(unittest.TestCase):
    def test_causal(self):
        u=np.random.default_rng(1).uniform(.1,.8,(60,4)); v=u.copy(); v[31:]=0
        for name in ('history','snn','history_snn'):
            self.assertTrue(np.array_equal(features(u,name)[:31],features(v,name)[:31]))
    def test_windows(self):
        r=records(); r[25]['values']['gpu_temp']=None
        runs=segments(r,1000,0,16384); self.assertEqual(list(map(len,runs)),[25,24])
        X,Y,P=design(runs,'history',11,1000,0)
        self.assertEqual(len(X),5); self.assertAlmostEqual(Y[0,2,0],.422)
        self.assertAlmostEqual(P[0,0,0],.407)
    def test_bad_contract(self):
        for bad in (dict(kind='offline_analysis'),dict(observed_ms=0),dict(device='other'),dict(units={})):
            r=records(); r[1].update(bad)
            with self.assertRaises(ValueError): segments(r,1000,0,16384)
    def test_no_session_overlap(self):
        s={'train':[records(0)],'validation':[records(40000)],'test':[records(100000)]}
        with self.assertRaises(ValueError): evaluate(s,1000,0,16384,'synthetic')
    def test_constant_columns(self):
        x=np.ones((50,8)); y=np.ones((50,3,4))*.5
        self.assertTrue(np.array_equal(predict(x,fit(x,y,.01)),y))
    def test_demo(self):
        a=demo(); b=demo(); self.assertEqual(a,b); self.assertFalse(a['actions']); self.assertEqual(a['kind'],'synthetic')
        self.assertEqual(len(a['results']),8); self.assertEqual({r['windows'] for r in a['results']},{436})
        self.assertTrue(all(np.isfinite(r['mae_normalized']) for r in a['results']))
        best=min(a['results'],key=lambda x:x['validation_mae']); self.assertEqual(a['selected'],{'variant':best['variant'],'seed':best['seed']})
    def test_forecast(self):
        model=demo(); r=records(7000000)
        for x in r: x['device']='synthetic'
        t=r[-1]['observed_ms']; y=forecast_last(model,r,t,1000)
        self.assertFalse(y['actions']); self.assertEqual([x['target_ms'] for x in y['forecasts']],[t+1000,t+5000,t+15000])
        with self.assertRaises(ValueError): forecast_last(model,r,t+1001,1000)
        with self.assertRaises(ValueError): forecast_last(model,r[-3:],t,1000)
        with self.assertRaises(ValueError): forecast_last(model,records(7000000),t,1000)

if __name__=='__main__': unittest.main()
