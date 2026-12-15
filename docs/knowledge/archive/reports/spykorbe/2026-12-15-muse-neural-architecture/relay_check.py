"""Synthetic reference check, not a port or performance benchmark."""
from collections import deque
from dataclasses import dataclass
import json, struct, random

FMT = '<QIHHII4I' # timestamp_us, seq, epoch, source, tick, count, 4 words
SIZE = struct.calcsize(FMT)
assert SIZE == 40

@dataclass(frozen=True)
class Frame:
    epoch: int
    seq: int
    tick: int
    bits: int
    def encode(self):
        return struct.pack(FMT, self.tick * 1000000 // 24, self.seq, self.epoch, 1, self.tick, 100, *((self.bits >> (32*k)) & 0xffffffff for k in range(4)))
    @classmethod
    def decode(cls, raw):
        ts, seq, epoch, source, tick, count, *words = struct.unpack(FMT, raw)
        bits = sum(w << (32*k) for k,w in enumerate(words))
        if count != 100 or source != 1 or bits >> count:
            raise ValueError('bad frame')
        return cls(epoch,seq,tick,bits)

class Relay:
    def __init__(self, capacity=64):
        self.q=deque(); self.capacity=capacity; self.drops=0
    def send(self, frame):
        if len(self.q) == self.capacity:
            self.drops += 1; return False
        self.q.append(frame.encode()); return True
    def take(self):
        return Frame.decode(self.q.popleft()) if self.q else None

class Consumer:
    def __init__(self, epoch):
        self.epoch=epoch; self.last=-1; self.gaps=0; self.rejected=0
        self.v=0; self.spikes=0
    def step(self, frame, tick):
        current=0
        if frame is not None:
            if frame.epoch != self.epoch or frame.seq <= self.last or frame.tick != tick-1:
                self.rejected += 1
            else:
                self.gaps += frame.seq-self.last-1; self.last=frame.seq
                current=frame.bits.bit_count()
        self.v=(self.v*3)//4 + current
        if self.v >= 8:
            self.v=0; self.spikes+=1; return 1
        return 0

def main():
    rng=random.Random(42); frames=[]
    for t in range(240):
        bits=sum((rng.random()<0.1)<<i for i in range(100))
        frames.append(Frame(1,t,t,bits))
    linked,unlinked=Consumer(1),Consumer(1)
    q=Relay(); trace=[]; direct=Consumer(1)
    for t, f in enumerate(frames):
        observed=q.take(); trace.append(linked.step(observed,t))
        assert trace[-1] == direct.step(frames[t-1] if t else None,t)
        unlinked.step(None,t)
        assert q.send(f)
    assert linked.spikes>0 and unlinked.spikes==0 and q.drops==0
    assert trace[0]==0
    assert linked.last==238 and linked.gaps==0
    q=Relay(2); assert q.send(frames[0]) and q.send(frames[1]) and not q.send(frames[2]); assert q.drops==1
    assert [q.take().seq,q.take().seq]==[0,1]
    c=Consumer(2); assert c.step(frames[0],1)==0 and c.rejected==1
    c=Consumer(1); c.step(frames[0],1); c.step(frames[0],1); assert c.rejected==1
    c.step(frames[2],3); assert c.gaps==1
    try: Frame.decode(Frame(1,0,0,1<<100).encode())
    except ValueError: pass
    else: raise AssertionError('invalid upper bits accepted')
    d,h,o=40,16,24
    result={'scope':'synthetic, no ESP32, no real SNN source executed','frames':240,'seed':42,'frame_bytes':SIZE,'queue64_bytes_payload':64*SIZE,'bytes_per_s_24Hz':SIZE*24,'linked_spikes':linked.spikes,'disconnected_spikes':unlinked.spikes,'direct_vs_relay_identical':True,'one_tick_delay':True,'checks':['overflow_count','epoch_reject','duplicate_reject','gap_count','padding_bits_reject'],'models':{'rnn_fp32_bytes':4*(h*(d+h+1)+(h+1)*o),'gru_fp32_bytes_single_bias':4*(3*h*(d+h+1)+(h+1)*o),'linear_history8_fp32_bytes':4*((d*8+1)*o),'snn_trace_readout_fp32_bytes':4*((100+d+1)*o)}}
    print(json.dumps(result,indent=2))
if __name__=='__main__': main()
