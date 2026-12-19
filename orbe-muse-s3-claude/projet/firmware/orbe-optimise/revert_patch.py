p = '/home/videl/heltec_test/main/transformer_q8.h'
s = open(p).read()
s = s.replace('static const int8_t EXT_RAM_ATTR ', 'static const int8_t ')
s = s.replace('static const float EXT_RAM_ATTR ', 'static const float ')
s = s.replace('static const uint8_t EXT_RAM_ATTR ', 'static const uint8_t ')
s = s.replace('#include "esp_attr.h"\n', '')
open(p, 'w').write(s)
print('done, EXT_RAM_ATTR remaining:', s.count('EXT_RAM_ATTR'))
