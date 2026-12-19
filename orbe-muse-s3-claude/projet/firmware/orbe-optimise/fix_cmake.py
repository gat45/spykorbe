path = '/home/videl/heltec_test/main/CMakeLists.txt'
content = 'idf_component_register(SRCS "main.c" "lang_model.c" "transformer_step.c" INCLUDE_DIRS ".")\n'
open(path, 'w').write(content)
print('done')
