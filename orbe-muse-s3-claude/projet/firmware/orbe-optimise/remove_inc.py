p = '/home/videl/heltec_test/main/transformer_step.c'
s = open(p).read()
s = s.replace('#include "transformer_q8.h"\n', '')
# Add extern declarations for the arrays (they're now in weights.c)
# Actually, keep the include for the macros (TR_D, TR_T, etc.)
# but the arrays are defined in weights.c. Use extern.
s = '#include "transformer_q8.h"\nextern int curpos;\n' + s.replace('#include "transformer_q8.h"\nextern int curpos;\n', '')
open(p, 'w').write(s)
print('done')
