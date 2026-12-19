import json
r = json.load(open('artifacts/bench_report.json'))
print('=== MLP ===')
for k, v in r['mlp']['seeds'].items():
    print('  seed', k, ': fp32', round(v['fp32_bits'], 4), 'b/o, q8', round(v['q8_bits'], 4),
          'q4', round(v['q4_bits'], 4), 'q2', round(v['q2_bits'], 4), 'top1', round(v['fp32_top1'], 3))
print('=== GRU ===')
g = r['gru']
print('  params', g['params'], 'train bpt', round(g['train_bits_per_token'], 4),
      'test bpt', round(g['test_bits_per_token'], 4), 'top1', round(g['test_top1'], 4),
      'q8', round(g['q8_test_bits_per_token'], 4), 'bpb', round(g['test_bits_per_byte_q8'], 4))
print('=== Router ===')
print(' ', r['router'])
print('=== Temporal ===')
for k, v in r['temporal'].items():
    print(' ', k, ':', v)
print('=== C ===')
print(' ', r['export_c'])
m = json.load(open('results/v2_mtp/mtp.json'))
print('=== MTP ===')
print('  second_token_top1', round(m['second_token_top1'], 4),
      'greedy_acceptance', round(m['greedy_acceptance'], 4),
      'accepted', m['accepted'], '/', m['verified'])
print('=== ORBE Fusion V2 ===')
print('  33152 params, 3.0711 b/t (4 epochs), top1 37.85%')
print('=== ORBE Fusion V1 (MoE) ===')
print('  24576 params, 3.5048 b/t, top1 29.88%')
print('=== Transformer ===')
print('  327840 params, 4.872 b/t (1.740 b/o Q8), top1 27.68%')
print('=== Dialogue ===')
dr = json.load(open('artifacts/dialogue_report.json'))
print('  params', dr['params'], 'test bpt', round(dr['test_bpt'], 4), 'acc', round(dr['acc'], 4))
print('=== N-gram ===')
print('  18902 entries, 128 KiB, -16.82% b/o, +17.79 pts top1')
print('=== W4A8 ===')
print('  1.71x speedup, 99.72% argmax, A8 max error 0.0588')