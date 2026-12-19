p = "H:/memllm/muse-spyke-orbe-claude/firmware/orbe-optimise/lang-fr/firmware_integration_p4/main/transformer_step.c"
s = open(p).read()
if '#include "transformer_q8.h"' not in s:
    s = '#include "transformer_q8.h"\n' + s
open(p, 'w').write(s)
print('done')
