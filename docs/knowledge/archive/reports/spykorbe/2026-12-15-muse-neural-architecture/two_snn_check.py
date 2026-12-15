"""Two toy LIF networks, with delayed packed-spike relay. Not GENESIS code."""
import random, json
from relay_check import Frame, Relay

class LIF:
    def __init__(self,n,threshold):
        self.n=n; self.threshold=threshold; self.v=[0]*n; self.spikes=[0]*n
    def step(self,drive):
        prev=self.spikes
        v=[(self.v[i]*3)//4 + drive[i] + 2*prev[(i-1)%self.n] for i in range(self.n)]
        self.spikes=[int(x>=self.threshold) for x in v]
        self.v=[0 if s else x for x,s in zip(v,self.spikes)]
        return self.spikes.copy()

def group_drive(bits):
    return [sum((bits>>i)&1 for i in range(k,100,8))*3 for k in range(8)]

def main():
    src=LIF(100,16); dst=LIF(8,12); ref=LIF(8,12); control=LIF(8,12)
    q=Relay(); rng=random.Random(42); prev=0; a=b=c=0
    for t in range(240):
        f=q.take()
        assert f is None if t==0 else f.tick==t-1 and f.bits==prev
        got=dst.step(group_drive(f.bits if f else 0))
        expected=ref.step(group_drive(prev))
        assert got==expected and dst.v==ref.v
        b+=sum(got); c+=sum(control.step([0]*8))
        if t==0: assert sum(got)==0
        z=src.step([rng.randrange(10) for _ in range(100)])
        a+=sum(z); prev=sum(s<<i for i,s in enumerate(z))
        assert q.send(Frame(1,t,t,prev))
    assert a and b and not c and q.drops==0
    print(json.dumps({'scope':'toy recurrent LIF networks on host, not GENESIS or firmware','source_neurons':100,'destination_neurons':8,'ticks':240,'seed':42,'source_spikes':a,'destination_spikes':b,'disconnected_destination_spikes':c,'direct_vs_relay_identical_states':True,'one_tick_delay':True,'queue_drops':q.drops},indent=2))
if __name__=='__main__': main()
