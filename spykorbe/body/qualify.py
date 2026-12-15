"""Offline P7.3 preflight for capture_gate v3 exports; never contacts a device."""
import argparse
import hashlib
import json
import math
from pathlib import Path

GATE_BLOB = 'd1c086efd568c9b4ec31fa56266323b7b6a08de2'
UNITS = dict(thermal_status='index', cpu_cap_min='MHz', zones_valid='count',
             cpu_temp='degC', npu_temp='degC', gpu_temp='degC', mem_available='MiB')
CHANNELS = ('cpu_temp', 'npu_temp', 'gpu_temp', 'mem_available')
SPLITS = ('train', 'validation', 'test')
HISTORY, HORIZONS = 8, (1, 5, 15)


def require(ok, message):
    if not ok:
        raise ValueError(message)


def integer(v):
    return type(v) is int and v >= 0


def finite(v):
    return type(v) in (int, float) and math.isfinite(v)


def strict_json(text):
    def pairs(items):
        d = {}
        for k, v in items:
            require(k not in d, 'duplicate JSON key')
            d[k] = v
        return d
    def invalid(value):
        raise ValueError('nonfinite JSON constant: ' + value)
    return json.loads(text, object_pairs_hook=pairs, parse_constant=invalid)


def read_rows(path):
    require(0 < path.stat().st_size <= 16_000_000, 'file size outside contract')
    raw = path.read_bytes()
    require(0 < len(raw) <= 16_000_000, 'file size outside contract')
    rows = [strict_json(line) for line in raw.decode('utf-8-sig').splitlines() if line.strip()]
    require(rows and all(isinstance(r, dict) for r in rows), 'empty or invalid JSONL')
    return rows, hashlib.sha256(raw).hexdigest()


def windows(runs, cadence, tolerance):
    return sum(all(abs(run[i+h]-run[i]-h*cadence) <= tolerance for h in HORIZONS)
               for run in runs for i in range(HISTORY-1, len(run)-max(HORIZONS)))


def qualify(samples, events, attempts, cadence, tolerance, scale, pilot=False):
    require(type(attempts) is int and 30 <= attempts <= 3600, 'planned attempt count')
    require(len(events) == attempts, 'event count differs from plan')
    require(samples, 'no successful capture')
    device = samples[0].get('device')
    require(isinstance(device, str) and device.strip(), 'device alias required')
    pos = 0; last_end = -1; previous_sample = None; failed_since = False
    previous_start = None; regular_starts = 0
    runs = []; run = []; durations = []; valid = refused = missing = 0
    for e in events:
        start, end = e.get('start_ms'), e.get('end_ms')
        require(integer(start) and integer(end) and last_end <= start <= end and end > last_end,
                'event chronology invalid')
        if previous_start is not None:
            regular_starts += abs(start-previous_start-cadence) <= tolerance
        previous_start = start; last_end = end
        require(type(e.get('ok')) is bool, 'event ok must be boolean')
        if not e['ok']:
            require(isinstance(e.get('error'), str) and e['error'], 'missing failure reason')
            failed_since = True
            continue
        require(pos < len(samples), 'successful event without sample')
        s = samples[pos]; pos += 1
        c = s.get('capture', {}); v = s.get('values', {})
        require(type(s.get('schema')) is int and s['schema'] == 1 and s.get('kind') == 'measurement'
                and s.get('source') == 'hexora:thermal_gate/v3' and s.get('units') == UNITS
                and s.get('device') == device and integer(s.get('observed_ms'))
                and s['observed_ms'] == end, 'sample contract mismatch')
        require(isinstance(c, dict) and isinstance(v, dict) and c.get('clock') == 'host_unix_ms'
                and c.get('gate_blob') == GATE_BLOB and c.get('start_ms') == start
                and c.get('end_ms') == end and integer(c.get('duration_ms')), 'capture metadata mismatch')
        duration = c['duration_ms']; durations.append(duration)
        require(abs(duration-(end-start)) <= 100, 'wall/monotonic clock discrepancy')
        verdict = s.get('gate_reported_ok')
        require(type(verdict) is bool and type(e.get('gate_reported_ok')) is bool
                and verdict == e['gate_reported_ok'], 'gate verdict mismatch')
        refused += not verdict
        adjacent = previous_sample is not None and abs(end-previous_sample-cadence) <= tolerance
        require(not (failed_since and adjacent), 'failure would be hidden inside model cadence')
        previous_sample = end; failed_since = False
        raw = [v.get(k) for k in CHANNELS]
        good = all(finite(x) for x in raw) and all(0 < x < 120 for x in raw[:3]) and 0 <= raw[3] <= 2*scale
        if not adjacent or not good:
            if run: runs.append(run)
            run = []
        if good:
            valid += 1; run.append(end)
        else:
            missing += 1
    require(pos == len(samples), 'sample without successful event')
    if run: runs.append(run)
    p95 = sorted(durations)[math.ceil(.95*len(durations))-1]
    count = windows(runs, cadence, tolerance)
    issues = []
    if valid/attempts < .9: issues.append('valid_fraction_below_90_percent')
    if p95 > cadence/2: issues.append('capture_p95_above_half_cadence')
    if regular_starts/(attempts-1) < .9: issues.append('start_cadence_below_90_percent')
    if pilot and count < 1: issues.append('pilot_has_no_forecast_window')
    if not pilot and count < 60: issues.append('fewer_than_60_forecast_windows')
    return dict(device=device, start_ms=events[0]['start_ms'], end_ms=last_end,
                attempts=attempts, successful=pos, valid=valid, missing_channels=missing,
                failed_attempts=attempts-pos, gate_refusals=refused, capture_p95_ms=p95,
                regular_start_fraction=regular_starts/(attempts-1),
                segment_lengths=list(map(len, runs)), eligible_windows=count, issues=issues)


def settings(config):
    cadence, tolerance, scale = (config[k] for k in ('cadence_ms','tolerance_ms','memory_scale_mib'))
    require(integer(cadence) and cadence >= 5000 and integer(tolerance) and tolerance <= cadence//3,
            'cadence/tolerance outside capture protocol')
    require(finite(scale) and scale > 0, 'invalid memory scale')
    require(config.get('kind') in ('synthetic','observed_unverified'), 'explicit dataset kind required')
    return cadence, tolerance, scale


def read_session(entry, root, cadence, tolerance, scale, split):
    name = entry['file']; path = (root/name).resolve()
    require(path.is_relative_to(root) and path.suffix == '.jsonl', 'session outside dataset root')
    eventpath = path.with_suffix(path.suffix+'.events.jsonl').resolve()
    require(eventpath.is_relative_to(root), 'event log outside dataset root')
    samples, sh = read_rows(path); events, eh = read_rows(eventpath)
    r = qualify(samples, events, entry['attempts'], cadence, tolerance, scale, split == 'pilot')
    r.update(split=split, file=path.relative_to(root).as_posix(), sample_sha256=sh, events_sha256=eh)
    return r


def audit(config, root, pilot_only=False):
    cadence, tolerance, scale = settings(config)
    root = root.resolve(); seen = set(); end = -1; device = None; reports = []; files = {}
    groups = [('pilot', [config['pilot']])]
    if not pilot_only:
        require(set(config['splits']) == set(SPLITS), 'split contract')
        groups += [(s, config['splits'][s]) for s in SPLITS]
    for split, entries in groups:
        require(isinstance(entries, list) and (split == 'pilot' or len(entries) >= 2), 'two sessions per split required')
        files[split] = []
        for entry in entries:
            r = read_session(entry, root, cadence, tolerance, scale, split)
            sh, eh = r['sample_sha256'], r['events_sha256']
            require(sh != eh and sh not in seen and eh not in seen, 'duplicate session bytes')
            seen.update((sh, eh))
            require(r['start_ms'] > end and (device is None or device == r['device']), 'overlapping sessions or different device')
            end, device = r['end_ms'], r['device']
            reports.append(r); files[split].append(r['file'])
    eligible = all(not r['issues'] for r in reports)
    report = dict(schema=1, kind=config['kind'], actions=False, eligible=eligible,
                  mode='pilot' if pilot_only else 'dataset', physical_identity_verified=False,
                  cadence_ms=cadence, tolerance_ms=tolerance, memory_scale_mib=scale, sessions=reports)
    manifest = dict(kind=config['kind'], cadence_ms=cadence, tolerance_ms=tolerance,
                    memory_scale_mib=scale, splits={s: files[s] for s in SPLITS}) if eligible and not pilot_only else None
    return report, manifest


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('config', type=Path); p.add_argument('--report', type=Path, required=True)
    p.add_argument('--manifest', type=Path); p.add_argument('--pilot-only', action='store_true'); a = p.parse_args()
    root = a.config.resolve().parent
    require(a.pilot_only == (a.manifest is None), 'pilot has no manifest; dataset requires manifest')
    require(not a.report.exists(), 'new report file required')
    if a.manifest is not None:
        require(a.manifest.resolve().parent == root, 'manifest must be next to config')
        require(a.report.resolve() != a.manifest.resolve() and not a.manifest.exists(), 'new distinct manifest required')
    raw = a.config.read_bytes()
    report, manifest = audit(strict_json(raw.decode('utf-8-sig')), root, a.pilot_only)
    report['config_sha256'] = hashlib.sha256(raw).hexdigest()
    with a.report.open('x', encoding='utf-8') as f: json.dump(report, f, indent=2, allow_nan=False)
    if not report['eligible']:
        print('REFUS: quality criteria not met; no training manifest'); return 1
    if a.pilot_only:
        print('PASS: pilot qualification only; no training manifest'); return 0
    with a.manifest.open('x', encoding='utf-8') as f: json.dump(manifest, f, indent=2, allow_nan=False)
    print('PASS: offline data qualification only'); return 0


if __name__ == '__main__': raise SystemExit(main())
