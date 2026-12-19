# Patch transformer_q8.h to place weights in PSRAM (EXT_RAM_ATTR)
import re
src = '/home/videl/heltec_test/main/transformer_q8.h'
text = open(src).read()
# Add EXT_RAM_ATTR to static const arrays
text = text.replace('static const int8_t ', 'static const int8_t EXT_RAM_ATTR ')
text = text.replace('static const float ', 'static const float EXT_RAM_ATTR ')
text = text.replace('static const uint8_t ', 'static const uint8_t EXT_RAM_ATTR ')
# Add include for esp_attr.h
text = text.replace('#include <stdint.h>', '#include <stdint.h>\n#include "esp_attr.h"')
open(src, 'w').write(text)
print('done')
# Verify
import subprocess
print('EXT_RAM_ATTR count:', text.count('EXT_RAM_ATTR'))
