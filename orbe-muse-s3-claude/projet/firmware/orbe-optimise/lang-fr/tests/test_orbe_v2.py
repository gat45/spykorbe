"""Run via python test_orbe_v2.py; finite differences, checkpoint, causality."""
import tempfile,unittest
from pathlib import Path
import numpy as np
import orbe_v2_verified as m
class Tests(unittest.TestCase):
    def setUp(self):
        self.c=m.config(V=17,T=4,d=8,L=2,H=2,F=6,r=2,E=3,p=4)
        self.P=m.init(self.c,7);self.x=np.array([[1,2,3,4],[2,5,6,7]]);self.y=self.x+1;self.r=np.ones((2,4,4),np.float32)*.3
    def test_gradients(self):
        loss,g=m.loss_grad(self.P,self.x,self.y,self.c,"soft",self.r,aux=0)
        rng=np.random.default_rng(9)
        for k,w in self.P.items():
            direction=rng.normal(size=w.shape).astype(np.float32);direction/=np.linalg.norm(direction);eps=0.002
            self.P[k]=w+eps*direction;a=m.loss_grad(self.P,self.x,self.y,self.c,"soft",self.r,aux=0)[0]
            self.P[k]=w-eps*direction;b=m.loss_grad(self.P,self.x,self.y,self.c,"soft",self.r,aux=0)[0];self.P[k]=w
            fd=(a-b)/(2*eps);actual=float((g[k]*direction).sum());self.assertLess(abs(fd-actual),.0025,k)
    def test_checkpoint(self):
        with tempfile.TemporaryDirectory() as d:
            f=Path(d)/"p.npz";m.save(f,self.P,self.c);P,c=m.load(f)
            self.assertEqual(self.c,c)
            self.assertTrue(all(np.array_equal(w,P[k]) for k,w in self.P.items()))
            self.assertTrue(np.array_equal(m.forward(P,self.x,c)[0],m.forward(self.P,self.x,c)[0]))
            del P["a_1_2"];m.save(f,P,c)
            with self.assertRaises(ValueError):m.load(f)
    def test_causal(self):
        a=m.forward(self.P,self.x,self.c)[0];x=self.x.copy();x[:,-1]=8;b=m.forward(self.P,x,self.c)[0];np.testing.assert_array_equal(a[:,:-1],b[:,:-1])
    def test_ple_and_snn(self):
        a=m.forward(self.P,self.x,self.c)[0];P={k:v.copy() for k,v in self.P.items()};P["ple_1"]*=0
        self.assertGreater(float(abs(a-m.forward(P,self.x,self.c)[0]).max()),.0001)
        self.assertGreater(float(abs(a-m.forward(self.P,self.x,self.c,self.r)[0]).max()),.0001)
    def test_quant(self):
        q,p,n=m.quantize(self.P);self.assertEqual(n,sum(a.nbytes+(0 if b is None else b.nbytes) for a,b in p.values()));self.assertTrue(all(np.isfinite(w).all() for w in q.values()))
        for k,(a,b) in p.items():
            if b is None:continue
            u=np.empty(a.size*2,np.uint8);u[::2]=a&15;u[1::2]=a>>4
            z=((u.astype(np.int16)^8)-8).reshape(-1,32)*b[:,None]
            np.testing.assert_array_equal(z.ravel()[:q[k].size],q[k].ravel())
    def test_nonfinite(self):
        r=self.r.copy();r[0,0,0]=np.nan
        with self.assertRaises(ValueError):m.forward(self.P,self.x,self.c,r)
    def test_true_shared(self):
        for l in range(self.c["L"]):
            self.assertIn(f"base_{l}",self.P)
            self.assertFalse(any(k.startswith(f"base_{l}_") for k in self.P))
if __name__=="__main__":unittest.main()
