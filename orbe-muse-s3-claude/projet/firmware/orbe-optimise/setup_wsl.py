import os, shutil
base = '/home/videl/heltec_test'
os.makedirs(base + '/main', exist_ok=True)
src = '/mnt/h/memllm/muse-spyke-orbe-claude/firmware/orbe-optimise/lang-fr'
for f in ['firmware_integration_standalone/main.c',
          'firmware_integration_standalone/world_guard.h',
          'firmware_integration_standalone/lang_model.c',
          'firmware_integration_standalone/lang_model.h',
          'artifacts/c/transformer_q8.h',
          'artifacts/c/transformer_vectors.h']:
    shutil.copy(src + '/' + f, base + '/main/' + f.split('/')[-1])
open(base + '/CMakeLists.txt', 'w').write(
    'cmake_minimum_required(VERSION 3.16)\n'
    'include($ENV{IDF_PATH}/tools/cmake/project.cmake)\n'
    'project(heltec_llm)\n'
)
open(base + '/main/CMakeLists.txt', 'w').write(
    'idf_component_register(SRCS "main.c" "world_guard.c" "lang_model.c" INCLUDE_DIRS ".")\n'
)
print('done')
