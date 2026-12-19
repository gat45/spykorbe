src = '/mnt/h/memllm/muse-spyke-orbe-claude/firmware/orbe-optimise/lang-fr/tests/c/transformer_c_test.c'
text = open(src).read()
start = text.index('static void step(')
end = text.index('int main(')
step = text[start:end].strip()
step = step.replace('static void step(', 'void transformer_step(')
open('/home/videl/heltec_test/main/transformer_step.c', 'w').write(step + '\n')
open('/home/videl/heltec_test/main/CMakeLists.txt', 'w').write(
    'idf_component_register(SRCS "main.c" "world_guard.c" "lang_model.c" "transformer_step.c" INCLUDE_DIRS ".")\n'
)
h = open('/home/videl/heltec_test/main/lang_model.h').read()
if 'transformer_step' not in h:
    h = h.replace('#include <esp_err.h>', '#include <esp_err.h>\nvoid transformer_step(int tok, float *logits);')
open('/home/videl/heltec_test/main/lang_model.h', 'w').write(h)
print('done')
