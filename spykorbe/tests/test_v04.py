import copy
import json
import sys
import unittest
from pathlib import Path
import numpy as np
from spykorbe.core import Cortex, VARIANTS
from spykorbe.core.orbe_q10 import step as q10
from spykorbe.benchmarks.v04 import TASKS, SPLITS, episode, features

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from prototype import Cortex as Legacy


class TestV04(unittest.TestCase):
    def test_exact_trajectory(self):
        rng=np.random.default_rng(42)
        for seed in (11,23,37,51,79):
            for v in VARIANTS:
                a,b=Cortex(v,seed),Legacy(v,seed)
                self.assertTrue(np.array_equal(a.synapses.W,b.W))
                self.assertTrue(np.array_equal(a.synapses.B,b.B))
                for u in rng.uniform(-1,1,(160,4)):
                    self.assertTrue(np.array_equal(a.step(u),b.step(u)))
                    for k in ('v','a','x','y','r','s','trace'):
                        self.assertTrue(np.array_equal(getattr(a.state,k),getattr(b,k)),(v,k))
    def test_snapshot(self):
        rng=np.random.default_rng(22); u=rng.uniform(-1,1,(80,4))
        for v in VARIANTS:
            a=Cortex(v); a.encode(u[:40]); snap=json.loads(json.dumps(a.snapshot()))
            b=Cortex(v); b.restore(snap)
            for x in u[40:]:
                self.assertTrue(np.array_equal(a.step(x),b.step(x)))
            self.assertEqual(a.snapshot(),b.snapshot())
            for key,val in (('ticks',-1),('r',[.5]*100),('s',[2]*100),('v',[float('nan')]*100)):
                bad=copy.deepcopy(snap); bad['state'][key]=val
                before=b.snapshot()
                with self.assertRaises(ValueError): b.restore(bad)
                self.assertEqual(before,b.snapshot())
            with self.assertRaises(ValueError): Cortex(v,12).restore(snap)
    def test_input_and_budget(self):
        for n in (100,200,300):
            c=Cortex('mixed_within',n=n)
            self.assertEqual(np.count_nonzero(c.synapses.W),5*n)
            self.assertFalse(np.any(c.synapses.W[c.kind[:,None]!=c.kind[None,:]]))
            self.assertFalse(np.any(c.synapses.W*c.synapses.sign[None,:]<0))
            self.assertTrue(np.all(c.encode(np.zeros((12,4)))==0))
            before=c.snapshot()
            for u in ([3,0,0,0],[float('nan'),0,0,0],[0]):
                with self.assertRaises(ValueError): c.step(u)
            self.assertEqual(before,c.snapshot())
    def test_q10_scalar_oracle(self):
        rng=np.random.default_rng(9); n=20; w=rng.integers(0,260,(n,n)); p=np.zeros((n,4),dtype=np.uint32)
        for _ in range(100):
            d=rng.integers(0,500,n); expected=[]
            for i,(v,a,s,t) in enumerate(p.tolist()):
                a=(a*963 & 0xffffffff)>>10
                v=((v*830 & 0xffffffff)>>10)+int(d[i])+sum(int(w[i,j])*int(p[j,2]) for j in range(n))
                s=int(v>=1024+a)
                expected.append([0 if s else v,min(640,a+s*142),s,min(1024,((t*865 & 0xffffffff)>>10)+s*560)])
            p=q10(w,p,d); self.assertTrue(np.array_equal(p,expected))
    def test_no_future_feature(self):
        all_ids=[i for ids in SPLITS.values() for i in ids]; self.assertEqual(len(all_ids),len(set(all_ids)))
        for task in TASKS:
            u,y,_=episode(task,1101); changed=u.copy(); changed[100:]=0
            self.assertTrue(np.isfinite(y).all())
            for v in ('linear','history','ssm','mixed'):
                a=features(u,v,11)[0]; b=features(changed,v,11)[0]
                self.assertTrue(np.array_equal(a[:100],b[:100]))

if __name__=='__main__':
    unittest.main()
