p = '/home/videl/heltec_test/main/transformer_step.c'
s = open(p).read()
if '// #include "transformer_q8.h"' in s:
    s = s.replace('// #include "transformer_q8.h"', '#include "transformer_q8.h"')
open(p, 'w').write(s)
print('done')
print('include present:', '#include "transformer_q8.h"' in s)
