p = '/home/videl/heltec_test/main/transformer_step.c'
s = open(p).read()
s = s.replace('// #include "transformer_q8.h"', '#include "transformer_q8.h"')
s = s.replace('// #include "transformer_vectors.h"', '#include "transformer_vectors.h"')
open(p, 'w').write(s)
print('done')
