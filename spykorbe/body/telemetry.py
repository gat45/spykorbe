"""Passive adapters for Hexora exports; no ADB, subprocess, writes to device or actions."""
import argparse
import json
import math
import re
from pathlib import Path

UNITS = {"thermal_status":"index", "cpu_cap_min":"MHz", "zones_valid":"count",
         "cpu_temp":"degC", "npu_temp":"degC", "gpu_temp":"degC", "mem_available":"MiB"}
CHANNELS = ("cpu_temp", "npu_temp", "gpu_temp", "mem_available")
GATE = re.compile(r"status=(\?|\d+) cpu_min_max=(\d+)MHz zones_valides=(\d+) cpu=(\d+)C npu=(\d+)C gpu=(\d+)C mem=(\d*)MiB")
REPORTS = {"tracepoints":("capability", "evenements_trouves"),
           "ufs_capacity":("historical_benchmark", "courbe_profondeur"),
           "storage_oracle":("offline_analysis", "traces"),
           "storage_oracle_audit":("offline_analysis", "coactivation"),
           "extended_map":("code_analysis", "preuves_dans_notre_arbre"),
           "cache_replay":("offline_replay", "capacity_per_layer")}


def _timestamp(value):
    if type(value) is not int or value < 0:
        raise ValueError("timestamp must be nonnegative integer milliseconds")
    return value


def parse_gate(text, observed_ms, device):
    """Parse thermal_gate.sh v3 output. Timestamp and device come from capture metadata."""
    _timestamp(observed_ms)
    if not isinstance(device,str) or not device.strip():
        raise ValueError("device identity required")
    matches = [GATE.fullmatch(line.strip()) for line in text.splitlines()]
    matches = [m for m in matches if m]
    verdicts = [x.strip() for x in text.splitlines() if x.strip() in
                ("OK: etat comparable", "REFUS: etat non comparable")]
    if len(matches) != 1 or len(verdicts) != 1:
        raise ValueError("expected one v3 gate reading and one verdict")
    status, cap, zones, cpu, npu, gpu, mem = matches[0].groups()
    status = int(status) if status != "?" else None
    if status is not None and not 0 <= status <= 6:
        status = None
    def temperature(raw):
        v = int(raw)
        return v/1000 if 0 < v < 120000 else None
    values = dict(thermal_status=status, cpu_cap_min=int(cap) or None, zones_valid=int(zones),
                  cpu_temp=temperature(cpu), npu_temp=temperature(npu), gpu_temp=temperature(gpu),
                  mem_available=int(mem) if mem else None)
    if values["zones_valid"] == 0:
        for k in CHANNELS[:3]: values[k] = None
    return {"schema":1,"kind":"measurement","source":"hexora:thermal_gate/v3",
            "device":device,"observed_ms":observed_ms,"values":values,"units":dict(UNITS),
            "gate_reported_ok":verdicts[0].startswith("OK:")}



def parse_aux(name, text, observed_ms, device):
    """Additional passive exports, not part of the four-channel gate stream."""
    _timestamp(observed_ms)
    if not isinstance(device,str) or not device.strip():
        raise ValueError("device identity required")
    if name == "ram":
        values={}
        for key in ("MemTotal","MemAvailable","SwapTotal"):
            matches=re.findall(r"^"+key+r":\s*(\d+)\s+kB\s*$",text,re.M)
            if len(matches)>1: raise ValueError("ambiguous meminfo")
            values[key]=int(matches[0])/1024 if matches else None
        if values["MemTotal"] is not None and values["MemAvailable"] is not None and values["MemAvailable"]>values["MemTotal"]:
            raise ValueError("available RAM exceeds total")
        units={k:"MiB" for k in values}
    elif name == "thermal":
        m=re.fullmatch(r"cpu_max_mc=(\d+) batt_dc=(-?\d*)",text.strip())
        if m is None: raise ValueError("thermal probe format mismatch")
        cpu,batt=m.groups(); cpu=int(cpu); batt=int(batt)/10 if batt not in ("","-") else None
        values={"cpu_temp":cpu/1000 if 0<cpu<120000 else None,"battery_temp":batt if batt is not None and -40<=batt<=100 else None}
        units={k:"degC" for k in values}
    else: raise ValueError("unknown auxiliary source")
    return {"schema":1,"kind":"measurement","source":"hexora:aux/"+name,"device":device,
            "observed_ms":observed_ms,"values":values,"units":units}


def catalog_report(name, data, source):
    """Classify an existing export without promoting it to live telemetry."""
    if name not in REPORTS or not isinstance(data,dict) or not isinstance(source,str) or not source:
        raise ValueError("unknown report or source")
    kind, key = REPORTS[name]
    if key not in data or not isinstance(data[key], (list,dict)):
        raise ValueError("report signature missing")
    result = {"schema":1,"kind":kind,"report":name,"source":source,"live":False,
              "reported_date":data.get("date"),"payload":data}
    if name == "cache_replay":
        result["noncausal_references"] = ["belady", "static_full_trace"]
    if name == "tracepoints":
        result["event_names_only"] = True
    return result


def encode(sample, as_of_ms, ttl_ms, memory_scale_mib):
    """Four NEW channels, not the four features of the old thermal predictor."""
    now = _timestamp(as_of_ms)
    if type(ttl_ms) is not int or ttl_ms <= 0:
        raise ValueError("positive TTL required")
    if type(memory_scale_mib) not in (int,float) or not math.isfinite(memory_scale_mib) or memory_scale_mib <= 0:
        raise ValueError("positive explicit memory scale required")
    if sample.get("schema") != 1 or sample.get("kind") != "measurement" or sample.get("source") != "hexora:thermal_gate/v3" or sample.get("units") != UNITS:
        raise ValueError("measurement contract mismatch")
    stamp = _timestamp(sample["observed_ms"])
    if not 0 <= now-stamp <= ttl_ms:
        raise ValueError("stale or future sample")
    values = sample["values"]
    raw = [values.get(k) for k in CHANNELS]
    if any(type(v) not in (int,float) or not math.isfinite(v) for v in raw):
        raise ValueError("missing or nonfinite channel")
    if any(not 0 < v < 120 for v in raw[:3]) or raw[3] < 0:
        raise ValueError("channel outside physical contract")
    u = [v/100 for v in raw[:3]] + [raw[3]/memory_scale_mib]
    if any(not 0 <= v <= 2 for v in u):
        raise ValueError("channel outside Cortex bound; no silent clipping")
    return u


def replay(records, cadence_ms, tolerance_ms, memory_scale_mib):
    """Fresh untrained cortex, one step per observation, reset after gaps/missing values."""
    from ..core import Cortex
    if type(cadence_ms) is not int or cadence_ms <= 0 or type(tolerance_ms) is not int or not 0 <= tolerance_ms < cadence_ms:
        raise ValueError("invalid cadence")
    c = Cortex("mixed", seed=11); last = None; device = None; rows = []
    for sample in records:
        if sample.get("kind") != "measurement":
            raise ValueError("offline evidence cannot enter cortex")
        t = _timestamp(sample["observed_ms"])
        d = sample.get("device")
        if not isinstance(d,str) or not d.strip() or (device is not None and d != device):
            raise ValueError("mixed or missing device identity")
        device = d
        if last is not None and t <= last:
            raise ValueError("timestamps not strictly increasing")
        gap = last is not None and abs(t-last-cadence_ms) > tolerance_ms
        if gap: c.reset()
        last = t
        try:
            u = encode(sample,t,cadence_ms,memory_scale_mib)
        except ValueError as exc:
            c.reset(); rows.append({"observed_ms":t,"accepted":False,"reason":str(exc)}); continue
        spikes = c.step(u)
        rows.append({"observed_ms":t,"accepted":True,"gap_reset":gap,
                     "spikes":int(spikes.sum()),"trace_mean":float(c.state.trace.mean()),
                     "gate_reported_ok":sample.get("gate_reported_ok"),"ticks":c.state.ticks})
    return {"mode":"offline_shadow","trained":False,"actions":False,"channels":CHANNELS,"rows":rows}


def main():
    p=argparse.ArgumentParser(description=__doc__); sub=p.add_subparsers(dest="cmd",required=True)
    g=sub.add_parser("gate"); g.add_argument("file",type=Path); g.add_argument("--observed-ms",type=int,required=True); g.add_argument("--device",required=True)
    x=sub.add_parser("aux"); x.add_argument("kind",choices=("ram","thermal")); x.add_argument("file",type=Path); x.add_argument("--observed-ms",type=int,required=True); x.add_argument("--device",required=True)
    r=sub.add_parser("report"); r.add_argument("kind",choices=REPORTS); r.add_argument("file",type=Path)
    s=sub.add_parser("replay"); s.add_argument("file",type=Path); s.add_argument("--cadence-ms",type=int,required=True); s.add_argument("--tolerance-ms",type=int,default=0); s.add_argument("--memory-scale-mib",type=float,required=True)
    a=p.parse_args(); text=a.file.read_text(encoding="utf-8-sig")
    if a.cmd=="gate": out=parse_gate(text,a.observed_ms,a.device)
    elif a.cmd=="aux": out=parse_aux(a.kind,text,a.observed_ms,a.device)
    elif a.cmd=="report": out=catalog_report(a.kind,json.loads(text),a.file.name)
    else: out=replay([json.loads(line) for line in text.splitlines() if line.strip()],a.cadence_ms,a.tolerance_ms,a.memory_scale_mib)
    print(json.dumps(out,ensure_ascii=True,allow_nan=False))


if __name__=="__main__": main()
