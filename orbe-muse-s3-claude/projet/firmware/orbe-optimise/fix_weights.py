# Create a separate weights .c file that includes the header
# This ensures the weights are in a separate translation unit
p = '/home/videl/heltec_test/main/weights.c'
s = '#include "transformer_q8.h"\n'
# Add a dummy function to prevent empty translation unit
s += 'void weights_dummy(void) {}\n'
open(p, 'w').write(s)
print('done')
# Update CMakeLists to include weights.c
cm = '/home/videl/heltec_test/main/CMakeLists.txt'
open(cm, 'w').write('idf_component_register(SRCS "main.c" "lang_model.c" "transformer_step.c" "weights.c" INCLUDE_DIRS ".")\n')
print('cmake updated')
